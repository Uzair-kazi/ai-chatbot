---
module: backend/session-management
date: 2026-04-24
problem_type: developer_experience
component: database
severity: high
---

# Session Persistence Implementation

## Context

The chat assistant stored sessions in-memory using a Python dictionary, causing conversation history to be lost on every server restart. During active development, this meant users lost context multiple times per day, and there was no audit trail for debugging conversation issues.

## Guidance

**Implement database-backed session persistence with a separate database user for security isolation.**

Use PostgreSQL for session storage with two database users:
- **Read-only user** (`chatbot_readonly`): SELECT-only access to application data
- **App user** (`chatbot_app`): Full access to session tables only

This maintains least-privilege security while enabling persistent sessions.

### Database Schema

Create two tables with CASCADE deletion:

```sql
-- Sessions table
CREATE TABLE chat_sessions (
    id UUID PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    last_activity TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    metadata JSONB
);

CREATE INDEX idx_chat_sessions_last_activity ON chat_sessions(last_activity);
CREATE INDEX idx_chat_sessions_expires_at ON chat_sessions(expires_at);

-- Messages table with CASCADE deletion
CREATE TABLE chat_messages (
    id SERIAL PRIMARY KEY,
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    sql_query TEXT,
    row_count INTEGER
);

CREATE INDEX idx_chat_messages_session_id ON chat_messages(session_id);
CREATE INDEX idx_chat_messages_created_at ON chat_messages(created_at);
```

### Separate Connection Pools

Create two `DatabaseConnection` instances rather than trying to support multiple pools per instance:

```python
# backend/app/core/database.py

# Global instances
_db_connection: DatabaseConnection | None = None
_app_db_connection: DatabaseConnection | None = None

def get_db() -> DatabaseConnection:
    """Get readonly database connection for queries."""
    global _db_connection
    if _db_connection is None:
        settings = get_settings()
        _db_connection = DatabaseConnection(settings.database_url)
    return _db_connection

def get_app_db() -> DatabaseConnection:
    """Get app database connection for session management."""
    global _app_db_connection
    if _app_db_connection is None:
        settings = get_settings()
        _app_db_connection = DatabaseConnection(settings.app_database_url)
    return _app_db_connection
```

### Session Service Implementation

Replace in-memory dictionary with database queries:

```python
# backend/app/services/session_service.py

class SessionService:
    def __init__(self):
        self.settings = get_settings()
        self.db = get_app_db()  # Use app connection, not readonly
        self.max_messages = 10
    
    def create_session(self) -> str:
        """Create new session with cryptographically secure ID."""
        session_id = str(uuid.uuid4())  # Secure random UUID
        timeout_minutes = self.settings.session_timeout_minutes
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=timeout_minutes)
        
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_sessions (id, created_at, last_activity, expires_at)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (session_id, datetime.now(timezone.utc), datetime.now(timezone.utc), expires_at)
                )
                conn.commit()
        
        return session_id
    
    def get_conversation_history(self, session_id: str) -> list[dict[str, str]]:
        """Get conversation history WITHOUT timestamps (for LLM context)."""
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                # Check session exists
                cur.execute(
                    "SELECT id FROM chat_sessions WHERE id = %s AND expires_at > %s",
                    (session_id, datetime.now(timezone.utc))
                )
                if not cur.fetchone():
                    return []
                
                # Get messages
                cur.execute(
                    """
                    SELECT role, content, created_at
                    FROM chat_messages
                    WHERE session_id = %s
                    ORDER BY created_at ASC
                    LIMIT %s
                    """,
                    (session_id, self.max_messages)
                )
                messages = cur.fetchall()
                
                # Return WITHOUT timestamps (API contract requirement)
                return [
                    {"role": msg["role"], "content": msg["content"]}
                    for msg in messages
                ]
```

### Background Cleanup Task

Use FastAPI's async task system for periodic cleanup:

```python
# backend/app/main.py

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    logger.info("Starting Tank Management Assistant API...")
    
    # Start background cleanup task
    asyncio.create_task(cleanup_sessions_periodically())
    logger.info("Started background session cleanup task")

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
    
    # Close both connection pools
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
```

## Why This Matters

**Security isolation:** Separating read-only and read-write database users follows the principle of least privilege. If the query service is compromised, attackers cannot modify data.

**Resource management:** Separate connection pools prevent session operations from starving query operations of database connections.

**Automatic cleanup:** Background task prevents unbounded table growth without requiring manual intervention or cron jobs.

**API contract preservation:** Returning messages without timestamps maintains compatibility with existing LLM context expectations.

## When to Apply

Use this pattern when:
- Migrating from in-memory to persistent storage
- Implementing multi-tenant session management
- Building systems with different security requirements for read vs write operations
- Needing audit trails for user interactions

## Examples

### Before: In-Memory Storage

```python
class SessionService:
    def __init__(self):
        self.sessions: dict[str, dict] = {}  # Lost on restart
        self.lock = threading.Lock()
    
    def create_session(self) -> str:
        session_id = str(uuid.uuid4())
        with self.lock:
            self.sessions[session_id] = {
                "messages": [],
                "created_at": datetime.now(timezone.utc),
                "expires_at": datetime.now(timezone.utc) + timedelta(minutes=60)
            }
        return session_id
```

**Problems:**
- Sessions lost on restart
- No audit trail
- Thread locking required
- Cannot scale horizontally

### After: Database-Backed Storage

```python
class SessionService:
    def __init__(self):
        self.db = get_app_db()  # Persistent storage
        self.max_messages = 10
    
    def create_session(self) -> str:
        session_id = str(uuid.uuid4())
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=60)
        
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO chat_sessions (id, created_at, last_activity, expires_at) VALUES (%s, %s, %s, %s)",
                    (session_id, datetime.now(timezone.utc), datetime.now(timezone.utc), expires_at)
                )
                conn.commit()
        
        return session_id
```

**Benefits:**
- Sessions survive restarts
- Full audit trail with timestamps
- Database handles concurrency (MVCC)
- Can scale horizontally with shared database

### Configuration Example

```bash
# .env file

# Read-only user for application data queries
DATABASE_URL=postgresql://chatbot_readonly:password@localhost:5432/croyance

# App user for session management (separate permissions)
APP_DATABASE_URL=postgresql://chatbot_app:password@localhost:5432/croyance

# Session configuration
SESSION_TIMEOUT_MINUTES=60
```

### User Setup Script

```sql
-- scripts/setup_app_user.sql

-- Create app user with limited permissions
CREATE USER chatbot_app WITH PASSWORD 'secure_password';

-- Grant access ONLY to session tables
GRANT CONNECT ON DATABASE croyance TO chatbot_app;
GRANT USAGE ON SCHEMA public TO chatbot_app;
GRANT INSERT, UPDATE, DELETE, SELECT ON chat_sessions, chat_messages TO chatbot_app;
GRANT USAGE, SELECT ON SEQUENCE chat_messages_id_seq TO chatbot_app;

-- Verify: app user CANNOT access application data
-- This should fail: SELECT * FROM tanks; (permission denied)
```
