"""FastAPI application for Tank Management Assistant."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
import asyncio

from app.api.routes import router
from app.core.config import get_settings
from app.services.session_service import get_session_service
from app.middleware.rate_limit import RateLimitMiddleware

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Tank Management Assistant API",
    description="AI-powered conversational interface for tank management database queries",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add rate limiting middleware (after CORS)
app.add_middleware(RateLimitMiddleware)

# Include API routes
app.include_router(router, prefix="/api", tags=["chat"])


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    logger.info("Starting Tank Management Assistant API...")
    
    # Validate configuration
    settings = get_settings()
    logger.info(f"LLM Provider: {settings.llm_provider}")
    logger.info(f"Session Timeout: {settings.session_timeout_minutes} minutes")
    logger.info(f"Max Result Rows: {settings.max_result_rows}")
    logger.info(f"JWT Authentication: enabled (secret key: {'*' * 8})")
    logger.info(f"Rate Limiting: service={settings.rate_limit_service_rpm} req/min, user={settings.rate_limit_user_rpm} req/min")
    
    # Start background cleanup task
    asyncio.create_task(cleanup_sessions_periodically())
    logger.info("Started background session cleanup task")
    
    logger.info("API started successfully")


async def cleanup_sessions_periodically():
    """Background task to clean up expired sessions every 5 minutes."""
    session_service = get_session_service()
    
    while True:
        try:
            await asyncio.sleep(300)  # 5 minutes
            deleted_count = session_service.cleanup_expired_sessions()
            if deleted_count > 0:
                logger.info(f"Background cleanup: removed {deleted_count} expired sessions")
        except Exception as e:
            logger.error(f"Error in background cleanup task: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Shutting down Tank Management Assistant API...")
    
    # Close database connection pools
    from app.core.database import get_db, get_app_db
    
    try:
        get_db().close()
        logger.info("Closed readonly database connection pool")
    except Exception as e:
        logger.error(f"Error closing readonly database pool: {e}")
    
    try:
        get_app_db().close()
        logger.info("Closed app database connection pool")
    except Exception as e:
        logger.error(f"Error closing app database pool: {e}")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Tank Management Assistant API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/health"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
