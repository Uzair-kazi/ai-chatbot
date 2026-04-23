# Tank Management Assistant Backend

A conversational AI assistant that helps warehouse and administrative staff query the tank management database using natural language.

## Overview

This backend API accepts natural language questions, uses LLM (Claude or OpenAI) to generate SQL queries, validates and executes them against PostgreSQL, and returns formatted responses. The MVP includes session-based conversation history for follow-up questions.

## Features

- Natural language to SQL query generation
- Multi-provider LLM support (Claude, OpenAI)
- SQL validation (SELECT-only, table existence checks)
- PostgreSQL read-only connection
- Session-based conversation history
- REST API with automatic OpenAPI documentation

## Prerequisites

- Python 3.11 or higher
- PostgreSQL 14 or higher
- LLM API key (Claude from Anthropic or OpenAI)

## Quick Start

### 1. Database Setup

Create a read-only PostgreSQL user:

```bash
psql -U postgres -d tank_management -f backend/scripts/setup_db_user.sql
```

### 2. Environment Configuration

Copy the example environment file and configure it:

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` and set:
- `DATABASE_URL`: Your PostgreSQL connection string
- `LLM_PROVIDER`: Either `claude` or `openai`
- `LLM_API_KEY`: Your API key from the chosen provider

### 3. Install Dependencies

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Run the Server

```bash
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`

## API Usage

### Ask a Question

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Show me all tanks currently in cleaning status"
  }'
```

### Continue a Conversation

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What about tanks in queue?",
    "session_id": "your-session-id-from-previous-response"
  }'
```

### View Conversation History

```bash
curl http://localhost:8000/api/sessions/{session_id}
```

## API Documentation

Interactive API documentation is available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Testing

Run tests with pytest:

```bash
pytest
```

## Documentation

- [Setup Guide](docs/setup.md) - Detailed setup instructions
- [API Usage](docs/api-usage.md) - API endpoint documentation and examples
- [Database Schema](backend/schema/database_schema.sql) - Tank management database schema

## Architecture

- **FastAPI**: Web framework with automatic API documentation
- **Pydantic**: Data validation and settings management
- **psycopg2**: PostgreSQL database adapter
- **Anthropic/OpenAI**: LLM providers for query generation
- **sqlparse**: SQL query parsing and validation

## Known Limitations (MVP)

- Sessions are stored in-memory (lost on server restart)
- No authentication or authorization
- No rate limiting
- No persistent audit logging
- Local development only (no production deployment config)

## License

Proprietary - Internal use only
