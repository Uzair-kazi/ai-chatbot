---
title: feat: Persist chat sessions to PostgreSQL database
type: feat
status: active
date: 2026-04-24
origin: docs/brainstorms/session-persistence-requirements.md
---

# feat: Persist chat sessions to PostgreSQL database

## Overview

Migrate chat session storage from in-memory Python dictionary to PostgreSQL database tables. This enables sessions to survive server restarts, provides conversation history for debugging, and prepares the system for horizontal scaling. The implementation maintains the existing API contract while adding a separate database user with write permissions for session data.

## Problem Frame

Chat sessions are currently stored in-memory (`backend/app/services/session_service.py`), causing session loss on server restart, no conversation history audit trail, and inability to scale horizontally. This is the highest-impact limitation from the code review for the current development phase. Users lose conversation context during development when the server restarts, and there's no way to review past conversations for debugging.

## Requirements Trace

- R1. Sessions survive server restart - persist to database instead of memory
- R2. Conversation history persists - store messages in database with timestamps
- R3. Expired sessions cleaned up automatically - background task deletes old sessions
- R4. Security model maintained - separate read-only and write database users
- R5. API contract unchanged - existing endpoints work identically
- R6. Tests pass - all existing tests continue to pass, new tests verify persistence

**Origin:** docs/brainstorms/session-persistence-requirements.md

## Scope Boundaries

### In Scope
- Database schema for `chat_sessions` and `chat_messages` tables
- SQL script to create `chatbot_app` user with session table permissions
- Second database connection pool for app user
- Session service rewrite to use database queries
- Background cleanup task for expired sessions (FastAPI async task)
- Updated tests for database-backed session service
- Documentation updates (setup instructions, environment variables)

### Out of Scope
- Authentication/user management
- Session sharing or multi-user support
- Advanced analytics or reporting UI
- Redis or caching layers
- Migration of existing in-memory sessions (acceptable to lose on upgrade)
- Rate limiting (separate concern)
- Query timeout enforcement (separate concern)
- Integration tests with real database (unit tests with mocks sufficient)

## Context & Research

### Relevant Code and Patterns

**Database Connection Pattern:**
- `backend/app/core/database.py` - `DatabaseConnection` class with psycopg3 connection pooling
- Singleton pattern via `get_db()` function
- Context manager for connection lifecycle
- `dict_row` factory for dictionary-style results

**Configuration Pattern:**
- `backend/app/core/config.py` - Pydantic Settings with `.env` loading
- Singleton via `get_settings()` function
- Validation in `validate_config()` method

**Service Pattern:**
- `backend/app/services/session_service.py` - Current in-memory implementation
- Singleton via `get_session_service()` function
- Thread-safe with `threading.Lock`
- 60-minute timeout, 10-message history limit

**FastAPI Lifecycle:**
- `backend/app/main.py` - `@app.on_event("startup")` and `@app.on_event("shutdown")` hooks
- No existing background tasks - uses synchronous startup only

**Testing Pattern:**
- `backend/tests/test_session_service.py` - Pytest with fixtures
- Mock settings via `monkeypatch`
- Tests cover happy path, edge cases, thread safety

### Institutional Learnings

None directly applicable - this is the first database-backed session implementation in this codebase.

### External References

- psycopg3 documentation: https://www.psycopg.org/psycopg3/docs/
- FastAPI background tasks: https://fastapi.tiangolo.com/tutorial/background-tasks/
- PostgreSQL CASCADE behavior: https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-FK

## Key Technical Decisions

**Separate database users for security:**
- Keep `chatbot_readonly` for tank data queries (SELECT only)
- Add `chatbot_app` for session operations (full access to session tables only)
- Maintains least-privilege security model
- Minimal configuration overhead (one extra connection string)
- **Session fixation protection:** New session ID generated on every `create_session()` call using cryptographically secure `uuid.uuid4()`. No session ID reuse or prediction possible.

**Two connection pool instances:**
- Create separate `DatabaseConnection` instance for chatbot_app database user
- Query service continues using readonly connection (chatbot_readonly user)
- Session service uses chatbot_app connection
- Simpler than modifying `DatabaseConnection` to support multiple pools per instance
- Both pools use same settings: min_size=1, max_size=10, timeout=30

**FastAPI background tasks for cleanup:**
- Use `asyncio.create_task()` in startup event
- No additional dependencies (APScheduler not needed)
- Sufficient for periodic cleanup every 5 minutes
- Can upgrade to APScheduler later if more complex scheduling needed

**ON DELETE CASCADE for messages:**
- When session deleted, messages automatically deleted
- Simplifies cleanup logic
- No orphaned messages

**No migration of existing sessions:**
- In-memory sessions are ephemeral by design
- Development/staging environment - acceptable to lose
- Simpler implementation
- Users can start new conversations after upgrade

**Store SQL queries for audit only:**
- Valuable for debugging and analytics
- Never re-executed (security requirement)
- Treated as untrusted data
- Minimal storage overhead

## Open Questions

### Resolved During Planning

- **Q: Should DatabaseConnection support multiple pools per instance?**  
  A: No - create separate instances. Simpler, clearer ownership, follows existing singleton pattern.

- **Q: Where should cleanup task live?**  
  A: In `main.py` startup event. Lifecycle management belongs with app initialization.

- **Q: How to handle database connection failures in session operations?**  
  A: Raise exceptions, let FastAPI error handlers manage HTTP responses. Consistent with existing error handling.

- **Q: Should we add indexes on `chat_messages.role`?**  
  A: No - not needed initially. Role filtering is rare, and table will be small.

### Deferred to Implementation

- Exact cleanup task interval (start with 5 minutes, adjust if needed)
- Whether to add `chat_messages.metadata` jsonb column (defer until needed)
- Connection pool size for chatbot_app user (start with same as readonly: min=1, max=10)
- Session ID rotation policy (not needed for single-user development environment, revisit for production)
- Rate limiting on session creation (separate concern, address with broader rate limiting work)
- Session data encryption at rest (rely on database-level encryption, revisit for compliance requirements)

## Implementation Units

- [ ] **Unit 1: Database Schema and Permissions**

**Goal:** Create database tables for sessions and messages, and set up app database user with appropriate permissions.

**Requirements:** R1, R2, R4

**Dependencies:** None

**Files:**
- Create: `backend/scripts/create_session_tables.sql`
- Create: `backend/scripts/setup_app_user.sql`

**Approach:**

**`chat_sessions` table schema:**
```sql
CREATE TABLE chat_sessions (
    id UUID PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    last_activity TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    metadata JSONB
);
CREATE INDEX idx_chat_sessions_last_activity ON chat_sessions(last_activity);
CREATE INDEX idx_chat_sessions_expires_at ON chat_sessions(expires_at);
```

**`chat_messages` table schema:**
```sql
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

**`chatbot_app` user permissions:**
- GRANT INSERT, UPDATE, DELETE, SELECT ON chat_sessions, chat_messages TO chatbot_app
- GRANT USAGE, SELECT ON SEQUENCE chat_messages_id_seq TO chatbot_app
- No access to tank data tables
- Include verification queries in comments

**Security notes:**
- Session IDs generated using Python's `uuid.uuid4()` (cryptographically secure random)
- Stored SQL queries are for audit only, never re-executed, properly escaped when displayed
- Connection strings stored in `.env` file (gitignored), never logged or exposed in error messages

**Patterns to follow:**
- `backend/scripts/setup_db_user.sql` - SQL script structure and comments

**Test scenarios:**
- Happy path: Tables created successfully with correct schema
- Happy path: App user can INSERT/SELECT/UPDATE/DELETE on session tables
- Happy path: App user cannot access tank data tables (permission denied)
- Happy path: Foreign key CASCADE deletes messages when session deleted
- Happy path: Indexes exist on expected columns
- Verification: Run `\d chat_sessions` and `\d chat_messages` to inspect schema
- Verification: Run `SELECT grantee, privilege_type FROM information_schema.role_table_grants WHERE grantee = 'chatbot_app'` to verify permissions

**Verification:**
- Tables exist with correct columns and types
- Indexes exist on specified columns
- Foreign key constraint with CASCADE behavior works
- App user has correct permissions (can write to session tables, cannot access tank tables)

---

- [ ] **Unit 2: Configuration for App Database Connection**

**Goal:** Add `APP_DATABASE_URL` configuration and create second database connection instance.

**Requirements:** R4

**Dependencies:** Unit 1

**Files:**
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/core/database.py`
- Modify: `backend/.env.example`
- Test: `backend/tests/test_config.py`
- Test: `backend/tests/test_database.py`

**Approach:**
- Add `app_database_url: str` field to `Settings` class
- Add validation that `app_database_url` is set
- Create `get_app_db()` function that returns separate `DatabaseConnection` instance for chatbot_app user
- Update `.env.example` with `APP_DATABASE_URL` and security notes (never commit credentials, use secrets management in production)
- Keep existing `get_db()` for readonly connection (no changes to query service)
- **Security:** Ensure database connection strings are never logged (mask in error messages, exclude from logging output)

**Patterns to follow:**
- `backend/app/core/config.py` - Existing Settings class structure
- `backend/app/core/database.py` - Existing DatabaseConnection and get_db() pattern

**Test scenarios:**
- Happy path: Config loads with both DATABASE_URL and APP_DATABASE_URL
- Happy path: `get_app_db()` returns DatabaseConnection instance
- Happy path: `get_app_db()` returns same instance on multiple calls (singleton)
- Happy path: `get_db()` and `get_app_db()` return different instances
- Edge case: Missing APP_DATABASE_URL raises clear validation error
- Edge case: Invalid APP_DATABASE_URL format raises clear error

**Verification:**
- Settings class has `app_database_url` field
- `get_app_db()` function exists and returns DatabaseConnection
- `.env.example` documents new variable with security notes
- Config validation catches missing APP_DATABASE_URL
- Tests pass

---

- [ ] **Unit 3: Database-Backed Session Service**

**Goal:** Rewrite SessionService to use database queries instead of in-memory dictionary.

**Requirements:** R1, R2, R5

**Dependencies:** Unit 2

**Files:**
- Modify: `backend/app/services/session_service.py`
- Test: `backend/tests/test_session_service.py`

**Approach:**
- Remove `self.sessions` dictionary and `self.lock`
- Use `get_app_db()` for database connection
- `create_session()`: Generate UUID with `uuid.uuid4()` (cryptographically secure), INSERT into `chat_sessions` with `expires_at` = now + timeout
- `add_message()`: INSERT into `chat_messages`, enforce 10-message limit by deleting oldest messages beyond limit for that session
- `get_session()`: SELECT from `chat_sessions` WHERE id = ? AND expires_at > now, UPDATE `last_activity` and `expires_at` in same transaction
- `get_conversation_history()`: SELECT from `chat_messages` WHERE session_id = ? ORDER BY `created_at` ASC LIMIT 10
- `cleanup_expired_sessions()`: DELETE FROM `chat_sessions` WHERE `expires_at` < now (CASCADE deletes messages)
- `delete_session()`: DELETE FROM `chat_sessions` WHERE id = ? (CASCADE deletes messages)
- `get_active_session_count()`: SELECT COUNT(*) FROM `chat_sessions` WHERE `expires_at` > now
- Keep same method signatures (no API changes)
- **Concurrency:** Database handles concurrent access via MVCC (Multi-Version Concurrency Control). Use READ COMMITTED isolation level (PostgreSQL default). Session expiration check and update happen in single transaction to avoid race conditions.
- **Error handling:** Wrap all database operations in try/except, raise ConnectionError for connection failures, raise appropriate exceptions for query errors

**Patterns to follow:**
- `backend/app/core/database.py` - Connection context manager pattern
- `backend/app/services/query_service.py` - Database query execution with error handling

**Test scenarios:**
- Happy path: Create session inserts row with correct expires_at
- Happy path: Add message inserts row with correct session_id, role, content, timestamp
- Happy path: Get session returns data and updates last_activity
- Happy path: Get conversation history returns messages in chronological order
- Happy path: Session history limited to 10 messages (older messages deleted)
- Happy path: Cleanup expired sessions deletes old sessions and returns count
- Happy path: Delete session removes session and cascades to messages
- Happy path: Get active session count returns correct number
- Edge case: Add message to nonexistent session returns False
- Edge case: Get nonexistent session returns None
- Edge case: Get expired session returns None and deletes it
- Edge case: Get conversation history for nonexistent session returns empty list
- Error path: Database connection failure raises ConnectionError
- Error path: Database query error raises appropriate exception
- Integration: Last activity updated when messages added
- Integration: Messages include timestamp in ISO format
- Integration: Foreign key CASCADE deletes messages when session deleted

**Verification:**
- All existing test scenarios pass with database backend
- Sessions persist across service restarts (manual verification)
- Conversation history retrieved in correct order
- Expired sessions cleaned up correctly
- API contract unchanged (same method signatures and return types)

---

- [ ] **Unit 4: Background Cleanup Task**

**Goal:** Add periodic background task to clean up expired sessions.

**Requirements:** R3

**Dependencies:** Unit 3

**Files:**
- Modify: `backend/app/main.py`

**Approach:**
- Add async function `cleanup_sessions_periodically()` that runs infinite loop
- Sleep 300 seconds (5 minutes) between cleanup runs
- Wrap `session_service.cleanup_expired_sessions()` in try/except to catch and log errors without crashing task
- Log cleanup count on success, log errors on failure
- Use `asyncio.create_task()` in `startup_event()` to start background task
- No changes to `shutdown_event()` (task stops when app stops, asyncio handles cancellation)

**Patterns to follow:**
- `backend/app/main.py` - Existing startup_event structure

**Test scenarios:**
Test expectation: none -- background task is infrastructure, tested via manual verification and logs

**Verification:**
- Background task starts on app startup
- Cleanup runs every 5 minutes (check logs)
- Expired sessions are deleted (check database)
- Cleanup count logged correctly
- Task stops when app shuts down

---

- [ ] **Unit 5: Documentation Updates**

**Goal:** Update documentation with setup instructions and environment variable configuration.

**Requirements:** R6

**Dependencies:** Unit 1, Unit 2

**Files:**
- Modify: `backend/README.md`

**Approach:**
- Add `APP_DATABASE_URL` to environment variables section
- Add setup instructions for running `create_session_tables.sql` and `setup_app_user.sql`
- Document that existing in-memory sessions will be lost on upgrade
- Add verification steps for database setup
- Update troubleshooting section with session-related issues

**Patterns to follow:**
- `backend/README.md` - Existing documentation structure

**Test scenarios:**
Test expectation: none -- documentation unit, no behavioral logic to test

**Verification:**
- README documents APP_DATABASE_URL configuration
- Setup instructions include SQL script execution
- Upgrade notes mention session loss
- Verification steps included for database setup

## System-Wide Impact

- **Interaction graph:** Session service now depends on app database connection. API routes continue to call session service with same interface. Background cleanup task runs independently in main.py.
- **Error propagation:** Database connection failures in session operations raise exceptions that bubble up to FastAPI error handlers, which return appropriate HTTP error responses (500 for database errors, 404 for session not found).
- **State lifecycle risks:** Sessions now persist across restarts. Expired sessions cleaned up by background task every 5 minutes. Messages cascade-deleted when session deleted. No partial-write risk (database transactions handle atomicity).
- **API surface parity:** No changes to API endpoints or response formats. Session service maintains same method signatures.
- **Integration coverage:** Unit tests with mocked database verify session service logic. Manual verification needed for: sessions survive restart, cleanup task runs periodically, foreign key CASCADE works.
- **Unchanged invariants:** API contract (request/response formats, endpoint paths, status codes) remains identical. Session timeout behavior (60 minutes) unchanged. Message history limit (10 messages) unchanged.

## Risks & Dependencies

| Risk | Mitigation |
|------|------------|
| Database write permissions misconfigured | Provide tested SQL scripts with verification queries, include permission check in setup docs |
| Session table grows unbounded | Automatic cleanup task runs every 5 minutes, expires_at column enforces lifecycle |
| Database connection pool exhaustion | Separate connection pool for app user (min=1, max=10), monitor pool metrics in logs |
| Performance degradation with many sessions | Add indexes on key columns (last_activity, session_id, created_at), PostgreSQL handles <100 concurrent sessions easily |
| Breaking existing tests | Run full test suite after each unit, update mocks to match database behavior |
| Background cleanup task fails silently | Log cleanup count and errors, monitor logs for cleanup activity |

## Documentation / Operational Notes

**Setup:**
1. Run `backend/scripts/create_session_tables.sql` as PostgreSQL superuser
2. Run `backend/scripts/setup_app_user.sql` as PostgreSQL superuser
3. Add `APP_DATABASE_URL` to `.env` file
4. Restart server (existing in-memory sessions will be lost)

**Monitoring:**
- Check logs for cleanup task activity every 5 minutes
- Monitor database connection pool metrics
- Watch for database connection errors in session operations

**Rollback:**
- Revert code changes
- Drop session tables if needed: `DROP TABLE chat_messages; DROP TABLE chat_sessions;`
- Revoke app user permissions if needed: `DROP USER chatbot_app;`

## Sources & References

- **Origin document:** [docs/brainstorms/session-persistence-requirements.md](docs/brainstorms/session-persistence-requirements.md)
- Current implementation: `backend/app/services/session_service.py`
- Database connection: `backend/app/core/database.py`
- Configuration: `backend/app/core/config.py`
- Existing setup script: `backend/scripts/setup_db_user.sql`
- Test patterns: `backend/tests/test_session_service.py`, `backend/tests/test_database.py`
