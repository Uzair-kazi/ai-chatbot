"""OpenAI LLM provider implementation."""

from openai import OpenAI
from typing import Any, Optional
import logging
import json
import os

from .base import LLMProvider

logger = logging.getLogger(__name__)


def load_database_schema() -> str:
    """Load database schema from the extracted schema file."""
    try:
        # Get the path to the schema file
        current_dir = os.path.dirname(os.path.abspath(__file__))
        schema_path = os.path.join(current_dir, "..", "..", "..", "schema", "llm_schema.md")
        schema_path = os.path.normpath(schema_path)
        
        with open(schema_path, 'r', encoding='utf-8') as f:
            schema_content = f.read()
        
        logger.info("Loaded database schema from llm_schema.md")
        return schema_content
        
    except Exception as e:
        logger.error(f"Failed to load schema from file: {e}")
        # Fallback schema if file is not available
        return """
Tank Management System Database Schema (PostgreSQL):

IMPORTANT: This is a PostgreSQL database. Use PostgreSQL syntax:
- Date functions: EXTRACT(MONTH FROM "createdAt"), CURRENT_DATE, NOW()
- NOT MySQL functions like MONTH(), CURDATE()
- Column names are case-sensitive, use double quotes for mixed case: "createdAt"

Main tables: iso_tank, service_tank, suraksha_certificate, vehicle_in, vehicle_out
"""


# Load schema at module level
DATABASE_SCHEMA = load_database_schema()

# Function definition for OpenAI
QUERY_DATABASE_FUNCTION = {
    "type": "function",
    "function": {
        "name": "query_database",
        "description": "Execute a SQL query against the tank management database. Use this function to retrieve information about tanks, readings, locations, alerts, and maintenance logs. Only SELECT queries are allowed.",
        "parameters": {
            "type": "object",
            "properties": {
                "sql_query": {
                    "type": "string",
                    "description": "The SQL SELECT query to execute. Must be a valid SELECT statement."
                },
                "explanation": {
                    "type": "string",
                    "description": "Brief explanation of what this query does and why it answers the user's question."
                }
            },
            "required": ["sql_query", "explanation"]
        }
    }
}


class OpenAIProvider(LLMProvider):
    """OpenAI provider implementation."""
    
    def __init__(self, api_key: str, base_url: Optional[str] = None):
        """Initialize OpenAI provider."""
        if base_url:
            self.client = OpenAI(api_key=api_key, base_url=base_url)
        else:
            self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4o-mini"
    
    def generate_sql(self, user_question: str, conversation_history: list[dict[str, str]]) -> dict[str, Any]:
        """Generate SQL query using OpenAI's function calling."""
        try:
            # Build messages from conversation history
            messages = [{
                "role": "system",
                "content": f"""CRITICAL: You have complete database schema information below. NEVER query information_schema, pg_catalog, or any system tables to discover schema information.

{DATABASE_SCHEMA}

You are a helpful assistant for a tank management system. All necessary schema information is provided above - use ONLY the tables and columns listed there.

STRICT RULES:
- NEVER query information_schema, pg_catalog, pg_stat_*, or any system tables
- NEVER attempt to discover schema information - it's already provided
- Use ONLY the tables listed in the schema above
- When the user asks a question about tanks, readings, or related data, use the query_database function to generate an appropriate SQL query
- Only generate SELECT queries - no INSERT, UPDATE, DELETE, or other modifications are allowed
- If the question is ambiguous or you need more information, ask for clarification instead of calling the function
- If asked about a table not in the schema, explain that it's not available rather than trying to discover it"""
            }]
            
            for msg in conversation_history:
                messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
            
            # Add current question
            messages.append({
                "role": "user",
                "content": user_question
            })
            
            # Call OpenAI with function
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=[QUERY_DATABASE_FUNCTION],
                tool_choice="auto"
            )
            
            message = response.choices[0].message
            
            # Check if function was called
            if message.tool_calls:
                for tool_call in message.tool_calls:
                    if tool_call.function.name == "query_database":
                        function_args = json.loads(tool_call.function.arguments)
                        sql_query = function_args.get("sql_query", "")
                        explanation = function_args.get("explanation", "")
                        
                        logger.info(f"OpenAI generated SQL: {sql_query}")
                        logger.info(f"Explanation: {explanation}")
                        
                        return {
                            "success": True,
                            "sql": sql_query,
                            "explanation": explanation,
                            "needs_clarification": False
                        }
            
            # If no function was called, check for text response (clarification)
            if message.content:
                return {
                    "success": True,
                    "needs_clarification": True,
                    "clarification_message": message.content
                }
            
            return {
                "success": False,
                "error": "OpenAI did not generate a SQL query or clarification message"
            }
            
        except Exception as e:
            error_str = str(e).lower()
            
            if "authentication" in error_str or "api key" in error_str or "401" in error_str:
                logger.error(f"OpenAI authentication error: {e}")
                return {
                    "success": False,
                    "error": "Invalid API key. Please check your LLM_API_KEY configuration."
                }
            
            if "rate limit" in error_str or "429" in error_str:
                logger.error(f"OpenAI rate limit error: {e}")
                return {
                    "success": False,
                    "error": "Rate limit exceeded. Please try again in a few moments."
                }
            
            logger.error(f"Unexpected error in OpenAI provider: {e}")
            return {
                "success": False,
                "error": f"API error: {str(e)}"
            }
    
    def format_response(self, user_question: str, query_results: list[dict[str, Any]]) -> dict[str, Any]:
        """Format query results into natural language using OpenAI."""
        try:
            # Prepare results summary
            if not query_results:
                results_text = "The query returned no results."
            else:
                results_text = f"The query returned {len(query_results)} result(s):\n\n"
                # Include first few results as examples
                for i, row in enumerate(query_results[:5]):
                    results_text += f"Row {i+1}: {row}\n"
                
                if len(query_results) > 5:
                    results_text += f"\n... and {len(query_results) - 5} more rows."
            
            # Ask OpenAI to format the response
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a helpful assistant. Format database query results into a clear, conversational response for the user."
                    },
                    {
                        "role": "user",
                        "content": f"""User asked: "{user_question}"

{results_text}

Please provide a clear, conversational response that answers the user's question based on these results."""
                    }
                ]
            )
            
            formatted_response = response.choices[0].message.content
            
            return {
                "success": True,
                "response": formatted_response
            }
            
        except Exception as e:
            logger.error(f"Error formatting response with OpenAI: {e}")
            return {
                "success": False,
                "error": f"Failed to format response: {str(e)}"
            }
