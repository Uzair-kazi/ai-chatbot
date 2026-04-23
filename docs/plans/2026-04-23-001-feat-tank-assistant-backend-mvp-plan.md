---
title: Tank Management Assistant Backend MVP
type: feat
status: active
date: 2026-04-23
origin: docs/brainstorms/tank-management-assistant-requirements.md
---

# Tank Management Assistant Backend MVP

## Overview

Build a working backend API that accepts natural language questions about the tank management system, uses Claude to generate SQL queries, validates and executes them against PostgreSQL, and returns formatted responses. This MVP includes session-based conversation history but excludes the web UI (testing via API clients like Postman/curl).

---

## Problem Frame

Non-technical warehouse and administrative staff need to query the tank management database using natural language instead of writing SQL or navigating complex dashboards. The MVP proves the core technical approach (LLM-based query generation with tool calling) works reliably before investing in UI development.

---

## Requirements Trace

- R1. Accept natural language questions via REST API endpoint
- R2. Generate valid SQL SELECT queries using Claude API with tool calling
- R3. Validate queries are SELECT-only and reference valid tables
- R4. Execute queries against PostgreSQL using read-only connection
- R5. Format results into conversational responses
- R6. Maintain conversation history within sessions for follow-up questions
- R7. Provide clear error messages when queries fail validation or execution
- R8. Include setup documentation for database configuration and local development

**Origin actors:** A1 (Warehouse Operator), A2 (Administrative Staff)

---

## Scope Boundaries

### In Scope (MVP)
- FastAPI backend with REST endpoints
- Claude API integration with tool calling
- `query_database` tool implementation
- SQL validation layer (SELECT-only, table existence checks)
- PostgreSQL connection with read-only user
- Session management (in-memory for MVP)
- Conversation history tracking
- Basic error handling and logging
- Environment-based configuration
- Setup documentation (database user creation, environment config, local development)
- API testing via Postman/curl

### Deferred to Follow-Up Work
- Web-based chat UI — separate frontend PR after backend is proven
- Authentication/authorization — will integrate with existing system later
- Persistent session storage (Redis/database) — MVP uses in-memory sessions
- Rate limiting — add when moving to production
- Query result caching — optimization for later
- Advanced result formatting (tables, charts) — MVP returns simple text/JSON
- Audit logging to database — MVP logs to stdout only
- SSL/TLS database connections — local development uses unencrypted connections
- Production deployment configuration — focus on local development first
- Health check endpoints — add when deploying to production
- Metrics and monitoring — add with production deployment

---

## Context & Research

### Relevant Code and Patterns

No existing codebase — greenfield project.

### Institutional Learnings

None applicable — new project.

### External References

- Anthropic Claude API documentation: https://docs.anthropic.com/claude/docs/tool-use
- FastAPI documentation: https://fastapi.tiangolo.com/
- psycopg2 (PostgreSQL adapter): https://www.psycopg.org/docs/

---

## Key Technical Decisions

- **FastAPI over Flask**: FastAPI provides automatic API documentation (OpenAPI), better async support, and built-in request validation
- **Configurable LLM provider**: Support multiple providers (Claude, OpenAI, etc.) via environment configuration; not locked to a single vendor
- **In-memory sessions for MVP**: Simplifies initial development; sessions expire on server restart but sufficient for testing and validation
- **psycopg2 over asyncpg**: Simpler connection management for MVP; can migrate to async later if needed
- **Environment variables for config**: Standard approach, works with Docker, keeps secrets out of code
- **Hardcoded schema in system prompt**: Avoids dynamic schema introspection complexity; schema is stable enough for MVP

---

## Open Questions

### Resolved During Planning

- **Q: Should we support conversation history?**  
  A: Yes — session-based history is core to the user experience and not significantly more complex than stateless

- **Q: How to test without UI?**  
  A: API clients (Postman/curl) are sufficient for MVP validation

- **Q: Where to store sessions?**  
  A: In-memory dictionary for MVP; migrate to Redis/database when scaling

- **Q: Which LLM provider?**  
  A: Configurable via environment variable; support Claude (Anthropic) and OpenAI initially, extensible to others

### Deferred to Implementation

- Exact session timeout duration — start with 1 hour, adjust based on testing
- Maximum conversation history length — start with last 10 messages, tune if needed
- Query result size limits — implement basic limit (100 rows), refine based on usage
- Specific error message wording — iterate during testing

---

## Output Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI app initialization
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py           # API endpoints
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py           # Environment configuration
│   │   └── database.py         # PostgreSQL connection management
│   ├── services/
│   │   ├── __init__.py
│   │   ├── claude_service.py   # Claude API integration
│   │   ├── query_service.py    # Query validation and execution
│   │   └── session_service.py  # Session management
│   └── models/
│       ├── __init__.py
│       └── schemas.py          # Pydantic models for API requests/responses
├── tests/
│   ├── __init__.py
│   ├── test_query_service.py
│   ├── test_claude_service.py
│   └── test_api.py
├── scripts/
│   └── setup_db_user.sql       # SQL script to create read-only user
├── .env.example                # Environment variable template
├── requirements.txt            # Python dependencies
├── README.md                   # Setup and usage instructions
└── docker-compose.yml          # Local PostgreSQL for development (optional)
```

---

## Implementation Units

- [ ] U1. **Project Structure and Configuration**

**Goal:** Set up the basic project structure, dependency management, and environment configuration.

**Requirements:** R8

**Dependencies:** None

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/.env.example`
- Create: `backend/app/__init__.py`
- Create: `backend/app/core/__init__.py`
- Create: `backend/app/core/config.py`
- Create: `README.md`

**Approach:**
- Use Pydantic Settings for environment variable management
- Include all required dependencies: fastapi, uvicorn, anthropic, openai, psycopg2-binary, pydantic, python-dotenv
- Document required environment variables: DATABASE_URL, LLM_PROVIDER (claude/openai), LLM_API_KEY, SESSION_TIMEOUT_MINUTES
- Support both Claude (Anthropic) and OpenAI as LLM providers

**Patterns to follow:**
- Standard FastAPI project structure
- Twelve-factor app configuration principles

**Test scenarios:**
- Happy path: Config loads successfully from .env file with all required variables
- Happy path: Config supports both Claude and OpenAI as LLM providers
- Edge case: Config raises clear error when required environment variable is missing
- Edge case: Config raises clear error when LLM_PROVIDER is set to unsupported value
- Edge case: Config uses sensible defaults for optional variables (e.g., SESSION_TIMEOUT_MINUTES defaults to 60)

**Verification:**
- `backend/requirements.txt` lists all dependencies with version constraints
- `.env.example` documents all required and optional environment variables
- `config.py` loads and validates configuration from environment
- README.md includes setup instructions

---

- [ ] U2. **Database Connection Layer**

**Goal:** Implement PostgreSQL connection management with read-only user support.

**Requirements:** R4, R8

**Dependencies:** U1

**Files:**
- Create: `backend/app/core/database.py`
- Create: `backend/scripts/setup_db_user.sql`
- Create: `backend/tests/test_database.py`

**Approach:**
- Use psycopg2 connection pooling for efficient connection reuse
- Implement connection context manager for safe resource cleanup
- Create SQL script that generates read-only PostgreSQL user with SELECT-only grants on all tables
- Include connection validation on startup

**Patterns to follow:**
- Context manager pattern for database connections
- Connection pooling best practices

**Test scenarios:**
- Happy path: Connection establishes successfully with valid credentials
- Happy path: Connection pool reuses connections efficiently
- Error path: Connection fails gracefully with invalid credentials, returns clear error message
- Error path: Connection timeout is handled and logged
- Integration: Read-only user can SELECT from tables but cannot INSERT/UPDATE/DELETE

**Verification:**
- `setup_db_user.sql` creates read-only user with correct permissions
- Database connection can be established and queries executed
- Connection pool manages resources correctly (no connection leaks)
- Tests verify read-only enforcement

---

- [ ] U3. **SQL Query Validation Service**

**Goal:** Implement query validation layer that ensures only safe SELECT queries are executed.

**Requirements:** R3, R7

**Dependencies:** U1

**Files:**
- Create: `backend/app/services/__init__.py`
- Create: `backend/app/services/query_service.py`
- Create: `backend/tests/test_query_service.py`

**Approach:**
- Use sqlparse library to parse SQL queries
- Validate query is SELECT-only (reject INSERT, UPDATE, DELETE, DROP, ALTER, etc.)
- Verify referenced tables exist in the known schema (hardcoded list for MVP)
- Check for dangerous patterns (system tables, information_schema access)
- Return validation result with specific error messages

**Patterns to follow:**
- Whitelist approach (only allow SELECT) rather than blacklist
- Fail-safe defaults (reject if uncertain)

**Test scenarios:**
- Happy path: Valid SELECT query on known table passes validation
- Happy path: SELECT with JOIN, WHERE, ORDER BY passes validation
- Edge case: SELECT on non-existent table fails with clear error message
- Error path: INSERT query is rejected with "only SELECT queries allowed" message
- Error path: UPDATE query is rejected
- Error path: DELETE query is rejected
- Error path: DROP TABLE query is rejected
- Error path: Query accessing information_schema is rejected
- Error path: Query with SQL injection patterns is rejected
- Edge case: Empty query string returns validation error
- Edge case: Malformed SQL returns parse error with helpful message

**Verification:**
- All SELECT queries on valid tables pass validation
- All non-SELECT queries are rejected
- Queries on non-existent tables are rejected
- Error messages are specific and actionable

---

- [ ] U4. **Query Execution Service**

**Goal:** Execute validated SQL queries against PostgreSQL and return results.

**Requirements:** R4, R7

**Dependencies:** U2, U3

**Files:**
- Modify: `backend/app/services/query_service.py`
- Modify: `backend/tests/test_query_service.py`

**Approach:**
- Accept validated SQL query and execute via database connection
- Handle query execution errors (syntax errors, runtime errors, timeouts)
- Format results as list of dictionaries (column name → value)
- Implement query timeout (30 seconds for MVP)
- Log all executed queries with timestamp

**Patterns to follow:**
- Defensive error handling with specific exception types
- Structured logging for debugging

**Test scenarios:**
- Happy path: Query returns results as list of dictionaries with correct column names
- Happy path: Query with no results returns empty list
- Edge case: Query returning large result set (100+ rows) is truncated with warning
- Error path: Query with syntax error returns clear error message
- Error path: Query timeout is enforced and returns timeout error
- Error path: Database connection failure during query execution is handled gracefully
- Integration: Query execution respects read-only permissions (attempts to modify data fail at database level)

**Verification:**
- Queries execute successfully and return structured results
- Query timeouts are enforced
- Errors are caught and returned with helpful messages
- All queries are logged

---

- [ ] U5. **LLM Integration with Tool Calling (Multi-Provider)**

**Goal:** Integrate LLM providers (Claude and OpenAI) to generate SQL queries from natural language using tool calling.

**Requirements:** R2, R5

**Dependencies:** U1

**Files:**
- Create: `backend/app/services/llm_service.py`
- Create: `backend/app/services/providers/__init__.py`
- Create: `backend/app/services/providers/claude_provider.py`
- Create: `backend/app/services/providers/openai_provider.py`
- Create: `backend/tests/test_llm_service.py`

**Approach:**
- Create abstract LLM provider interface
- Implement Claude provider using Anthropic API with tool calling
- Implement OpenAI provider using OpenAI API with function calling
- Load provider based on LLM_PROVIDER environment variable
- Define `query_database` tool schema (compatible with both providers)
- Include full tank management schema in system prompt
- Send user question + conversation history to LLM
- Parse tool call response to extract generated SQL
- Format query results back into conversational response via second LLM call
- Handle API errors (rate limits, invalid API key, network failures)

**Patterns to follow:**
- Strategy pattern for provider selection
- Anthropic's tool calling best practices
- OpenAI's function calling best practices
- Retry logic with exponential backoff for transient failures

**Test scenarios:**
- Happy path: User question generates valid SQL query via tool call (Claude provider)
- Happy path: User question generates valid SQL query via function call (OpenAI provider)
- Happy path: Query results are formatted into natural language response
- Happy path: Conversation history is included in context for follow-up questions
- Happy path: Provider switches correctly based on LLM_PROVIDER environment variable
- Edge case: User asks ambiguous question, LLM requests clarification
- Edge case: Unsupported LLM_PROVIDER value raises clear error
- Error path: Invalid API key returns clear authentication error
- Error path: Rate limit error is caught and returned with retry suggestion
- Error path: Network timeout is handled gracefully
- Error path: LLM generates invalid SQL (caught by validation layer in U3)
- Integration: Tool calling flow works end-to-end (question → SQL → results → formatted response)

**Verification:**
- LLM successfully generates SQL from natural language questions
- Both Claude and OpenAI providers work correctly
- Tool calling mechanism works correctly for both providers
- Results are formatted conversationally
- API errors are handled gracefully
- Provider selection works via environment configuration

---

- [ ] U6. **Session Management Service**

**Goal:** Implement in-memory session storage to track conversation history.

**Requirements:** R6

**Dependencies:** U1

**Files:**
- Create: `backend/app/services/session_service.py`
- Create: `backend/tests/test_session_service.py`

**Approach:**
- Use Python dictionary to store sessions (session_id → conversation history)
- Generate unique session IDs (UUID4)
- Store last N messages per session (start with 10)
- Implement session timeout (configurable, default 1 hour)
- Clean up expired sessions periodically

**Patterns to follow:**
- Simple in-memory cache pattern
- Session ID generation best practices

**Test scenarios:**
- Happy path: New session is created with unique ID
- Happy path: Messages are added to session history
- Happy path: Session history is retrieved correctly
- Edge case: Session history is limited to last 10 messages (older messages are dropped)
- Edge case: Expired sessions are cleaned up and return "session not found" error
- Edge case: Invalid session ID returns clear error message
- Edge case: Concurrent access to same session is handled safely

**Verification:**
- Sessions are created and tracked correctly
- Conversation history persists within session
- Expired sessions are cleaned up
- Session limits are enforced

---

- [ ] U7. **REST API Endpoints**

**Goal:** Implement FastAPI endpoints for chat interaction.

**Requirements:** R1, R5, R6, R7

**Dependencies:** U3, U4, U5, U6

**Files:**
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/routes.py`
- Create: `backend/app/models/__init__.py`
- Create: `backend/app/models/schemas.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/test_api.py`

**Approach:**
- POST `/api/chat` - Accept question, optional session_id; return response + session_id
- GET `/api/sessions/{session_id}` - Retrieve conversation history for debugging
- Use Pydantic models for request/response validation
- Include automatic OpenAPI documentation
- Return structured error responses with appropriate HTTP status codes

**Patterns to follow:**
- RESTful API design principles
- FastAPI best practices for request validation and error handling

**Test scenarios:**
- Happy path: POST /api/chat with new question creates session and returns response
- Happy path: POST /api/chat with existing session_id continues conversation
- Happy path: Follow-up question uses conversation context correctly
- Happy path: GET /api/sessions/{session_id} returns conversation history
- Edge case: POST /api/chat with missing required field returns 422 validation error
- Edge case: POST /api/chat with invalid session_id returns 404 error
- Error path: Database connection failure returns 503 error with clear message
- Error path: LLM API failure returns 502 error with clear message
- Error path: Query validation failure returns 400 error with validation details
- Integration: Full flow works end-to-end (question → SQL generation → execution → formatted response)

**Verification:**
- API endpoints respond correctly to valid requests
- Error responses include helpful messages and correct status codes
- OpenAPI documentation is generated automatically
- Integration tests verify end-to-end flow

---

- [ ] U8. **Setup Documentation**

**Goal:** Create comprehensive setup and usage documentation.

**Requirements:** R8

**Dependencies:** U1, U2

**Files:**
- Modify: `README.md`
- Create: `docs/setup.md`
- Create: `docs/api-usage.md`

**Approach:**
- Document prerequisites (Python 3.11+, PostgreSQL 14+, LLM API key from Claude or OpenAI)
- Step-by-step database user creation using `setup_db_user.sql`
- Environment variable configuration instructions (including LLM provider selection)
- Local development setup (virtual environment, dependencies, running the server)
- API endpoint documentation with example curl/Postman requests
- Troubleshooting common issues

**Patterns to follow:**
- Clear, step-by-step instructions
- Include example commands that can be copy-pasted

**Test scenarios:**
Test expectation: none -- documentation unit, no behavioral logic to test

**Verification:**
- Documentation covers all setup steps
- Example commands are correct and runnable
- Troubleshooting section addresses common issues
- API usage examples are clear and complete

---

## System-Wide Impact

- **Interaction graph:** API endpoints → Claude service → Query service → Database connection. Session service is accessed by API layer for conversation tracking.
- **Error propagation:** Errors bubble up from database/Claude layers to API layer, where they are caught and converted to appropriate HTTP responses with clear messages.
- **State lifecycle risks:** In-memory sessions are lost on server restart; document this limitation clearly. Session cleanup must run periodically to prevent memory leaks.
- **API surface parity:** N/A for MVP — single API endpoint for chat interaction.
- **Integration coverage:** End-to-end test must verify: user question → Claude generates SQL → validation passes → query executes → results formatted → response returned. Test with both new session and existing session (follow-up question).

---

## Risks & Dependencies

| Risk | Mitigation |
|------|------------|
| LLM generates invalid SQL | Validation layer (U3) catches and rejects invalid queries before execution |
| Read-only database user misconfigured | Provide tested SQL script; include verification step in setup docs |
| In-memory sessions lost on restart | Document limitation clearly; acceptable for MVP testing |
| Query results too large for response | Implement row limit (100 rows) with truncation warning |
| LLM API costs higher than expected | Log all API calls; monitor token usage; optimize system prompt length; support multiple providers for cost flexibility |
| Database connection pool exhaustion | Use connection pooling with reasonable limits; log connection metrics |
| LLM provider API changes | Abstract provider interface allows swapping implementations without changing core logic |

---

## Documentation / Operational Notes

- **Setup time:** Approximately 30 minutes for first-time setup (database user creation, environment config, dependency installation)
- **Testing approach:** Use Postman or curl to send requests to `/api/chat` endpoint
- **Monitoring:** MVP logs to stdout; review logs for errors and API usage patterns
- **Known limitations:** Sessions are in-memory (lost on restart), no authentication, no rate limiting, no persistent audit logs

---

## Sources & References

- **Origin document:** [docs/brainstorms/tank-management-assistant-requirements.md](docs/brainstorms/tank-management-assistant-requirements.md)
- **Database schema:** [backend/schema/database_schema.sql](backend/schema/database_schema.sql)
- Anthropic Claude API: https://docs.anthropic.com/claude/docs/tool-use
- OpenAI API: https://platform.openai.com/docs/guides/function-calling
- FastAPI documentation: https://fastapi.tiangolo.com/
- psycopg2 documentation: https://www.psycopg.org/docs/
