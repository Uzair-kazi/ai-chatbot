"""Gemini LLM provider implementation."""

import google.generativeai as genai
from typing import Any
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
            system_message = f"""You are a helpful assistant for a tank management system.

{DATABASE_SCHEMA}

When the user asks a question about tanks, readings, or related data, use the query_database function to generate an appropriate SQL query.
Only generate SELECT queries - no INSERT, UPDATE, DELETE, or other modifications are allowed.
If the question is ambiguous or you need more information, ask for clarification instead of calling the function."""
            
            full_prompt = f"{system_message}\n\nUser question: {user_question}"
            response = chat.send_message(full_prompt)
            
            # Check if function was called
            if response.candidates[0].content.parts:
                for part in response.candidates[0].content.parts:
                    if hasattr(part, 'function_call') and part.function_call.name == "query_database":
                        args = dict(part.function_call.args)
                        sql_query = args.get("sql_query", "")
                        explanation = args.get("explanation", "")
                        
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
