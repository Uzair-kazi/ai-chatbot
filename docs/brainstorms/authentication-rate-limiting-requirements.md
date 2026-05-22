# Authentication and Rate Limiting Requirements

**Date:** 2026-04-24  
**Status:** Ready for Planning  
**Scope:** Standard

## Problem Statement

The AI chat service backend currently has no authentication or rate limiting. Any client can access the API endpoints, leading to security and cost control concerns. We need to restrict access to authenticated Croyance admin users only and implement rate limiting to prevent abuse and control LLM API costs.

## Goals

1. **Service-to-Service Authentication**: Verify that requests originate from the trusted Croyance application
2. **Role-Based Authorization**: Restrict access to Croyance admin users only
3. **Cost Control**: Prevent runaway LLM API costs through service-level rate limiting
4. **Fair Usage**: Ensure no single user monopolizes the service through per-user rate limiting

## Non-Goals

- Token revocation mechanism (accepted risk for internal admin tool)
- Redis-backed distributed rate limiting (single-instance deployment)
- Public key infrastructure / asymmetric JWT (reusing existing Croyance symmetric key setup)
- Rate limiting for health check endpoint (remains public)

## User Flow

### Current State (No Auth)
1. Any client sends request to `/api/chat`
2. Backend processes request immediately
3. No user identification or rate limiting

### Desired State (With Auth & Rate Limiting)
1. Admin logs into Croyance portal → receives JWT token
2. Croyance frontend makes request to AI chat backend with `Authorization: Bearer <token>` header
3. Backend verifies JWT signature using shared secret key
4. Backend checks token expiration and user role
5. Backend enforces rate limits (service-wide and per-user)
6. If all checks pass, process the chat request
7. If any check fails, return appropriate error response

## Technical Context

### Existing Croyance JWT Implementation

**Token Generation (Croyance):**
```javascript
const tokenPayload = {
  id: user.id,
  name: user.name,
  email: user.email,
  role: user.role.role_name,
};

const token = jwt.sign(tokenPayload, process.env.JWT_SECRET_KEY, {
  expiresIn: "1d",
});
```

**Token Verification (Croyance):**
```javascript
const decoded = jwt.verify(token, process.env.JWT_SECRET_KEY);
// decoded contains: { id, name, email, role, exp, iat }
```

**Algorithm:** HS256 (symmetric key)  
**Token Lifetime:** 24 hours  
**Delivery:** `Authorization: Bearer <token>` header or cookie

### Current Backend Architecture

- **Framework:** FastAPI (Python)
- **Deployment:** Single instance
- **Endpoints:**
  - `POST /api/chat` - Main chat endpoint (needs auth)
  - `GET /api/sessions/{session_id}` - Session history (needs auth)
  - `GET /api/health` - Health check (public, no auth)
- **Dependencies:** `backend/requirements.txt` (will need PyJWT library)

## Requirements

### Authentication & Authorization

**REQ-1: JWT Token Verification**
- Accept JWT tokens in `Authorization: Bearer <token>` header
- Verify token signature using shared `JWT_SECRET_KEY` from environment
- Validate token expiration (`exp` claim)
- Extract user payload: `id`, `name`, `email`, `role`
- Return HTTP 401 "Unauthorized" if token is missing, invalid, or expired

**REQ-2: Role-Based Authorization**
- After successful JWT verification, check `role` field
- Only allow requests where `role === "Admin"` (case-sensitive)
- Return HTTP 403 "Forbidden: Admin role required" for non-admin users
- Log authorization failures for security monitoring

**REQ-3: Endpoint Protection**
- Apply authentication to:
  - `POST /api/chat`
  - `GET /api/sessions/{session_id}`
- Keep `/api/health` public (no authentication required)
- Keep root `/` endpoint public

### Rate Limiting

**REQ-4: Service-Level Rate Limiting**
- Limit: 500 requests per minute (total across all users)
- Tracking: In-memory counter with 1-minute sliding window
- Response: HTTP 429 "Service rate limit exceeded (500 req/min). Try again in X seconds."
- Reset: Counter resets every minute

**REQ-5: Per-User Rate Limiting**
- Limit: 50 requests per minute per user
- User Identification: Use `id` field from JWT payload
- Tracking: In-memory dictionary mapping user_id → request count
- Response: HTTP 429 "User rate limit exceeded (50 req/min). Try again in X seconds."
- Reset: Per-user counters reset every minute

**REQ-6: Rate Limit Precedence**
- Check service-level limit first (fail fast if service is overloaded)
- Then check per-user limit
- Return appropriate 429 response for whichever limit is exceeded

**REQ-7: Rate Limit Cleanup**
- Periodically clean up expired per-user rate limit entries (prevent memory leak)
- Run cleanup every 5 minutes, remove entries older than 2 minutes

### Configuration

**REQ-8: Environment Variables**
Add to `backend/.env`:
```bash
# JWT Authentication (shared with Croyance)
JWT_SECRET_KEY=<same_secret_as_croyance>

# Rate Limiting
RATE_LIMIT_SERVICE_RPM=500
RATE_LIMIT_USER_RPM=50
```

**REQ-9: Configuration Validation**
- Validate `JWT_SECRET_KEY` is set and non-empty on startup
- Validate rate limit values are positive integers
- Log configuration on startup (mask secret key)

### Error Responses

**REQ-10: Standardized Error Format**
All authentication and rate limiting errors should return consistent JSON:
```json
{
  "detail": "Error message here"
}
```

**Error Scenarios:**
- Missing token: 401 "Unauthorized"
- Invalid token signature: 401 "Invalid authentication token"
- Expired token: 401 "Token has expired"
- Non-admin role: 403 "Forbidden: Admin role required"
- Service rate limit: 429 "Service rate limit exceeded (500 req/min). Try again in X seconds."
- User rate limit: 429 "User rate limit exceeded (50 req/min). Try again in X seconds."

### Logging & Monitoring

**REQ-11: Security Logging**
Log the following events:
- Authentication failures (invalid/expired tokens)
- Authorization failures (non-admin access attempts)
- Rate limit violations (service-level and per-user)
- Include: timestamp, user_id (if available), endpoint, reason

**REQ-12: Metrics Tracking**
Track for monitoring:
- Total authenticated requests
- Authentication failures by reason
- Rate limit hits (service and per-user)
- Active users in current minute

## Success Criteria

1. **Security**: Only authenticated Croyance admin users can access chat endpoints
2. **Rate Limiting Works**: Service-level and per-user limits are enforced correctly
3. **Error Handling**: Clear, actionable error messages for all failure scenarios
4. **Performance**: Authentication and rate limiting add <10ms latency per request
5. **Monitoring**: Security events are logged for audit trail
6. **Backward Compatibility**: Health check endpoint remains public and functional

## Implementation Notes

### Dependencies to Add
- `PyJWT>=2.8.0` - JWT token verification
- `cryptography>=41.0.0` - Required by PyJWT for certain algorithms

### Middleware Architecture
```
Request → JWT Verification Middleware → Rate Limiting Middleware → Route Handler
```

### In-Memory Rate Limiting Design
- Use Python `collections.defaultdict` with timestamps
- Service-level: Single counter with minute-based reset
- Per-user: Dictionary of `{user_id: (count, window_start)}`
- Thread-safe using `threading.Lock` (FastAPI runs on single thread per worker)

### Testing Considerations
- Mock JWT tokens in tests (use test secret key)
- Test expired tokens (manipulate `exp` claim)
- Test rate limit boundaries (49, 50, 51 requests)
- Test concurrent requests (verify thread safety)
- Test role enforcement (Admin vs Client vs other roles)

## Open Questions

None - all decisions made during brainstorming.

## References

- Current backend: `backend/app/`
- Croyance auth code: Provided during brainstorming
- FastAPI security docs: https://fastapi.tiangolo.com/tutorial/security/
- PyJWT docs: https://pyjwt.readthedocs.io/
