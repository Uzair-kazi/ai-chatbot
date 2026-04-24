---
title: fix: Address session persistence code review findings
type: fix
status: active
date: 2026-04-24
origin: Code review of session persistence implementation
---

# fix: Address session persistence code review findings

## Overview

Address P1 and P2 findings from the code review of the session persistence implementation. The core implementation is solid, but there are API contract violations, misleading comments, missing tests, incomplete documentation, and resource cleanup issues that should be fixed before merging.

## Problem Frame

The session persistence implementation (migrating from in-memory to PostgreSQL) was reviewed and found to be production-ready with minor issues:
- P1 #1: API contract violation - `get_conversation_history()` returns timestamps but LLM context expects messages without timestamps
- P1 #4: Misleading comment about message limit enforcement logic
- P1 #2: Test suite needs updating for database backend (currently expects in-memory behavior)
- Unit 5 incomplete: README.md documentation missing
- P2 #5: Connection pools never closed on app shutdown
- P2 #7: Race condition between session existence check and message insert

## Requirements Trace

- R1. Fix API contract violation in conversation history (P1 #1)
- R2. Clarify message limit enforcement comment (P1 #4)
- R3. Update test suite for database backend (P1 #2)
- R4. Complete Unit 5 documentation (README.md)
- R5. Add connection pool cleanup on shutdown (P2 #5)
- R6. Fix race condition in add_message (P2 #7)

## Scope Boundaries

### In Scope
- Fixing P1 findings (API contract, comment, tests)
- Completing missing Unit 5 (documentation)
- Addressing P2 #5 (connection cleanup) and P2 #7 (race condition)

### Out of Scope
- P2 #6: SQL query sanitization (advisory - audit-only field, low risk)
- P2 #8: .env file in version control (advisory - user already aware)
- P3 #9: Cleanup task logging verbosity (advisory - minor noise)
- P3 #10: Test connection script location (advisory - utility script)

## Context & Research

### Relevant Code and Patterns

**Current implementation:**
- `backend/app/services/session_service.py` - Database-backed session service
- `backend/app/core/database.py` - Connection pool management
- `backend/app/main.py` - FastAPI lifecycle hooks
- `backend/tests/test_session_service.py` - Test suite expecting in-memory behavior

**Testing patterns:**
- `backend/tests/test_database.py` - Shows how to mock DatabaseConnection
- `backend/tests/test_query_service.py` - Shows database service testing patterns

### Institutional Learnings

None directly applicable - this is fixing issues in new code.

### External References

- pytest mocking: https://docs.pytest.org/en/stable/how-to/monkeypatch.html
- psycopg3 connection pools: https://www.psycopg.org/psycopg3/docs/advanced/pool.html

## Key Technical Decisions

**API contract restoration:**
- Remove timestamps from `get_conversation_history()` return value to match original in-memory behavior
- Timestamps are still stored in database for audit, just not returned in LLM context

**Test strategy:**
- Mock the database connection at the `get_app_db()` level
- Use pytest fixtures to provide mock database responses
- Keep existing test scenarios, update implementation to work with mocks

**Connection cleanup:**
- Add shutdown handler in `main.py` to close both connection pools
- Call `.close()` on both `get_db()` and `get_app_db()` instances

**Race condition fix:**
- Combine session check and message insert into single transaction
- Use `INSERT ... RETURNING` to verify session exists in one query

## Open Questions

### Resolved During Planning

None - all fixes are straightforward.

### Deferred to Implementation

- Exact mock structure for database fixtures (will be determined when writing tests)

## Implementation Units

- [ ] **Unit 1: Fix API Contract in Conversation History**

**Goal:** Remove timestamps from `get_conversation_history()` return value to restore original API contract.

**Requirements:** R1

**Dependencies:** None

**Files:**
- Modify: `backend/app/services/session_service.py`

**Approach:**
- In `get_conversation_history()`, change the return list comprehension to exclude `timestamp` field
- Keep the database query unchanged (still SELECT created_at for ordering)
- Return only `{"role": "...", "content": "..."}` format for LLM context

**Patterns to follow:**
- Original in-memory implementation returned messages without timestamps

**Test scenarios:**
- Happy path: `get_conversation_history()` returns list of dicts with only `role` and `content` keys
- Happy path: Returned messages are in chronological order (oldest first)
- Edge case: Empty session returns empty list
- Integration: Timestamps are still stored in database but not returned

**Verification:**
- `get_conversation_history()` return value matches `[{"role": "user"|"assistant", "content": "..."}]` format
- No `timestamp` key in returned dictionaries
- Existing API routes continue to work without changes

---

- [ ] **Unit 2: Clarify Message Limit Comment**

**Goal:** Fix misleading comment about message limit enforcement logic.

**Requirements:** R2

**Dependencies:** None

**Files:**
- Modify: `backend/app/services/session_service.py`

**Approach:**
- Update comment from "delete oldest messages beyond limit" to "keep newest N messages, delete older ones"
- The SQL logic is correct (ORDER BY created_at DESC OFFSET N keeps newest N)
- Only the comment is misleading

**Patterns to follow:**
- Clear, accurate inline comments

**Test scenarios:**
Test expectation: none -- comment-only change, no behavioral logic

**Verification:**
- Comment accurately describes the SQL query behavior

---

- [ ] **Unit 3: Update Test Suite for Database Backend**

**Goal:** Update test suite to work with database-backed session service using mocks.

**Requirements:** R3

**Dependencies:** None

**Files:**
- Modify: `backend/tests/test_session_service.py`

**Approach:**
- Add pytest fixture that mocks `get_app_db()` to return a mock DatabaseConnection
- Mock the connection context manager and cursor operations
- Update test expectations to match database behavior (e.g., timestamps in ISO format)
- Keep all existing test scenarios, just update the mocking layer
- Follow the pattern from `test_database.py` for mocking psycopg3 connections

**Patterns to follow:**
- `backend/tests/test_database.py` - Shows how to mock DatabaseConnection and psycopg3 operations
- `backend/tests/test_query_service.py` - Shows database service testing patterns

**Test scenarios:**
- Happy path: All existing test scenarios pass with database mocks
- Happy path: Mock database connection is properly set up and torn down
- Edge case: Database connection failures are handled correctly
- Integration: Test fixtures properly isolate tests from each other

**Verification:**
- All tests in `test_session_service.py` pass
- Tests use mocked database connections, not real database
- Test coverage remains at same level as before

---

- [ ] **Unit 4: Add Connection Pool Cleanup**

**Goal:** Close database connection pools on application shutdown to prevent resource leaks.

**Requirements:** R5

**Dependencies:** None

**Files:**
- Modify: `backend/app/main.py`
- Modify: `backend/app/core/database.py`

**Approach:**
- In `main.py`, update `shutdown_event()` to call cleanup on both connection pools
- Import `get_db` and `get_app_db` in main.py
- Call `.close()` on both instances if they exist
- In `database.py`, ensure `.close()` is idempotent (safe to call multiple times)

**Patterns to follow:**
- Existing `shutdown_event()` structure in `main.py`
- Existing `.close()` method in `DatabaseConnection` class

**Test scenarios:**
Test expectation: none -- shutdown infrastructure, tested via manual verification

**Verification:**
- Connection pools are closed when app shuts down
- No resource leak warnings in logs
- `.close()` can be called multiple times safely

---

- [ ] **Unit 5: Fix Race Condition in add_message**

**Goal:** Eliminate race condition between session existence check and message insert.

**Requirements:** R6

**Dependencies:** None

**Files:**
- Modify: `backend/app/services/session_service.py`

**Approach:**
- Combine session check and message insert into single query
- Use a CTE or subquery to verify session exists and is not expired
- If session doesn't exist or is expired, the INSERT will fail with foreign key violation
- Catch the exception and return False (same behavior as before)
- This makes the operation atomic - no race condition possible

**Patterns to follow:**
- PostgreSQL foreign key constraints for data integrity
- Try/except pattern for handling constraint violations

**Test scenarios:**
- Happy path: Message inserted successfully when session exists and is not expired
- Edge case: Message insert fails when session doesn't exist (returns False)
- Edge case: Message insert fails when session is expired (returns False)
- Integration: Concurrent message inserts to same session work correctly

**Verification:**
- No race condition between session check and message insert
- Behavior remains the same (returns False for invalid sessions)
- Foreign key constraint enforces session existence

---

- [ ] **Unit 6: Add README Documentation**

**Goal:** Complete Unit 5 from original plan - add setup and usage documentation.

**Requirements:** R4

**Dependencies:** None

**Files:**
- Create: `backend/README.md`

**Approach:**
- Document environment variables (DATABASE_URL, APP_DATABASE_URL, LLM_PROVIDER, etc.)
- Add setup instructions for database tables and users
- Include SQL script execution steps
- Document session persistence behavior and cleanup
- Add troubleshooting section for common issues
- Note that existing in-memory sessions are lost on upgrade

**Patterns to follow:**
- Standard README structure with sections for setup, configuration, usage
- `backend/.env.example` - Shows all required environment variables

**Test scenarios:**
Test expectation: none -- documentation, no behavioral logic

**Verification:**
- README documents all environment variables
- Setup instructions include SQL script execution
- Upgrade notes mention session loss
- Troubleshooting section covers common issues

## System-Wide Impact

- **API surface parity:** `get_conversation_history()` return format restored to match original contract
- **Test coverage:** Test suite updated to work with database backend, coverage level maintained
- **Resource management:** Connection pools properly cleaned up on shutdown
- **Data integrity:** Race condition eliminated through atomic database operations
- **Documentation:** Setup and configuration fully documented

## Risks & Dependencies

| Risk | Mitigation |
|------|------------|
| Test mocking complexity | Follow existing patterns from test_database.py, keep mocks simple |
| Breaking existing API consumers | Unit 1 restores original contract, no breaking changes |
| Race condition fix changes error handling | Keep same return value (False) for invalid sessions |

## Documentation / Operational Notes

**Testing:**
- Run full test suite after each unit to catch regressions
- Verify connection cleanup with manual server start/stop

**Deployment:**
- No database migrations needed (schema unchanged)
- No API changes (restoring original contract)
- README provides setup instructions for new deployments

## Sources & References

- **Origin:** Code review findings from session persistence implementation
- Related plan: `docs/plans/2026-04-24-001-feat-session-persistence-database-plan.md`
- Test patterns: `backend/tests/test_database.py`, `backend/tests/test_query_service.py`
