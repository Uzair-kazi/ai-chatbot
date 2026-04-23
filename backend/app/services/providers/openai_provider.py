"""OpenAI LLM provider implementation."""

from openai import OpenAI
from typing import Any, Optional
import logging
import json

from .base import LLMProvider

logger = logging.getLogger(__name__)

# Database schema context
DATABASE_SCHEMA = """
Tank Management System Database Schema:

Main Tank Tables:
- iso_tank: ISO tank inventory (id, tankNumber, isoTankStatus, vehicleInId, vehicleOutId, createdAt, updatedAt)
- service_tank: Service tank information
- TankDimensions: Tank dimension specifications
- TankThikness: Tank thickness measurements
- tank_images: Tank photos and documentation

Vehicle & Entry:
- vehicle_in: Vehicle entry records
- vehicle_out: Vehicle exit records  
- general_vehicle: General vehicle information

Inspection & Cleaning:
- iso_inspection: ISO tank inspections
- iso_cleaning: ISO tank cleaning records
- iso_cleaning_history: Historical cleaning data
- service_inspections: Service tank inspections
- service_cleanings: Service tank cleaning
- cleaning_information: Cleaning process details

Certificates:
- iso_certificates: ISO tank certificates
- service_certificates: Service tank certificates
- certificate_entries: Certificate data entries
- suraksha_certificate: Suraksha safety certificates

Business & Operations:
- clients: Customer information
- shippers: Shipping companies
- transporters: Transport companies
- estimates: Cost estimates
- bays: Storage bay information
- areas: Facility areas

Common queries:
- Count ISO tanks: SELECT COUNT(*) FROM iso_tank
- Active tanks: SELECT * FROM iso_tank WHERE isoTankStatus = 'ACTIVE'
- Recent entries: SELECT * FROM vehicle_in WHERE createdAt > '2024-01-01'
- Tank inspections: SELECT * FROM iso_inspection WHERE tankId = 'xxx'
"""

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
                "content": f"""You are a helpful assistant for a tank management system.

{DATABASE_SCHEMA}

When the user asks a question about tanks, readings, or related data, use the query_database function to generate an appropriate SQL query.
Only generate SELECT queries - no INSERT, UPDATE, DELETE, or other modifications are allowed.
If the question is ambiguous or you need more information, ask for clarification instead of calling the function."""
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
