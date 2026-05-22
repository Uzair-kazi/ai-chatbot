---
title: Add JWT Authentication and Rate Limiting
type: feat
status: active
date: 2026-04-24
origin: docs/brainstorms/authentication-rate-limiting-requirements.md
---

# Add JWT Authentication and Rate Limiting

## Overview

Add JWT-based authentication and two-tier rate limiting to the AI chat service backend. Reuse existing Croyance JWT tokens (HS256) to verify requests come from authenticated admin users, then enforce service-level (500 req/min) and per-user (50 req/min) rate limits to control costs and prevent abuse.

## Problem Frame

The AI chat service currently has no authentication or rate limiting. Any client can access `/api/chat` and `/api/sessions/*` endpoints, creating security and cost control risks. We need to restrict access to authenticated Croyance admin users only and implement rate limiting to prevent runaway LLM API costs.

## Requirements Trace

- R1. JWT token verification using shared `JWT_SECRET_KEY` from Croyance (HS256 algorithm)
- R2. Role-based authorization - only allow `role === "Admin"` (case-sensitive)
- R3. Protect `/api/chat` and `/api/sessions/*` endpoints, keep `/api/health` and `/` public
- R4. Service-level rate limiting: 500 requests/minute total across all users
- R5. Per-user rate limiting: 50 requests/minute per user (keyed by JWT `id` field)
- R6. HTTP 429 responses with clear error messages when limits exceeded
- R7. Security logging for auth failures and rate limit violations
- R8. Configuration via environment variables with validation on startup

## Scope Boundaries

- No token revocation mechanism (accepted risk for internal admin tool)
- No Redis-backed distributed rate limiting (single-instance deployment)
- No public key infrastructure / asymmetric JWT (reusing Croyance's symmetric HS256 setup)
- No rate limiting for health check endpoint (remains public)

## Context & Research

### Relevant Code and Patterns

- **Middleware pattern**: `backend/app/main.py` uses `app.add_middleware(CORSMiddleware, ...)` - follow this pattern for auth and rate limiting
- **Error handling**: `backend/app/api/routes.py` uses `HTTPException` with `status_code` and `detail` - maintain consistency
- **Configuration**: `backend/app/core/config.py` uses Pydantic `Settings` with validation - add new JWT and rate limit settings here
- **Testing patterns**: `backend/tests/test_config.py` uses `monkeypatch` for environment variables, `backend/tests/test_session_service.py` uses `unittest.mock` for database mocking
- **Logging**: Existing code uses `logging.getLogger(__name__)` with structured messages

### Institutional Learnings

From `docs/solutions/best-practices/session-persistence-postgresql-migration-2026-04-24.md`:
- Use separate connection pools for different concerns (readonly vs app user pattern)
- Background cleanup tasks use `asyncio.create_task()` in startup event
- Configuration validation happens in `Settings.validate_config()` method
- Test with mocked dependencies using `unittest.mock.MagicMock`

### External References

- FastAPI security docs: https://fastapi.tiangolo.com/tutorial/security/
- PyJWT docs: https://pyjwt.readthedocs.io/

## Key Technical Decisions

- **Middleware ordering**: JWT verification runs first, then rate limiting. This ensures we identify the user before checking their rate limit, and fail fast on invalid tokens before consuming rate limit quota.
- **In-memory rate limiting**: Use Python dictionaries with timestamps for single-instance deployment. Thread-safe using `threading.Lock` since FastAPI runs on single thread per worker.
- **Sliding window**: Track request timestamps in 1-minute windows. Reset counters by removing expired entries rather than periodic full resets.
- **Dependency injection**: Use FastAPI's `Depends()` for auth verification in route handlers rather than global middleware, giving fine-grained control over which endpoints require auth.
- **Error response format**: Use FastAPI's `HTTPException` with `detail` field to maintain consistency with existing error handling.

## Open Questions

### Resolved During Planning

- **Q**: Should we use middleware or dependency injection for auth?
  **A**: Use dependency injection (`Depends()`) for auth verification. This gives explicit control over which endpoints require auth and makes testing easier. Rate limiting will use middleware since it applies globally.

- **Q**: How to handle concurrent requests in rate limiting?
  **A**: Use `threading.Lock` to protect rate limit counter updates. FastAPI runs on single thread per worker, so this is sufficient for single-instance deployment.

### Deferred to Implementation

- Exact error message wording for rate limit responses (will refine based on actual user feedback)
- Whether to log full JWT payload or just user_id for security events (will decide based on privacy review during implementation)

## Implementation Units

- [ ] **Unit 1: Add JWT Dependencies and Configuration**

**Goal:** Add PyJWT library and JWT configuration to the application

**Requirements:** R1, R8

**Dependencies:** None

**Files:**
- Modify: `backend/requirements.txt`
- Modify: `backend/app/core/config.py`
- Test: `backend/tests/test_config.py`

**Approach:**
- Add `PyJWT>=2.8.0` and `cryptography>=41.0.0` to requirements.txt
- Add three new fields to `Settings` class: `jwt_secret_key: str`, `rate_limit_service_rpm: int = 500`, `rate_limit_user_rpm: int = 50`
- Add validation in `validate_config()` to ensure `jwt_secret_key` is set and non-empty
- Add validation to ensure rate limit values are positive integers
- Log configuration on startup (mask secret key in logs)

**Patterns to follow:**
- `backend/app/core/config.py` - existing `Settings` class with Pydantic validation

**Test scenarios:**
- Happy path: Config loads successfully with all JWT and rate limit variables set
- Edge case: Config raises ValidationError when `JWT_SECRET_KEY` is missing
- Edge case: Config raises ValidationError when `JWT_SECRET_KEY` is empty string
- Edge case: Config raises ValidationError when rate limit values are negative or zero
- Happy path: Config uses default rate limit values (500, 50) when not specified
- Happy path: Config accepts custom rate limit values from environment

**Verification:**
- `pytest backend/tests/test_config.py` passes
- Application startup logs show JWT configuration (with masked secret)

- [ ] **Unit 2: Create JWT Verification Utility**

**Goal:** Implement JWT token verification and user extraction logic

**Requirements:** R1, R2

**Dependencies:** Unit 1

**Files:**
- Create: `backend/app/core/auth.py`
- Test: `backend/tests/test_auth.py`

**Approach:**
- Create `verify_jwt_token(token: str, secret_key: str) -> dict` function that:
  - Verifies token signature using PyJWT with HS256 algorithm
  - Validates token expiration
  - Returns decoded payload containing `id`, `name`, `email`, `role`
  - Raises `HTTPException(401)` for invalid/expired tokens
- Create `require_admin_role(token_payload: dict) -> dict` function that:
  - Checks `role` field equals "Admin" (case-sensitive)
  - Raises `HTTPException(403)` for non-admin roles
  - Returns payload if valid
- Create `get_current_user` dependency function that combines both checks

**Patterns to follow:**
- `backend/app/api/routes.py` - existing `HTTPException` usage with status codes

**Test scenarios:**
- Happy path: Valid JWT token with Admin role is verified and decoded successfully
- Happy path: Token payload contains expected fields (id, name, email, role)
- Error path: Missing token raises 401 with "Unauthorized" message
- Error path: Invalid token signature raises 401 with "Invalid authentication token" message
- Error path: Expired token raises 401 with "Token has expired" message
- Error path: Valid token with non-Admin role (e.g., "Client") raises 403 with "Forbidden: Admin role required" message
- Edge case: Token with missing `role` field raises 403
- Edge case: Token with `role` = "admin" (lowercase) raises 403 (case-sensitive check)

**Verification:**
- `pytest backend/tests/test_auth.py` passes
- All error scenarios return appropriate HTTP status codes and messages

- [ ] **Unit 3: Create Rate Limiting Service**

**Goal:** Implement in-memory rate limiting with service-level and per-user tracking

**Requirements:** R4, R5, R6

**Dependencies:** Unit 1

**Files:**
- Create: `backend/app/core/rate_limiter.py`
- Test: `backend/tests/test_rate_limiter.py`

**Approach:**
- Create `RateLimiter` class with:
  - `service_limit: int` and `user_limit: int` from config
  - `service_requests: list[float]` - timestamps of recent service-level requests
  - `user_requests: dict[str, list[float]]` - per-user request timestamps
  - `lock: threading.Lock` - thread safety for counter updates
- Implement `check_rate_limit(user_id: str | None) -> tuple[bool, str | None]`:
  - Clean up expired timestamps (older than 60 seconds)
  - Check service-level limit first (fail fast if service overloaded)
  - If user_id provided, check per-user limit
  - Return `(allowed: bool, error_message: str | None)`
- Implement `cleanup_old_entries()` - remove user entries with no recent requests (prevent memory leak)

**Patterns to follow:**
- `backend/app/services/session_service.py` - singleton pattern with `get_rate_limiter()` function

**Test scenarios:**
- Happy path: First request is allowed (under both limits)
- Happy path: 499 requests in one minute are all allowed (under service limit)
- Error path: 501st request in one minute is blocked with service rate limit error
- Happy path: User makes 49 requests in one minute, all allowed (under user limit)
- Error path: User's 51st request in one minute is blocked with user rate limit error
- Edge case: Service limit is checked before user limit (service limit error takes precedence)
- Edge case: Requests older than 60 seconds are not counted toward limits
- Integration: Concurrent requests from multiple threads are handled correctly (thread safety)
- Happy path: `cleanup_old_entries()` removes users with no requests in last 2 minutes
- Edge case: Rate limiter works correctly when user_id is None (service-level only)

**Verification:**
- `pytest backend/tests/test_rate_limiter.py` passes
- Thread safety test with concurrent requests passes
- Memory cleanup test verifies old entries are removed

- [ ] **Unit 4: Add Authentication Dependency to Protected Routes**

**Goal:** Protect `/api/chat` and `/api/sessions/*` endpoints with JWT authentication

**Requirements:** R1, R2, R3

**Dependencies:** Unit 2

**Files:**
- Modify: `backend/app/api/routes.py`
- Test: `backend/tests/test_routes_auth.py`

**Approach:**
- Import `get_current_user` dependency from `backend/app/core/auth.py`
- Add `user: dict = Depends(get_current_user)` parameter to `chat()` and `get_session_history()` functions
- Extract `user_id = user["id"]` for use in logging and rate limiting
- Keep `health_check()` and root endpoint unchanged (public access)
- Update route docstrings to mention authentication requirement

**Patterns to follow:**
- FastAPI dependency injection with `Depends()`
- Existing route handler signatures in `backend/app/api/routes.py`

**Test scenarios:**
- Happy path: Request to `/api/chat` with valid Admin JWT token succeeds
- Happy path: Request to `/api/sessions/{id}` with valid Admin JWT token succeeds
- Error path: Request to `/api/chat` without Authorization header returns 401
- Error path: Request to `/api/chat` with invalid JWT token returns 401
- Error path: Request to `/api/chat` with expired JWT token returns 401
- Error path: Request to `/api/chat` with valid JWT but non-Admin role returns 403
- Happy path: Request to `/api/health` without authentication succeeds (public endpoint)
- Happy path: Request to `/` without authentication succeeds (public endpoint)
- Integration: Authenticated request flows through to existing business logic correctly

**Verification:**
- `pytest backend/tests/test_routes_auth.py` passes
- Protected endpoints reject unauthenticated requests
- Public endpoints remain accessible without authentication

- [ ] **Unit 5: Add Rate Limiting Middleware**

**Goal:** Apply rate limiting to all protected endpoints

**Requirements:** R4, R5, R6, R7

**Dependencies:** Unit 3, Unit 4

**Files:**
- Create: `backend/app/middleware/rate_limit.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_rate_limit_middleware.py`

**Approach:**
- Create `RateLimitMiddleware` class that:
  - Extracts JWT token from Authorization header (if present)
  - Decodes token to get user_id (skip verification since auth dependency handles that)
  - Calls `rate_limiter.check_rate_limit(user_id)`
  - Returns HTTP 429 if limit exceeded with appropriate error message
  - Logs rate limit violations with user_id, endpoint, and timestamp
- Add middleware to `app` in `main.py` after CORS middleware
- Skip rate limiting for `/api/health` and `/` endpoints
- Add security logging for rate limit violations

**Patterns to follow:**
- `backend/app/main.py` - existing `app.add_middleware()` pattern
- Existing logging patterns with structured messages

**Test scenarios:**
- Happy path: Request under rate limits passes through middleware
- Error path: 501st service-level request in one minute returns 429 with "Service rate limit exceeded (500 req/min). Try again in X seconds."
- Error path: User's 51st request in one minute returns 429 with "User rate limit exceeded (50 req/min). Try again in X seconds."
- Happy path: Rate limit middleware skips `/api/health` endpoint
- Happy path: Rate limit middleware skips `/` root endpoint
- Integration: Rate limit violations are logged with user_id, endpoint, and timestamp
- Edge case: Requests without JWT token are rate-limited at service level only (no user_id)
- Integration: Rate limit middleware runs after auth middleware (user is already verified)

**Verification:**
- `pytest backend/tests/test_rate_limit_middleware.py` passes
- Rate limits are enforced correctly for both service and user levels
- Public endpoints bypass rate limiting
- Security logs contain rate limit violation events

- [ ] **Unit 6: Add Security Logging**

**Goal:** Log authentication failures, authorization failures, and rate limit violations

**Requirements:** R7

**Dependencies:** Unit 2, Unit 5

**Files:**
- Modify: `backend/app/core/auth.py`
- Modify: `backend/app/middleware/rate_limit.py`
- Test: `backend/tests/test_security_logging.py`

**Approach:**
- Add logging to `verify_jwt_token()` for authentication failures:
  - Log invalid token signatures with "Authentication failed: invalid token"
  - Log expired tokens with "Authentication failed: token expired"
  - Include timestamp and endpoint (if available)
- Add logging to `require_admin_role()` for authorization failures:
  - Log non-admin access attempts with "Authorization failed: non-admin role"
  - Include user_id, role, and endpoint
- Rate limit logging already added in Unit 5
- Use `logger.warning()` for security events (not errors, since they're expected)

**Patterns to follow:**
- Existing logging in `backend/app/api/routes.py` with structured messages
- `logger = logging.getLogger(__name__)` pattern

**Test scenarios:**
- Integration: Invalid JWT token triggers authentication failure log entry
- Integration: Expired JWT token triggers authentication failure log entry
- Integration: Non-admin role triggers authorization failure log entry with user_id and role
- Integration: Service rate limit violation triggers log entry with endpoint
- Integration: User rate limit violation triggers log entry with user_id and endpoint
- Happy path: Successful authentication does not generate security log entries (avoid log spam)

**Verification:**
- `pytest backend/tests/test_security_logging.py` passes
- Security events are logged with appropriate detail
- Log messages are structured and parseable

- [ ] **Unit 7: Update Environment Configuration and Documentation**

**Goal:** Document new environment variables and update .env.example

**Requirements:** R8

**Dependencies:** Unit 1

**Files:**
- Modify: `backend/.env.example`
- Modify: `backend/README.md`

**Approach:**
- Add JWT and rate limiting configuration to `.env.example`:
  ```bash
  # JWT Authentication (shared with Croyance)
  JWT_SECRET_KEY=your_shared_secret_key_here
  
  # Rate Limiting
  RATE_LIMIT_SERVICE_RPM=500
  RATE_LIMIT_USER_RPM=50
  ```
- Update README.md "Setup Instructions" section:
  - Add step for configuring JWT_SECRET_KEY (must match Croyance)
  - Document rate limiting configuration
  - Add "Authentication" section explaining JWT token requirements
  - Update API usage examples to include Authorization header
- Update README.md "Security" section:
  - Document JWT authentication requirement
  - Document rate limiting behavior
  - Note that health check endpoint remains public

**Patterns to follow:**
- Existing `.env.example` format and comments
- Existing README.md structure and tone

**Test scenarios:**
- Test expectation: none -- documentation update only

**Verification:**
- `.env.example` contains all new configuration variables with clear comments
- README.md accurately describes authentication and rate limiting setup
- API usage examples show correct Authorization header format

## System-Wide Impact

- **Interaction graph**: Rate limiting middleware runs before route handlers. Auth dependency runs within route handlers. Order: Request → CORS → Rate Limit Middleware → Route Handler → Auth Dependency → Business Logic
- **Error propagation**: Auth failures (401, 403) and rate limit failures (429) short-circuit request processing and return immediately. Existing error handling for business logic remains unchanged.
- **State lifecycle risks**: Rate limiter maintains in-memory state that resets on server restart. This is acceptable for single-instance deployment but would need Redis for multi-instance scaling.
- **API surface parity**: All protected endpoints (`/api/chat`, `/api/sessions/*`) require authentication. Public endpoints (`/api/health`, `/`) remain unchanged.
- **Integration coverage**: Test that authenticated requests flow through auth → rate limiting → business logic correctly. Test that rate limit state persists across multiple requests in the same test.
- **Unchanged invariants**: Existing API request/response schemas remain unchanged. Session management, LLM service, and query service are unaffected by auth changes. Only route handlers gain auth dependency.

## Risks & Dependencies

| Risk | Mitigation |
|------|------------|
| Shared secret key compromise | Document key rotation procedure. Use environment variables, never commit to git. Consider moving to asymmetric JWT in future if needed. |
| Rate limit state lost on restart | Acceptable for single-instance deployment. Document that rate limits reset on restart. Add Redis backing if multi-instance scaling needed. |
| Clock skew between Croyance and backend | JWT expiration uses standard Unix timestamps. Ensure NTP is configured on both servers. |
| Memory leak from unbounded user_id tracking | Implement periodic cleanup in rate limiter to remove inactive users (older than 2 minutes). |
| Thread safety in rate limiter | Use `threading.Lock` for all counter updates. Test with concurrent requests. |

## Documentation / Operational Notes

- **Deployment**: Ensure `JWT_SECRET_KEY` environment variable is set and matches Croyance's secret before deploying
- **Monitoring**: Watch for rate limit violations in logs - may indicate abuse or need to adjust limits
- **Rollout**: Can deploy without downtime - existing unauthenticated requests will start failing with 401, which is expected behavior
- **Testing**: Use Croyance's JWT token generation logic to create test tokens for integration testing

## Sources & References

- **Origin document:** [docs/brainstorms/authentication-rate-limiting-requirements.md](docs/brainstorms/authentication-rate-limiting-requirements.md)
- Related code: `backend/app/main.py`, `backend/app/api/routes.py`, `backend/app/core/config.py`
- External docs: https://fastapi.tiangolo.com/tutorial/security/, https://pyjwt.readthedocs.io/
