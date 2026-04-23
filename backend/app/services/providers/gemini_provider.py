"""Gemini LLM provider implementation."""

import google.generativeai as genai
from typing import Any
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
        
        logger.info("Successfully loaded database schema from llm_schema.md")
        return schema_content
        
    except FileNotFoundError:
        logger.warning("Schema file llm_schema.md not found, using fallback schema. Run 'python scripts/extract_schema.py' to generate the complete schema.")
        return _get_fallback_schema()
    except PermissionError:
        logger.warning("Permission denied reading schema file, using fallback schema")
        return _get_fallback_schema()
    except Exception as e:
        logger.error(f"Unexpected error loading schema file: {e}, using fallback schema")
        return _get_fallback_schema()


def _get_fallback_schema() -> str:
    """Get minimal fallback schema when main schema file is unavailable."""
    return """# Tank Management System Database Schema (PostgreSQL)

CRITICAL INSTRUCTIONS:
- This is a PostgreSQL database - use PostgreSQL syntax only
- NEVER query information_schema, pg_catalog, or any system tables
- Use ONLY the tables listed below
- All schema information is provided - do not attempt to discover more

## PostgreSQL Syntax Requirements:
- Date functions: EXTRACT(MONTH FROM "createdAt"), CURRENT_DATE, NOW()
- NOT MySQL functions like MONTH(), CURDATE()
- Column names are case-sensitive, use double quotes for mixed case: "createdAt"

## Core Tables Available:
- iso_tank: Main tank inventory (columns: id, tankNumber, isoTankStatus, "createdAt")
- service_tank: Service tank records (columns: id, tankId, serviceType, "createdAt")
- suraksha_certificate: Safety certificates (columns: id, tankId, certificateType, "createdAt")
- vehicle_in: Vehicle entry logs (columns: id, vehicleNumber, "createdAt")
- vehicle_out: Vehicle exit logs (columns: id, vehicleNumber, "createdAt")
- areas: Location areas (columns: id, name, description)
- clients: Client information (columns: id, name, "createdAt")

## Example Queries:
```sql
-- Count active tanks
SELECT COUNT(*) FROM iso_tank WHERE isoTankStatus = 'ACTIVE';

-- Recent certificates
SELECT COUNT(*) FROM suraksha_certificate 
WHERE EXTRACT(MONTH FROM "createdAt") = EXTRACT(MONTH FROM CURRENT_DATE);

-- Vehicle entries today
SELECT COUNT(*) FROM vehicle_in WHERE DATE("createdAt") = CURRENT_DATE;
```

WARNING: This is a minimal fallback schema. For complete schema information, ensure llm_schema.md is available.
"""


# Load schema at module level
DATABASE_SCHEMA = load_database_schema()

# Function declaration for Gemini
query_database_declaration = genai.protos.FunctionDeclaration(
    name="query_database",
    description="Execute a SQL query against the tank management database. Use this function to retrieve information about tanks, readings, locations, alerts, and maintenance logs. Only SELECT queries are allowed.",
    parameters=genai.protos.Schema(
        type=genai.protos.Type.OBJECT,
        properties={
            "sql_query": genai.protos.Schema(
                type=genai.protos.Type.STRING,
                description="The SQL SELECT query to execute. Must be a valid SELECT statement."
            ),
            "explanation": genai.protos.Schema(
                type=genai.protos.Type.STRING,
                description="Brief explanation of what this query does and why it answers the user's question."
            )
        },
        required=["sql_query", "explanation"]
    )
)


class GeminiProvider(LLMProvider):
    """Gemini provider implementation."""
    
    def __init__(self, api_key: str):
        """Initialize Gemini provider."""
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(
            "gemini-1.5-flash",
            tools=[query_database_declaration]
        )
    
    def generate_sql(self, user_question: str, conversation_history: list[dict[str, str]]) -> dict[str, Any]:
        """Generate SQL query using Gemini's function calling."""
        try:
            # Build conversation history
            history = []
            for msg in conversation_history:
                role = "user" if msg["role"] == "user" else "model"
                history.append({
                    "role": role,
                    "parts": [msg["content"]]
                })
            
            # Start chat with history
            chat = self.model.start_chat(history=history)
            
            # Send message with system instruction
            system_message = f"""CRITICAL: You have complete database schema information below. NEVER query information_schema, pg_catalog, or any system tables to discover schema information.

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
            
            full_prompt = f"{system_message}\n\nUser question: {user_question}"
            response = chat.send_message(full_prompt)
            
            # Check if function was called
            if response.candidates[0].content.parts:
                for part in response.candidates[0].content.parts:
                    if hasattr(part, 'function_call') and part.function_call.name == "query_database":
                        args = dict(part.function_call.args)
                        sql_query = args.get("sql_query", "")
                        explanation = args.get("explanation", "")
                        
                        # CRITICAL: Detect and reject introspection attempts
                        sql_lower = sql_query.lower()
                        forbidden_patterns = [
                            "information_schema",
                            "pg_catalog",
                            "pg_stat_",
                            "pg_tables",
                            "pg_class",
                            "pg_attribute"
                        ]
                        
                        for pattern in forbidden_patterns:
                            if pattern in sql_lower:
                                logger.warning(f"Rejected introspection query containing '{pattern}': {sql_query}")
                                return {
                                    "success": True,
                                    "needs_clarification": True,
                                    "clarification_message": f"I cannot query system tables like {pattern}. I have complete schema information already provided. Let me answer your question using the available tables. Could you please rephrase your question about the tank data?"
                                }
                        
                        logger.info(f"Gemini generated SQL: {sql_query}")
                        logger.info(f"Explanation: {explanation}")
                        
                        return {
                            "success": True,
                            "sql": sql_query,
                            "explanation": explanation,
                            "needs_clarification": False
                        }
                    
                    # Check for text response (clarification)
                    if hasattr(part, 'text') and part.text:
                        return {
                            "success": True,
                            "needs_clarification": True,
                            "clarification_message": part.text
                        }
            
            return {
                "success": False,
                "error": "Gemini did not generate a SQL query or clarification message"
            }
            
        except Exception as e:
            error_str = str(e).lower()
            
            if "api key" in error_str or "authentication" in error_str:
                logger.error(f"Gemini authentication error: {e}")
                return {
                    "success": False,
                    "error": "Invalid API key. Please check your LLM_API_KEY configuration."
                }
            
            if "quota" in error_str or "rate limit" in error_str:
                logger.error(f"Gemini rate limit error: {e}")
                return {
                    "success": False,
                    "error": "Rate limit exceeded. Please try again in a few moments."
                }
            
            logger.error(f"Unexpected error in Gemini provider: {e}")
            return {
                "success": False,
                "error": f"API error: {str(e)}"
            }
    
    def format_response(self, user_question: str, query_results: list[dict[str, Any]]) -> dict[str, Any]:
        """Format query results into natural language using Gemini."""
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
            
            # Create a simple model without tools for formatting
            format_model = genai.GenerativeModel("gemini-1.5-flash")
            
            prompt = f"""You are a helpful assistant. Format database query results into a clear, conversational response for the user.

User asked: "{user_question}"

{results_text}

Please provide a clear, conversational response that answers the user's question based on these results."""
            
            response = format_model.generate_content(prompt)
            
            return {
                "success": True,
                "response": response.text
            }
            
        except Exception as e:
            logger.error(f"Error formatting response with Gemini: {e}")
            return {
                "success": False,
                "error": f"Failed to format response: {str(e)}"
            }
