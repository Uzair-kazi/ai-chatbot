---
title: Session Persistence Code Review Fixes
date: 2026-04-24
category: integration-issues
module: backend/session-management
problem_type: integration_issue
component: database
symptoms:
  - API contract violation - conversation history includes timestamps not expected by LLM context
  - Test suite fails with database backend (expects in-memory behavior)
  - Connection pools never closed on shutdown (resource leak)
  - Race condition between session existence check and message insert
  - Misleading comment about message limit enforcement
root_cause: incomplete_setup
resolution_type: code_fix
severity: high
related_components:
  - service_object
  - testing_framework
tags:
  - code-review
  - api-contract
  - race-condition
  - resource-leak
  - test-mocking
  - database-transactions
---

# Session Persistence Code Review Fixes

## Problem

After implementing database-backed session persistence, code review identified six issues that needed fixing before merge:

1. **API contract violation**: `get_conversation_history()` returned timestamps, breaking LLM context expectations
2. **Misleading comment**: Message limit enforcement logic comment was backwards
3. **Test suite broken**: Tests expected in-memory behavior, failed with database backend
4. **Missing documentation**: README.md not created (Unit 5 incomplete)
5. **Resource leak**: Connection pools never closed on shutdown
6. **Race condition**: Separate session check and message insert could fail under concurrent load

These issues prevented the session persistence implementation from being production-ready despite the core functionality working correctly.

## Symptoms

- LLM received unexpected `timestamp` field in conversation history, breaking prompt engineering assumptions
- Tests failed with `AttributeError: 'DatabaseConnection' object has no attribute 'sessions'`
- Connection pool warnings in logs on server shutdown: `ResourceWarning: unclosed connection`
- Intermittent "session not found" errors under concurrent message adds (race condition)
- Comment said "delete oldest messages" but SQL kept newest messages (confusing for maintainers)
- No setup documentation for new developers

## What Didn't Work

### Attempt 1: Keep Timestamps in API Response
- **Reasoning**: "Timestamps might be useful for debugging"
- **Why it failed**: LLM context format is a contract - the original in-memory implementation returned `[{"role": "user", "content": "..."}]` without timestamps. Adding timestamps broke prompt engineering assumptions. The LLM doesn't need timestamps for context, and including them changes the token count and structure.

### Attempt 2: Mock Individual Database Methods
- **Reasoning**: "Mock at the lowest level for maximum control"
- **Why it failed**: Too brittle - every SQL query change broke tests. Mocking `create_session()`, `add_message()`, etc. individually meant tests were coupled to implementation details. When we changed the SQL in `add_message()` to fix the race condition, all the mocks broke.

### Attempt 3: Separate Session Check and Message Insert
- **Initial implementation**: Check if session exists in one query, then insert message in another query
- **Why it failed**: Race condition - session could be deleted or expire between the two queries under concurrent load. Under high concurrency, multiple threads could check the session exists, then all try to insert, but the session expires between check and insert.

## Solution

### Fix 1: API Contract - Remove Timestamps from Response

**Before:**
```python
def get_conversation_history(self, session_id: str) -> list[dict[str, str]]:
    """Get conversation history for a session."""
    with self.db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT role, content, created_at
                FROM chat_messages
                WHERE session_id = %s
                ORDER BY created_at ASC
                """,
                (session_id,)
            )
            messages = cur.fetchall()
            
            # Returns ALL fields including timestamp
            return messages
```

**After:**
```python
def get_conversation_history(self, session_id: str) -> list[dict[str, str]]:
    """Get conversation history for a session."""
    with self.db.get_connection() as conn:
        with conn.cursor() as cur:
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
            
            # Return messages WITHOUT timestamps (for LLM context)
            return [
                {
                    "role": msg["role"],
                    "content": msg["content"]
                }
                for msg in messages
            ]
```

---

### Fix 2: Comment Clarification

**Before:**
```python
# Delete oldest messages beyond limit
cur.execute(
    """
    DELETE FROM chat_messages
    WHERE id IN (
        SELECT id FROM chat_messages
        WHERE session_id = %s
        ORDER BY created_at DESC
        OFFSET %s
    )
    """,
    (session_id, self.max_messages)
)
```

**After:**
```python
# Keep newest N messages, delete older ones beyond limit
cur.execute(
    """
    DELETE FROM chat_messages
    WHERE id IN (
        SELECT id FROM chat_messages
        WHERE session_id = %s
        ORDER BY created_at DESC
        OFFSET %s
    )
    """,
    (session_id, self.max_messages)
)
```

---

### Fix 3: Test Suite - Mock at Connection Level

**Before:**
```python
def test_create_session():
    """Test session creation."""
    service = SessionService()
    session_id = service.create_session()
    
    # Fails: service.sessions doesn't exist anymore
    assert session_id in service.sessions
```

**After:**
```python
@pytest.fixture
def mock_db_connection():
    """Create a mock database connection."""
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_conn.cursor.return_value.__exit__.return_value = None
    return mock_conn, mock_cursor

@pytest.fixture
def session_service(mock_settings, mock_db_connection):
    """Create a session service instance with mocked database."""
    mock_conn, mock_cursor = mock_db_connection
    
    with patch('app.services.session_service.get_app_db') as mock_get_app_db:
        mock_db = MagicMock()
        mock_db.get_connection.return_value.__enter__.return_value = mock_conn
        mock_db.get_connection.return_value.__exit__.return_value = None
        mock_get_app_db.return_value = mock_db
        
        service = SessionService()
        service._mock_conn = mock_conn
        service._mock_cursor = mock_cursor
        yield service

def test_create_session_returns_unique_id(session_service):
    """Happy path: New session is created with unique ID."""
    session_id = session_service.create_session()
    
    assert session_id is not None
    assert isinstance(session_id, str)
    
    # Verify INSERT was called
    session_service._mock_cursor.execute.assert_called()
    assert "INSERT INTO chat_sessions" in session_service._mock_cursor.execute.call_args[0][0]
```

---

### Fix 4: Connection Pool Cleanup

**Before:**
```python
@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Shutting down...")
    # Connection pools never closed - resource leak
```

**After:**
```python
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

---

### Fix 5: Race Condition - Atomic Session Check + Insert

**Before:**
```python
def add_message(self, session_id: str, role: str, content: str, 
                sql_query: Optional[str] = None, row_count: Optional[int] = None) -> bool:
    """Add a message to session history."""
    with self.db.get_connection() as conn:
        with conn.cursor() as cur:
            # Check if session exists (separate query)
            cur.execute(
                "SELECT id FROM chat_sessions WHERE id = %s AND expires_at > %s",
                (session_id, datetime.now(timezone.utc))
            )
            if not cur.fetchone():
                return False
            
            # Insert message (race condition: session could be deleted between queries)
            cur.execute(
                "INSERT INTO chat_messages (session_id, role, content, sql_query, row_count) VALUES (%s, %s, %s, %s, %s)",
                (session_id, role, content, sql_query, row_count)
            )
            conn.commit()
    
    return True
```

**After:**
```python
def add_message(self, session_id: str, role: str, content: str,
                sql_query: Optional[str] = None, row_count: Optional[int] = None) -> bool:
    """Add a message to session history."""
    try:
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                # Insert message atomically - foreign key constraint ensures session exists
                # This eliminates race condition between session check and insert
                try:
                    cur.execute(
                        """
                        INSERT INTO chat_messages (session_id, role, content, sql_query, row_count)
                        SELECT %s, %s, %s, %s, %s
                        WHERE EXISTS (
                            SELECT 1 FROM chat_sessions 
                            WHERE id = %s AND expires_at > %s
                        )
                        RETURNING id
                        """,
                        (session_id, role, content, sql_query, row_count, session_id, datetime.now(timezone.utc))
                    )
                    result = cur.fetchone()
                    if not result:
                        logger.warning(f"Session not found or expired: {session_id}")
                        return False
                except psycopg.IntegrityError:
                    logger.warning(f"Session not found: {session_id}")
                    return False
                
                # ... rest of method (cleanup old messages, update last_activity)
                conn.commit()
        
        return True
    except Exception as e:
        logger.error(f"Failed to add message to session {session_id}: {e}")
        raise
```

---

### Fix 6: Comprehensive Documentation

Created `backend/README.md` with:
- Architecture diagram showing two database users
- Setup instructions for both database users and session tables
- Environment variable documentation with security notes
- API endpoint examples
- Troubleshooting section for common issues
- Session lifecycle explanation
- Testing instructions

## Why This Works

**API contract restoration:** Removing timestamps from the response maintains backward compatibility while keeping audit data in the database. The LLM receives the exact format it expects: `[{"role": "user", "content": "..."}]`. Timestamps are still stored for debugging but not exposed in the API.

**Test mocking strategy:** Mocking at the connection level (not individual methods) provides stability. Tests verify behavior without coupling to SQL implementation details. When we change SQL queries, tests continue to pass as long as the behavior is correct.

**Atomic operations:** Using `INSERT ... SELECT ... WHERE EXISTS` eliminates the race condition by making the session check and message insert a single database operation. The `RETURNING id` clause tells us if the insert succeeded. The foreign key constraint provides a second layer of protection.

**Resource cleanup:** Explicit connection pool closure prevents resource leaks and ensures clean shutdown. The try/except blocks ensure one pool's failure doesn't prevent the other from closing.

**Documentation completeness:** Comprehensive README enables new developers to set up the system without tribal knowledge. Includes troubleshooting for common issues discovered during development.

## Prevention

### Code Review Checklist

When implementing database-backed services:

- [ ] **API contracts preserved**: Compare return types with original implementation
- [ ] **Comments match code**: SQL logic should match comment descriptions
- [ ] **Tests updated**: Mock at stable interfaces (connection level, not method level)
- [ ] **Resource cleanup**: Add shutdown handlers for connection pools, file handles, etc.
- [ ] **Race conditions**: Use atomic operations (CTEs, transactions) instead of separate queries
- [ ] **Documentation complete**: README covers setup, configuration, troubleshooting

### Test Pattern for Database Services

```python
# Good: Mock at connection level
@pytest.fixture
def mock_db_connection():
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    return mock_conn, mock_cursor

@pytest.fixture
def service(mock_db_connection):
    mock_conn, mock_cursor = mock_db_connection
    
    with patch('app.services.my_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        mock_db.get_connection.return_value.__enter__.return_value = mock_conn
        mock_get_db.return_value = mock_db
        
        yield MyService()

# Bad: Mock individual methods
@pytest.fixture
def service():
    service = MyService()
    service.create_session = MagicMock()  # Brittle, breaks on refactor
    return service
```

### Atomic Database Operations Pattern

```python
# Bad: Separate check and insert (race condition)
cur.execute("SELECT id FROM sessions WHERE id = %s", (session_id,))
if cur.fetchone():
    cur.execute("INSERT INTO messages (session_id, content) VALUES (%s, %s)", (session_id, content))

# Good: Atomic insert with existence check
cur.execute(
    """
    INSERT INTO messages (session_id, content)
    SELECT %s, %s
    WHERE EXISTS (SELECT 1 FROM sessions WHERE id = %s AND expires_at > %s)
    RETURNING id
    """,
    (session_id, content, session_id, datetime.now(timezone.utc))
)
if not cur.fetchone():
    # Session doesn't exist or is expired
    return False
```

### Shutdown Handler Pattern

```python
@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup resources on shutdown."""
    # Close each resource independently with error handling
    resources = [
        ("readonly pool", lambda: get_db().close()),
        ("app pool", lambda: get_app_db().close()),
        ("cache", lambda: get_cache().close()),
    ]
    
    for name, cleanup_fn in resources:
        try:
            cleanup_fn()
            logger.info(f"Closed {name}")
        except Exception as e:
            logger.error(f"Error closing {name}: {e}")
```

### API Contract Preservation Pattern

When migrating from in-memory to database storage:

1. **Document the original API contract** before starting migration
2. **Write tests that verify the contract** (return types, field names, data structure)
3. **Run tests against both implementations** to ensure parity
4. **Store additional data internally** (timestamps, metadata) but don't expose it unless the contract requires it

Example:
```python
# Original contract (in-memory)
def get_history(self, session_id: str) -> list[dict[str, str]]:
    return [{"role": "user", "content": "..."}]

# Database implementation - preserve contract
def get_history(self, session_id: str) -> list[dict[str, str]]:
    # Query includes created_at for ordering
    cur.execute("SELECT role, content, created_at FROM messages WHERE session_id = %s ORDER BY created_at", (session_id,))
    messages = cur.fetchall()
    
    # But return only role and content (contract requirement)
    return [{"role": msg["role"], "content": msg["content"]} for msg in messages]
```

## Related Issues

- Session persistence implementation: `docs/solutions/best-practices/session-persistence-postgresql-migration-2026-04-24.md`
- Implementation plan: `docs/plans/2026-04-24-002-fix-session-persistence-review-findings-plan.md`
- Original session persistence plan: `docs/plans/2026-04-24-001-feat-session-persistence-database-plan.md`
