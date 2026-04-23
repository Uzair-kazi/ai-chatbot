"""Claude (Anthropic) LLM provider implementation."""

import anthropic
from typing import Any
import logging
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

# Tool definition for Claude
QUERY_DATABASE_TOOL = {
    "name": "query_database",
    "description": "Execute a SQL query against the tank management database. Use this tool to retrieve information about tanks, readings, locations, alerts, and maintenance logs. Only SELECT queries are allowed.",
    "input_schema": {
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


class ClaudeProvider(LLMProvider):
    """Claude (Anthropic) provider implementation."""
    
    def __init__(self, api_key: str):
        """Initialize Claude provider."""
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = "claude-3-5-sonnet-20241022"
    
    def generate_sql(self, user_question: str, conversation_history: list[dict[str, str]]) -> dict[str, Any]:
        """Generate SQL query using Claude's tool calling."""
        try:
            # Build messages from conversation history
            messages = []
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
            
            # Call Claude with tool
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=f"""CRITICAL: You have complete database schema information below. NEVER query information_schema, pg_catalog, or any system tables to discover schema information.

{DATABASE_SCHEMA}

You are a helpful assistant for a tank management system. All necessary schema information is provided above - use ONLY the tables and columns listed there.

STRICT RULES:
- NEVER query information_schema, pg_catalog, pg_stat_*, or any system tables
- NEVER attempt to discover schema information - it's already provided
- Use ONLY the tables listed in the schema above
- When the user asks a question about tanks, readings, or related data, use the query_database tool to generate an appropriate SQL query
- Only generate SELECT queries - no INSERT, UPDATE, DELETE, or other modifications are allowed
- If the question is ambiguous or you need more information, ask for clarification instead of using the tool
- If asked about a table not in the schema, explain that it's not available rather than trying to discover it""",
                messages=messages,
                tools=[QUERY_DATABASE_TOOL]
            )
            
            # Check if Claude used the tool
            if response.stop_reason == "tool_use":
                for block in response.content:
                    if block.type == "tool_use" and block.name == "query_database":
                        sql_query = block.input.get("sql_query", "")
                        explanation = block.input.get("explanation", "")
                        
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
                        
                        logger.info(f"Claude generated SQL: {sql_query}")
                        logger.info(f"Explanation: {explanation}")
                        
                        return {
                            "success": True,
                            "sql": sql_query,
                            "explanation": explanation,
                            "needs_clarification": False
                        }
            
            # If no tool was used, Claude might be asking for clarification
            text_response = ""
            for block in response.content:
                if hasattr(block, "text"):
                    text_response += block.text
            
            if text_response:
                return {
                    "success": True,
                    "needs_clarification": True,
                    "clarification_message": text_response
                }
            
            return {
                "success": False,
                "error": "Claude did not generate a SQL query or clarification message"
            }
            
        except anthropic.AuthenticationError as e:
            logger.error(f"Claude authentication error: {e}")
            return {
                "success": False,
                "error": "Invalid API key. Please check your ANTHROPIC_API_KEY configuration."
            }
        
        except anthropic.RateLimitError as e:
            logger.error(f"Claude rate limit error: {e}")
            return {
                "success": False,
                "error": "Rate limit exceeded. Please try again in a few moments."
            }
        
        except anthropic.APIError as e:
            logger.error(f"Claude API error: {e}")
            return {
                "success": False,
                "error": f"API error: {str(e)}"
            }
        
        except Exception as e:
            logger.error(f"Unexpected error in Claude provider: {e}")
            return {
                "success": False,
                "error": f"Unexpected error: {str(e)}"
            }
    
    def format_response(self, user_question: str, query_results: list[dict[str, Any]]) -> dict[str, Any]:
        """Format query results into natural language using Claude."""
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
            
            # Ask Claude to format the response
            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system="You are a helpful assistant. Format database query results into a clear, conversational response for the user.",
                messages=[{
                    "role": "user",
                    "content": f"""User asked: "{user_question}"

{results_text}

Please provide a clear, conversational response that answers the user's question based on these results."""
                }]
            )
            
            # Extract text response
            formatted_response = ""
            for block in response.content:
                if hasattr(block, "text"):
                    formatted_response += block.text
            
            return {
                "success": True,
                "response": formatted_response
            }
            
        except Exception as e:
            logger.error(f"Error formatting response with Claude: {e}")
            return {
                "success": False,
                "error": f"Failed to format response: {str(e)}"
            }
