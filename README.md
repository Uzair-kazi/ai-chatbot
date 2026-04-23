# Tank Management Assistant

AI-powered conversational interface for querying a tank management database using natural language.

## Overview

This project provides a backend API that converts natural language questions into SQL queries, executes them against a PostgreSQL database, and returns conversational responses. It supports multiple LLM providers (Claude, OpenAI, DeepSeek, Groq, Gemini) and maintains conversation history for follow-up questions.

## Features

- **Natural Language to SQL**: Convert questions like "How many tanks do we have?" into SQL queries
- **Multi-Provider LLM Support**: Choose from Claude, OpenAI, DeepSeek, Groq, or Gemini
- **Conversation History**: Session-based tracking for follow-up questions
- **Query Validation**: Whitelist-based validation (SELECT-only, known tables)
- **Connection Pooling**: Efficient PostgreSQL connection management
- **REST API**: FastAPI with automatic OpenAPI documentation
- **Comprehensive Testing**: 72+ tests covering all components

## Architecture

```
backend/
├── app/
│   ├── api/              # REST API endpoints
│   ├── core/             # Configuration and database
│   ├── models/           # Pydantic schemas
│   └── services/         # Business logic
│       ├── providers/    # LLM provider implementations
│       ├── llm_service.py
│       ├── query_service.py
│       └── session_service.py
├── tests/                # Comprehensive test suite
└── scripts/              # Database setup scripts
```

## Prerequisites

- Python 3.13+
- PostgreSQL 12+
- API key for your chosen LLM provider

## Setup Instructions

### 1. Clone the Repository

```bash
git clone <repository-url>
cd ai-chat-bot
```

### 2. Set Up Python Environment

```bash
cd backend
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure Database

#### Create Read-Only Database User

Run the setup script to create a read-only PostgreSQL user:

```bash
psql -U postgres -d tank_management -f scripts/setup_db_user.sql
```

This creates a `chatbot_readonly` user with SELECT-only permissions.

#### Update Password

Set a secure password for the read-only user:

```sql
ALTER USER chatbot_readonly WITH PASSWORD 'your_secure_password';
```

### 4. Configure Environment Variables

Copy the example environment file:

```bash
cp .env.example .env
```

Edit `.env` with your configuration:

```bash
# Database Configuration
DATABASE_URL=postgresql://chatbot_readonly:your_password@localhost:5432/tank_management

# LLM Provider Configuration
# Supported: claude, openai, deepseek, groq, gemini
LLM_PROVIDER=deepseek

# LLM API Key (get from your provider)
LLM_API_KEY=your_api_key_here

# Optional: Base URL for OpenAI-compatible providers
# DeepSeek: https://api.deepseek.com (auto-set)
# Groq: https://api.groq.com/openai/v1 (auto-set)
LLM_BASE_URL=

# Session Configuration (optional)
SESSION_TIMEOUT_MINUTES=60
QUERY_TIMEOUT_SECONDS=30
MAX_RESULT_ROWS=100
```

### 5. Get API Keys

#### Claude (Anthropic)
- Visit: https://console.anthropic.com/
- Create an API key
- Set `LLM_PROVIDER=claude`

#### OpenAI
- Visit: https://platform.openai.com/api-keys
- Create an API key
- Set `LLM_PROVIDER=openai`

#### DeepSeek (Recommended - Cost-Effective)
- Visit: https://platform.deepseek.com/
- Create an API key
- Set `LLM_PROVIDER=deepseek`

#### Groq
- Visit: https://console.groq.com/
- Create an API key
- Set `LLM_PROVIDER=groq`

#### Gemini
- Visit: https://aistudio.google.com/app/apikey
- Create an API key
- Set `LLM_PROVIDER=gemini`

### 6. Run Tests

Verify everything is set up correctly:

```bash
# Run all tests
pytest

# Run specific test files
pytest tests/test_config.py
pytest tests/test_database.py
pytest tests/test_query_service.py
pytest tests/test_session_service.py

# Run with verbose output
pytest -v
```

### 7. Start the API Server

```bash
# Development mode
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production mode
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

The API will be available at:
- API: http://localhost:8000
- Interactive Docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## API Usage

### Health Check

```bash
curl http://localhost:8000/api/health
```

Response:
```json
{
  "status": "healthy",
  "database": "connected",
  "llm_provider": "deepseek",
  "active_sessions": 0
}
```

### Chat Endpoint

#### New Conversation

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "question": "How many tanks do we have?"
  }'
```

Response:
```json
{
  "success": true,
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "response": "We currently have 5 tanks in the system.",
  "sql_query": "SELECT COUNT(*) FROM tanks",
  "row_count": 1
}
```

#### Follow-Up Question

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Show me the largest one",
    "session_id": "550e8400-e29b-41d4-a716-446655440000"
  }'
```

### Get Session History

```bash
curl http://localhost:8000/api/sessions/550e8400-e29b-41d4-a716-446655440000
```

## Database Schema

The system has access to the following tables:

- `tanks`: Tank inventory (id, name, capacity, type_id, location_id, status)
- `tank_readings`: Sensor readings (id, tank_id, reading_value, reading_date, sensor_type)
- `tank_types`: Tank type definitions (id, type_name, description)
- `locations`: Location information (id, location_name, address)
- `alerts`: System alerts (id, tank_id, alert_type, alert_message, created_at)
- `maintenance_logs`: Maintenance history (id, tank_id, maintenance_type, performed_at, notes)

## Security

- **Read-Only Access**: Database user has SELECT-only permissions
- **Query Validation**: Only SELECT queries allowed, validated against whitelist
- **No Hardcoded Credentials**: All sensitive data in environment variables
- **SQL Injection Protection**: Queries validated before execution

## Testing

The project includes 72+ tests covering:

- Configuration validation (11 tests)
- Database connection pooling (9 tests)
- Query validation (28 tests)
- Query execution (10 tests)
- Session management (17 tests)

Run tests with coverage:

```bash
pytest --cov=app --cov-report=html
```

## Troubleshooting

### Database Connection Issues

```bash
# Test database connection
psql -U chatbot_readonly -d tank_management -h localhost

# Check if user has correct permissions
psql -U postgres -d tank_management -c "\du chatbot_readonly"
```

### LLM API Issues

- **Authentication Error**: Verify your API key is correct in `.env`
- **Rate Limit**: Wait a few moments and try again
- **Invalid Provider**: Check `LLM_PROVIDER` is one of: claude, openai, deepseek, groq, gemini

### Session Expired

Sessions expire after 60 minutes of inactivity (configurable via `SESSION_TIMEOUT_MINUTES`). Start a new conversation without providing a `session_id`.

## Development

### Project Structure

- `app/core/`: Configuration and database connection
- `app/services/`: Business logic (LLM, query, session)
- `app/services/providers/`: LLM provider implementations
- `app/api/`: REST API endpoints
- `app/models/`: Pydantic schemas
- `tests/`: Test suite

### Adding a New LLM Provider

1. Create `app/services/providers/new_provider.py`
2. Implement `LLMProvider` interface
3. Add to `app/services/providers/__init__.py`
4. Update `app/services/llm_service.py` provider selection
5. Update `app/core/config.py` to include new provider in Literal type

## License

Proprietary - Internal use only

## Contributing

For internal development only.
