"""Pydantic schemas for API requests and responses."""

from pydantic import BaseModel, Field
from typing import Optional, Any


class ChatRequest(BaseModel):
    """Request model for chat endpoint."""
    
    question: str = Field(..., min_length=1, description="User's question about the tank management system")
    session_id: Optional[str] = Field(None, description="Optional session ID for conversation continuity")
    
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "question": "How many tanks do we have?",
                    "session_id": None
                },
                {
                    "question": "Show me the largest one",
                    "session_id": "550e8400-e29b-41d4-a716-446655440000"
                }
            ]
        }
    }


class ChatResponse(BaseModel):
    """Response model for chat endpoint."""
    
    success: bool = Field(..., description="Whether the request was successful")
    session_id: str = Field(..., description="Session ID for this conversation")
    response: Optional[str] = Field(None, description="Assistant's response to the user")
    error: Optional[str] = Field(None, description="Error message if request failed")
    sql_query: Optional[str] = Field(None, description="Generated SQL query (for debugging)")
    row_count: Optional[int] = Field(None, description="Number of rows returned by query")
    
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "success": True,
                    "session_id": "550e8400-e29b-41d4-a716-446655440000",
                    "response": "We currently have 5 tanks in the system.",
                    "sql_query": "SELECT COUNT(*) FROM tanks",
                    "row_count": 1
                }
            ]
        }
    }


class SessionHistoryResponse(BaseModel):
    """Response model for session history endpoint."""
    
    success: bool = Field(..., description="Whether the request was successful")
    session_id: str = Field(..., description="Session ID")
    messages: list[dict[str, Any]] = Field(..., description="List of messages in the session")
    created_at: Optional[str] = Field(None, description="Session creation timestamp")
    last_activity: Optional[str] = Field(None, description="Last activity timestamp")
    error: Optional[str] = Field(None, description="Error message if request failed")
    
    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "success": True,
                    "session_id": "550e8400-e29b-41d4-a716-446655440000",
                    "messages": [
                        {
                            "role": "user",
                            "content": "How many tanks do we have?",
                            "timestamp": "2024-01-15T10:30:00Z"
                        },
                        {
                            "role": "assistant",
                            "content": "We have 5 tanks.",
                            "timestamp": "2024-01-15T10:30:05Z"
                        }
                    ],
                    "created_at": "2024-01-15T10:30:00Z",
                    "last_activity": "2024-01-15T10:30:05Z"
                }
            ]
        }
    }


class HealthResponse(BaseModel):
    """Response model for health check endpoint."""
    
    status: str = Field(..., description="Service status")
    database: str = Field(..., description="Database connection status")
    llm_provider: str = Field(..., description="Configured LLM provider")
    active_sessions: int = Field(..., description="Number of active sessions")
