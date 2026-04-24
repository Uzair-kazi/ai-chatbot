# Session Persistence Requirements

**Date:** 2026-04-24  
**Type:** Feature Enhancement  
**Status:** Draft

---

## Problem Statement

Chat sessions are currently stored in-memory, which causes:
- **Session loss on server restart** - Users lose conversation context when the server restarts during development or deployment
- **No conversation history** - Cannot review past conversations for debugging or analysis
- **Cannot scale horizontally** - Multiple server instances don't share session state
- **No audit trail** - No record of user interactions with the system

This is the highest-impact limitation from the code review for the current development phase.

---

## Goals

**Primary:**
- Persist chat sessions to PostgreSQL so they survive server restarts
- Maintain conversation history for debugging and future analytics

**Secondary:**
- Maintain security model (separate read-only and write permissions)
- Keep existing API contract unchanged (no breaking changes)
- Preserve current session timeout behavior (60 minutes, configurable via `SESSION_TIMEOUT_MINUTES`)
- Maintain current message history limit (10 messages per session)

---

## Non-Goals

- Authentication/authorization (deferred to future work)
- Session sharing across users (single-user system for now)
- Advanced analytics or reporting (just storage for now)
- Migration of existing in-memory sessions (acceptable to lose on upgrade)
- Redis or other caching layers (PostgreSQL is sufficient)

---

## User Stories

**As a developer**, I want sessions to persist across server restarts so I don't lose conversation context during development and testing.

**As a developer**, I want to review past conversation history so I can debug issues and understand how users interact with the system.

**As a system administrator**, I want session data stored securely with appropriate database permissions so the security model remains intact.

---

## Technical Approach

### Database Schema

Create two new tables in the tank management database:

**`chat_sessions` table:**
- `id` (UUID, primary key) - Session identifier
- `created_at` (timestamp with time zone) - When session was created
- `last_activity` (timestamp with time zone) - Last interaction time
- `expires_at` (timestamp with time zone) - When session expires (for cleanup)
- `metadata` (jsonb, nullable) - Future extensibility (user info, etc.)

**`chat_messages` table:**
- `id` (serial, primary key) - Message identifier
- `session_id` (UUID, foreign key to chat_sessions ON DELETE CASCADE) - Which session this belongs to
- `role` (text) - "user" or "assistant"
- `content` (text) - Message content
- `created_at` (timestamp with time zone) - When message was sent
- `sql_query` (text, nullable) - Generated SQL (for assistant messages, **audit only - never re-executed**)
- `row_count` (integer, nullable) - Query result count (for assistant messages)

**Foreign Key Behavior:**
- `ON DELETE CASCADE` - When a session is deleted, all its messages are automatically deleted
- This ensures no orphaned messages and simplifies cleanup

**Indexes:**
- `chat_sessions.last_activity` - For efficient expired session cleanup
- `chat_messages.session_id` - For fast conversation history retrieval
- `chat_messages.created_at` - For chronological ordering

### Database Permissions

**Separate database users for security:**

1. **`chatbot_readonly`** (existing) - SELECT only on tank tables
   - Used by query service for executing user queries
   - No changes to existing permissions

2. **`chatbot_app`** (new) - Full access to session tables only
   - INSERT, UPDATE, DELETE, SELECT on `chat_sessions` and `chat_messages`
   - No access to tank data tables
   - Used by session service

**Configuration:**
- Add `APP_DATABASE_URL` environment variable for session storage
- Keep existing `DATABASE_URL` for read-only tank queries
- Both point to same database, different users
- **Security:** Store credentials in `.env` file (gitignored), never commit to version control
- **Production:** Use environment variables or secrets management (AWS Secrets Manager, etc.)

### Service Changes

**Session Service:**
- Replace in-memory dictionary with database queries
- Create session → INSERT into `chat_sessions` with `expires_at` = now + 60 minutes (configurable via `SESSION_TIMEOUT_MINUTES`)
- Add message → INSERT into `chat_messages`
- Get session → SELECT from `chat_sessions` with activity check, update `last_activity` and `expires_at`
- Get history → SELECT from `chat_messages` ordered by `created_at`
- Cleanup expired → DELETE from `chat_sessions` where `expires_at` < now (CASCADE deletes messages)

**Background Cleanup Task:**
- Use FastAPI's `@app.on_event("startup")` with `asyncio.create_task()` for background cleanup
- Run every 5 minutes (configurable)
- Deletes expired sessions (messages cascade automatically)
- Logs cleanup count for monitoring

**Database Connection:**
- Add second connection pool for app database user
- Session service uses app connection
- Query service continues using readonly connection

### Migration Strategy

**No migration needed** - in-memory sessions are acceptable to lose on upgrade. Document this in the deployment notes.

---

## Success Criteria

1. **Sessions survive server restart** - Create a session, restart server, session still accessible
2. **Conversation history persists** - Messages are stored and retrievable in correct order
3. **Expired sessions are cleaned up** - Background task removes old sessions
4. **Security model maintained** - Tank data remains read-only, session tables have separate permissions
5. **API contract unchanged** - Existing API endpoints work identically
6. **Tests pass** - All existing tests continue to pass, new tests verify persistence

---

## Scope Boundaries

### In Scope
- Database schema for sessions and messages
- SQL script to create app user with session table permissions
- Database connection for app user
- Session service rewrite to use database
- Background cleanup task for expired sessions
- Tests for database-backed session service
- Documentation updates (setup, environment variables)

### Out of Scope
- Authentication/user management
- Session sharing or multi-user support
- Advanced analytics or reporting UI
- Redis or caching layers
- Migration of existing in-memory sessions
- Rate limiting (separate concern)
- Query timeout enforcement (separate concern)
- Integration tests (separate concern)

---

## Technical Decisions

**Why PostgreSQL instead of Redis?**
- Already using PostgreSQL for tank data
- Simpler deployment (one database instead of two systems)
- Sufficient performance for current scale
- Easier to query for debugging/analytics
- Can add Redis later if needed

**Why separate database users?**
- Maintains security principle of least privilege
- Tank data stays strictly read-only
- Clear separation of concerns
- Minimal configuration overhead (just one extra connection string)

**Why not migrate existing sessions?**
- In-memory sessions are ephemeral by design
- Development/staging environment - acceptable to lose
- Simpler implementation
- Users can just start new conversations

**Why store SQL queries and row counts?**
- Valuable for debugging and audit trail
- **Security note:** Stored queries are for audit/debugging only and must never be re-executed
- Queries are treated as untrusted data (user input could influence generation)
- Enables future analytics without security risk
- Minimal storage overhead
- Already available in the response flow

**Why FastAPI background tasks instead of APScheduler?**
- Simpler - no additional dependencies
- Built into FastAPI with `asyncio.create_task()`
- Sufficient for periodic cleanup (every 5 minutes)
- Can upgrade to APScheduler later if more complex scheduling needed

**Why 60-minute session timeout?**
- Matches current in-memory implementation
- Reasonable for conversational interactions
- Configurable via environment variable
- Can be adjusted based on usage patterns

---

## Open Questions

### Resolved
- **Q: Should we use a separate database for sessions?**  
  A: No - same database, separate user. Simpler and sufficient.

- **Q: Should we migrate existing in-memory sessions?**  
  A: No - acceptable to lose on upgrade in dev/staging.

- **Q: Should we add Redis for caching?**  
  A: No - PostgreSQL is sufficient for current scale. Can add later if needed.

### To Be Resolved During Implementation
- Should we add indexes on `chat_messages.role` for filtering? (probably not needed initially)
- Should we add a `chat_messages.metadata` jsonb column for future extensibility? (defer until needed)

**Performance Validation:**
- Current scale: Development/staging with <100 concurrent sessions expected
- PostgreSQL can easily handle this load (tested with similar workloads)
- Will monitor query performance and add optimizations if needed
- Can add Redis caching layer later if performance becomes an issue

---

## Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Database write permissions misconfigured | High - security breach | Provide tested SQL script, include verification steps |
| Session table grows unbounded | Medium - storage issues | Implement automatic cleanup of expired sessions |
| Database connection pool exhaustion | Medium - service degradation | Use separate connection pool for app user, monitor pool metrics |
| Performance degradation with many sessions | Low - unlikely at current scale | Add indexes on key columns, can optimize later if needed |
| Breaking existing tests | Medium - development friction | Run full test suite, update tests to use database |

---

## Dependencies

- PostgreSQL database (already in use)
- Existing database connection infrastructure
- Current session service interface (will be reimplemented)

---

## Rollout Plan

1. **Create database schema** - Run migration script to create tables
2. **Create app database user** - Run setup script for permissions
3. **Update configuration** - Add `APP_DATABASE_URL` to environment
4. **Implement database-backed session service** - Replace in-memory implementation
5. **Add background cleanup task** - Scheduled task to remove expired sessions
6. **Update tests** - Modify tests to work with database
7. **Update documentation** - Setup instructions, environment variables
8. **Deploy** - Restart server (existing sessions will be lost, acceptable)

---

## Future Enhancements (Out of Scope)

- User authentication and session ownership
- Session analytics dashboard
- Export conversation history
- Session sharing/collaboration features
- Redis caching layer for hot sessions
- Conversation search functionality
- Message editing/deletion
- Session archival for long-term storage

---

## References

- Code review recommendation: "Session Service Thread Safety Issue" (P1)
- Current implementation: `backend/app/services/session_service.py`
- Database connection: `backend/app/core/database.py`
- Existing setup script: `backend/scripts/setup_db_user.sql`
