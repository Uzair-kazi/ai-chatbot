"""API routes for the tank management assistant."""

from fastapi import APIRouter, HTTPException, status, Depends
import logging

from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    SessionHistoryResponse,
    HealthResponse
)
from app.services.session_service import get_session_service
from app.services.llm_service import get_llm_service
from app.services.query_service import get_query_service
from app.core.database import get_db
from app.core.config import get_settings
from app.core.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/chat", response_model=ChatResponse, status_code=status.HTTP_200_OK)
async def chat(request: ChatRequest, user: dict = Depends(get_current_user)) -> ChatResponse:
    """
    Process a user question and return an AI-generated response.
    
    Requires authentication with Admin role.
    
    This endpoint:
    1. Creates or retrieves a session for conversation continuity
    2. Uses LLM to generate SQL from the natural language question
    3. Validates and executes the SQL query
    4. Formats the results into a conversational response
    5. Stores the conversation in session history
    """
    session_service = get_session_service()
    llm_service = get_llm_service()
    query_service = get_query_service()
    
    # Extract user_id for logging
    user_id = user.get("id")
    
    try:
        # Get or create session
        if request.session_id:
            session = session_service.get_session(request.session_id)
            if not session:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Session not found or expired: {request.session_id}"
                )
            session_id = request.session_id
        else:
            session_id = session_service.create_session()
        
        # Add user message to session
        session_service.add_message(session_id, "user", request.question)
        
        # Get conversation history
        conversation_history = session_service.get_conversation_history(session_id)
        # Remove the current question from history (it's already in the request)
        conversation_history = conversation_history[:-1]
        
        # Generate SQL from question
        logger.info(f"Processing question for session {session_id}, user {user_id}: {request.question[:100]}...")
        sql_result = llm_service.generate_sql_from_question(
            user_question=request.question,
            conversation_history=conversation_history
        )
        
        if not sql_result.get("success"):
            error_msg = sql_result.get("error", "Failed to generate SQL query")
            logger.error(f"SQL generation failed: {error_msg}")
            
            # Add error response to session
            session_service.add_message(session_id, "assistant", f"Error: {error_msg}")
            
            return ChatResponse(
                success=False,
                session_id=session_id,
                error=error_msg
            )
        
        # Check if LLM needs clarification
        if sql_result.get("needs_clarification"):
            clarification_msg = sql_result.get("clarification_message", "Could you please clarify your question?")
            logger.info("LLM requested clarification")
            
            # Add clarification to session
            session_service.add_message(session_id, "assistant", clarification_msg)
            
            return ChatResponse(
                success=True,
                session_id=session_id,
                response=clarification_msg
            )
        
        # Execute the SQL query
        sql_query = sql_result.get("sql", "")
        logger.info(f"Executing SQL: {sql_query[:100]}...")
        
        query_result = query_service.execute_query(sql_query)
        
        if not query_result.get("success"):
            error_msg = query_result.get("error", "Failed to execute query")
            logger.error(f"Query execution failed: {error_msg}")
            
            # Add error response to session
            session_service.add_message(session_id, "assistant", f"Error: {error_msg}", sql_query=sql_query)
            
            return ChatResponse(
                success=False,
                session_id=session_id,
                error=error_msg,
                sql_query=sql_query
            )
        
        # Format results into natural language
        query_data = query_result.get("data", [])
        row_count = query_result.get("row_count", 0)
        
        logger.info(f"Formatting {row_count} results into response")
        format_result = llm_service.format_query_results(
            user_question=request.question,
            query_results=query_data
        )
        
        if not format_result.get("success"):
            error_msg = format_result.get("error", "Failed to format response")
            logger.error(f"Response formatting failed: {error_msg}")
            
            # Fallback: return raw data
            response_text = f"Query returned {row_count} result(s). {str(query_data[:3])}"
            session_service.add_message(session_id, "assistant", response_text, sql_query=sql_query, row_count=row_count)
            
            return ChatResponse(
                success=True,
                session_id=session_id,
                response=response_text,
                sql_query=sql_query,
                row_count=row_count
            )
        
        # Success! Add assistant response to session
        response_text = format_result.get("response", "")
        session_service.add_message(session_id, "assistant", response_text, sql_query=sql_query, row_count=row_count)
        
        logger.info(f"Successfully processed question for session {session_id}, user {user_id}")
        
        return ChatResponse(
            success=True,
            session_id=session_id,
            response=response_text,
            sql_query=sql_query,
            row_count=row_count
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in chat endpoint: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/sessions/{session_id}", response_model=SessionHistoryResponse, status_code=status.HTTP_200_OK)
async def get_session_history(session_id: str, user: dict = Depends(get_current_user)) -> SessionHistoryResponse:
    """
    Retrieve conversation history for a session.
    
    Requires authentication with Admin role.
    
    Useful for debugging and reviewing past conversations.
    """
    session_service = get_session_service()
    
    # Extract user_id for logging
    user_id = user.get("id")
    
    try:
        session = session_service.get_session(session_id)
        
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Session not found or expired: {session_id}"
            )
        
        # Get conversation history
        messages = session_service.get_conversation_history(session_id)
        
        logger.info(f"Retrieved session history for session {session_id}, user {user_id}")
        
        return SessionHistoryResponse(
            success=True,
            session_id=session_id,
            messages=messages,
            created_at=session["created_at"].isoformat(),
            last_activity=session["last_activity"].isoformat()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving session history: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def health_check() -> HealthResponse:
    """
    Health check endpoint.
    
    Returns service status, database connectivity, and configuration info.
    """
    settings = get_settings()
    session_service = get_session_service()
    db = get_db()
    
    try:
        # Test database connection
        db_status = "connected" if db.test_connection() else "disconnected"
        
        return HealthResponse(
            status="healthy",
            database=db_status,
            llm_provider=settings.llm_provider,
            active_sessions=session_service.get_active_session_count()
        )
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthResponse(
            status="unhealthy",
            database="error",
            llm_provider=settings.llm_provider,
            active_sessions=0
        )
