# Tank Management Assistant Backend

AI-powered conversational interface for tank management database queries using FastAPI, PostgreSQL, and multiple LLM providers.

## Features

- **Natural Language Queries**: Ask questions about tanks in plain English
- **Multiple LLM Providers**: Support for Claude, OpenAI, DeepSeek, Groq, and Gemini
- **Session Persistence**: Conversation history stored in PostgreSQL, survives server restarts
- **Read-Only Database Access**: Separate users for tank data (readonly) and session management (app)
- **Automatic Session Cleanup**: Background task removes expired sessions every 5 minutes
- **Comprehensive Testing**: 72+ tests covering all services and providers

## Architecture

```
┌─────────────┐
│   FastAPI   │  HTTP API
└──────┬──────┘
       │
       ├─────────────────────────────────────┐
       │                                     │
┌──────▼──────┐                    ┌────────▼────────┐
│ LLM Service │                    │ Session Service │
│  (OpenAI,   │                    │  (PostgreSQL)   │
│   Claude,   │                    └────────┬────────┘
│  DeepSeek,  │                             │
│   Groq,     │                    ┌────────▼────────┐
│   Gemini)   │                    │  APP_DATABASE   │
└──────┬──────┘                    │  (chatbot_app)  │
       │                           └─────────────────┘
┌──────▼──────┐
│Query Service│
│ (PostgreSQL)│
└──────┬──────┘
       │
┌──────▼──────┐
│  DATABASE   │
│(chatbot_ro) │
└─────────────┘
```

## Prerequisites

- Python 3.11+
- PostgreSQL 14+
- API key for at least one LLM provider (OpenAI, Anthropic, DeepSeek, Groq, or Google)

## Setup

### 1. Install Dependencies

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Database Setup

#### Create Database Users

The application uses two separate PostgreSQL users:

1. **chatbot_readonly**: Read-only access to tank data
2. **chatbot_app**: Read/write access to session tables

```bash
# Connect to PostgreSQL as superuser
psql -U postgres -d croyance

# Create readonly user for tank data queries
\i scripts/setup_db_user.sql

# Create app user for session management
\i scripts/setup_app_user.sql
```

#### Create Session Tables

```bash
# Still connected to PostgreSQL
\i scripts/create_session_tables.sql
```

This creates:
- `chat_sessions`: Session metadata (id, timestamps, expiration)
- `chat_messages`: Conversation history (role, content, SQL queries for audit)

### 3. Environment Configuration

Copy the example environment file and configure:

```bash
cp .env.example .env
```

Edit `.env` with your settings:

```bash
# Tank Database (readonly user)
DATABASE_URL=postgresql://chatbot_readonly:your_password@localhost:5432/croyance

# Session Database (app user - same database, different permissions)
APP_DATABASE_URL=postgresql://chatbot_app:your_password@localhost:5432/croyance

# LLM Provider Configuration
LLM_PROVIDER=openai  # Options: openai, claude, deepseek, groq, gemini
LLM_API_KEY=your_api_key_here
LLM_MODEL=gpt-4  # Provider-specific model name

# Session Configuration
SESSION_TIMEOUT_MINUTES=60  # Sessions expire after 60 minutes of inactivity
MAX_RESULT_ROWS=100  # Maximum rows returned from database queries
```

### 4. Verify Setup

Test database connections:

```bash
python test_connections.py
```

Expected output:
```
Testing readonly database connection...
✓ Readonly connection successful
✓ Can query tank data

Testing app database connection...
✓ App connection successful
✓ Can manage sessions
```

## Running the Application

### Development Server

```bash
source venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:
- API: http://localhost:8000
- Interactive docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Production Server

```bash
source venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## API Endpoints

### Health Check
```bash
GET /api/health
```

### Create Session
```bash
POST /api/sessions
Response: {"session_id": "uuid"}
```

### Send Message
```bash
POST /api/chat
Body: {
  "session_id": "uuid",
  "message": "What tanks do we have?"
}
Response: {
  "response": "We have 5 tanks...",
  "sql_query": "SELECT ...",  # Optional, if query was executed
  "row_count": 5  # Optional, number of rows returned
}
```

### Get Conversation History
```bash
GET /api/sessions/{session_id}/history
Response: {
  "history": [
    {"role": "user", "content": "What tanks do we have?"},
    {"role": "assistant", "content": "We have 5 tanks..."}
  ]
}
```

## Testing

Run the full test suite:

```bash
source venv/bin/activate
pytest
```

Run specific test files:

```bash
pytest tests/test_session_service.py -v
pytest tests/test_llm_providers.py -v
pytest tests/test_query_service.py -v
```

Run with coverage:

```bash
pytest --cov=app --cov-report=html
```

## Session Persistence

### How It Works

- Sessions are stored in PostgreSQL with automatic expiration
- Each message is saved with role (user/assistant), content, and optional SQL query
- Sessions extend their expiration on each activity (default: 60 minutes)
- Background cleanup task runs every 5 minutes to remove expired sessions
- Only the last 10 messages per session are kept (older messages auto-deleted)

### Session Lifecycle

1. **Create**: `POST /api/sessions` creates a new session with unique ID
2. **Active**: Each message extends the session expiration by SESSION_TIMEOUT_MINUTES
3. **Expired**: Sessions expire after inactivity timeout
4. **Cleanup**: Background task deletes expired sessions every 5 minutes

### Upgrade Notes

If upgrading from an in-memory version:
- Existing in-memory sessions will be lost on first deployment
- Users will need to create new sessions after upgrade
- No data migration needed (sessions are ephemeral by design)

## Troubleshooting

### Database Connection Errors

**Error**: `connection refused` or `authentication failed`

**Solution**:
1. Verify PostgreSQL is running: `pg_isready`
2. Check connection strings in `.env`
3. Verify users exist: `psql -U postgres -c "\du"`
4. Test connections: `python test_connections.py`

### Session Tables Not Found

**Error**: `relation "chat_sessions" does not exist`

**Solution**:
```bash
psql -U postgres -d croyance -f scripts/create_session_tables.sql
```

### LLM Provider Errors

**Error**: `Invalid API key` or `Model not found`

**Solution**:
1. Verify API key in `.env` is correct
2. Check model name matches provider's available models
3. Ensure provider account has sufficient credits/quota

### Permission Denied on Session Tables

**Error**: `permission denied for table chat_sessions`

**Solution**:
```bash
# Reconnect as superuser and run:
psql -U postgres -d croyance -f scripts/setup_app_user.sql
```

### Tests Failing

**Error**: Tests fail with database connection errors

**Solution**:
- Tests use mocked database connections, no real database needed
- Ensure all dependencies installed: `pip install -r requirements.txt`
- Check for import errors: `python -c "import app.services.session_service"`

## Project Structure

```
backend/
├── app/
│   ├── api/
│   │   └── routes.py          # FastAPI endpoints
│   ├── core/
│   │   ├── config.py          # Configuration management
│   │   └── database.py        # Database connection pooling
│   ├── models/
│   │   └── schemas.py         # Pydantic models
│   ├── services/
│   │   ├── llm_service.py     # LLM provider orchestration
│   │   ├── query_service.py   # Database query execution
│   │   ├── session_service.py # Session persistence
│   │   └── providers/         # LLM provider implementations
│   └── main.py                # FastAPI application
├── schema/
│   ├── database_schema.sql    # Tank database schema
│   ├── llm_schema.md          # Schema for LLM context
│   └── allowed_tables.py      # Whitelist for query safety
├── scripts/
│   ├── setup_db_user.sql      # Create readonly user
│   ├── setup_app_user.sql     # Create app user
│   └── create_session_tables.sql  # Create session tables
├── tests/                     # Test suite (72+ tests)
├── .env.example               # Environment template
├── requirements.txt           # Python dependencies
└── README.md                  # This file
```

## Security Considerations

- **Read-Only Database User**: Tank data queries use a readonly user with no write permissions
- **Separate App User**: Session management uses a separate user with limited permissions
- **SQL Injection Protection**: All queries use parameterized statements
- **API Key Security**: Never commit `.env` file to version control
- **CORS Configuration**: Configure `allow_origins` in `main.py` for production

## Contributing

1. Run tests before committing: `pytest`
2. Follow existing code style (PEP 8)
3. Add tests for new features
4. Update this README for significant changes

## License

[Your License Here]
