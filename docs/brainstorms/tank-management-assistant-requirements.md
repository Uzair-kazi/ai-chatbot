---
title: Tank Management Portal Assistant
date: 2026-04-23
status: ready-for-planning
scope: standard
---

# Tank Management Portal Assistant

## Overview

A conversational AI assistant that helps non-technical warehouse and administrative staff query the tank management database using natural language. Employees can ask questions like "where is tank ABC123?" or "show me all tanks in cleaning status" and receive accurate, formatted responses without needing to know SQL or navigate complex dashboard filters.

## Problem Statement

The tank management system tracks a complex operational workflow across vehicles, ISO tanks, service operations, Suraksha compliance, surveys, and material management. The database has 50+ tables with intricate relationships. Non-technical staff (warehouse workers, admin personnel, operators) need quick answers to operational questions but cannot write SQL queries or navigate technical interfaces effectively.

Current alternatives:
- Ask technical staff to run queries (creates bottlenecks, delays decisions)
- Learn to use complex dashboard filters (high learning curve, error-prone)
- Direct database access (security risk, requires SQL knowledge)

## Success Criteria

1. **Accuracy**: 95%+ of queries generate correct SQL that returns the intended data
2. **Security**: Zero unauthorized data access; all queries are SELECT-only and validated
3. **Speed**: Responses delivered within 5 seconds for typical queries
4. **Cost**: LLM API costs stay under $0.10 per query on average
5. **Usability**: Non-technical users can successfully answer their questions without assistance

## User Personas

**Primary: Warehouse Operator (Non-Technical)**
- Needs to check tank status, vehicle locations, cleaning progress
- Asks simple, direct questions: "Is tank T123 ready?" "Where is vehicle MH-01-1234?"
- No SQL knowledge, minimal technical background
- Uses the system 10-20 times per day

**Secondary: Administrative Staff**
- Needs reports on cleaning schedules, certificate status, bay occupancy
- Asks slightly more complex questions involving counts, date ranges, status filters
- Comfortable with spreadsheets but not databases
- Uses the system 5-10 times per day

## Core Functionality

### Initial Setup and Configuration

Before the assistant can run, administrators must:
1. **Database Setup**: Create a read-only PostgreSQL user with SELECT-only permissions
2. **Environment Configuration**: Set database connection details, LLM API keys, and security settings
3. **Schema Registration**: Load the tank management schema definition into the assistant's context
4. **Deployment**: Deploy the FastAPI backend and React frontend to hosting environment
5. **Authentication Setup**: Configure user authentication (integrate with existing system or standalone)

Setup documentation must cover:
- Step-by-step database user creation and permission grants
- Environment variable configuration (.env file format)
- Schema definition file format and location
- Local development setup (Docker Compose for easy local testing)
- Production deployment checklist
- Troubleshooting common setup issues

### Natural Language Query Interface

Users type questions in plain English. The assistant:
1. Interprets the question using LLM (Claude or GPT-4)
2. Generates appropriate SQL SELECT query
3. Validates query for safety (SELECT-only, valid tables, no dangerous operations)
4. Executes query against PostgreSQL database
5. Formats results in clear, conversational language

### Database Connectivity

The assistant connects to PostgreSQL using:
- **Read-only database user**: Separate PostgreSQL role with SELECT-only grants on all relevant tables
- **Connection pooling**: Efficient connection management for concurrent queries
- **Connection string**: Configured via environment variables (host, port, database, user, password)
- **SSL/TLS**: Encrypted connections to database (required for production)
- **Timeout handling**: Query timeout limits to prevent long-running queries from blocking

Database connection details are never exposed to users or included in LLM prompts.

### Conversation Context

The assistant maintains conversation history within a session:
- Users can ask follow-up questions: "What about yesterday?" "Show me only the rejected ones"
- Context carries forward (if discussing tank T123, "show its cleaning history" knows which tank)
- Sessions persist for the duration of the user's work session

### Query Safety Layer

Before executing any SQL:
- Parse and validate SQL syntax
- Verify query is SELECT-only (no INSERT, UPDATE, DELETE, DROP, ALTER, etc.)
- Check that referenced tables exist in the known schema
- Use read-only database connection with limited permissions
- Reject queries that attempt to access system tables or metadata

### Result Formatting

Results are presented in natural language:
- Single values: "Tank T123 is currently IN status"
- Small tables: Formatted as readable lists or simple tables
- Large result sets: Summarized with key highlights + row count
- Empty results: Clear message suggesting alternative queries

## Technical Approach

### Architecture: Schema-Aware Agent with Tool Calling

**Stack:**
- Backend: Python with FastAPI
- Frontend: React-based web interface
- Database: PostgreSQL (read-only connection)
- LLM: Claude API (Anthropic) with tool calling

**Flow:**
1. User submits question via web interface
2. Backend sends question + schema context + conversation history to Claude
3. Claude uses `query_database` tool to generate and execute SQL
4. Tool validates SQL, executes against read-only connection, returns results
5. Claude formats results into conversational response
6. Response displayed to user; conversation history updated

**Key Components:**
- **query_database tool**: Accepts SQL string, validates, executes, returns results
- **Schema context**: Full table/column definitions + enum values provided to LLM
- **Conversation manager**: Stores session history, manages context window
- **Validation layer**: SQL parser + safety checks before execution
- **Read-only DB connection**: Separate PostgreSQL user with SELECT-only grants

### Schema Context Management

The database schema (50+ tables) is provided to the LLM as context:
- Table names, column names, data types
- Enum value lists (VehicleStatus, CertificateType, etc.)
- Key relationships (foreign keys, common JOIN patterns)
- Usage rules (e.g., "use exact enum values", "table names are case-sensitive")

Schema is embedded in the system prompt, not regenerated per query.

## Scope Boundaries

### In Scope
- Natural language to SQL query generation
- SELECT-only queries across all documented tables
- Conversation context for follow-up questions
- Basic result formatting (text, simple tables)
- Query validation and safety checks
- Session management (conversation history)
- Web-based chat interface
- **Setup and deployment documentation**:
  - Database user creation and permission setup
  - Environment configuration guide
  - Local development setup (Docker Compose)
  - Production deployment checklist
  - Schema definition file format
  - Troubleshooting guide
- **Database connectivity layer**:
  - PostgreSQL connection with read-only user
  - Connection pooling and timeout handling
  - SSL/TLS encrypted connections
  - Environment-based configuration

### Out of Scope (for initial version)
- Data modification (INSERT, UPDATE, DELETE) — read-only assistant
- Saved queries or bookmarks — pure conversational interface
- Export to CSV/Excel — can be added later
- Scheduled reports or alerts — can be added later
- Multi-user collaboration (shared queries, comments)
- Query performance optimization suggestions
- Visual charts or graphs — text/table responses only
- Mobile app — web interface only
- Integration with other systems (Slack, email, etc.)

### Deferred for Later
- Query caching for common questions (cost optimization)
- "Explain this query" feature (show generated SQL to technical users)
- Query history and analytics (what questions are asked most)
- Role-based access control (all authenticated users see all data initially)
- Advanced result formatting (pivot tables, aggregations)

## Key Design Decisions

### Why Tool Calling Over Direct Prompting?
Tool calling provides:
- Explicit, testable validation layer
- Clear separation between query generation and result formatting
- Easier debugging (tool calls are logged and inspectable)
- Natural extension point for future tools (export, alerts, etc.)
- Better cost control (schema context persists across conversation)

### Why Claude Over GPT-4?
- Superior tool calling implementation
- Better at following strict instructions (SELECT-only constraint)
- Longer context window for complex schemas
- Strong SQL generation capabilities

(Can be reconsidered based on cost/performance testing)

### Why Read-Only Connection?
Defense in depth:
- Even if LLM generates malicious SQL, database rejects it
- Even if validation layer has bugs, database prevents damage
- Simplifies security model (no need to validate UPDATE/DELETE logic)

### Why Session-Based Conversation?
Non-technical users think conversationally:
- "Show me tanks in cleaning" → "Which ones are overdue?" → "What about bay 5?"
- Requiring fully-formed questions each time increases cognitive load
- Context makes the assistant feel more helpful and intelligent

## Technical Constraints

1. **PostgreSQL database**: Schema is fixed, assistant must work with existing structure
2. **Read-only access**: No data modifications allowed
3. **Case-sensitive table names**: Schema uses mixed case (e.g., `surveyForm`, `iso_tank`)
4. **Enum values**: Must use exact values from documented lists
5. **Response time**: Target 5 seconds, includes LLM call + query execution
6. **Cost budget**: Approximately $0.10 per query (rough target for viability)

## Security Considerations

1. **SQL Injection Prevention**: Use parameterized queries where possible; validate all generated SQL
2. **Query Validation**: Parse SQL before execution; reject non-SELECT statements
3. **Database Permissions**: Read-only user with SELECT-only grants
4. **Authentication**: Users must authenticate to access assistant (mechanism TBD)
5. **Audit Logging**: Log all queries (user, timestamp, question, generated SQL, results)
6. **Rate Limiting**: Prevent abuse (e.g., 100 queries per user per hour)

## Open Questions

1. **Authentication mechanism**: Integrate with existing auth system or build new?
2. **LLM provider**: Claude vs GPT-4 — need cost/performance comparison
3. **Conversation timeout**: How long should sessions persist? 1 hour? 8 hours?
4. **Result size limits**: What's the max rows to return? 100? 1000?
5. **Error handling**: How much SQL detail to show users when queries fail?
6. **Database environment**: Connect to production database directly or use read replica?
7. **Schema updates**: How to handle schema changes when database evolves?

## Deliverables

### Code Deliverables
1. **Backend API** (Python/FastAPI)
   - query_database tool implementation
   - LLM integration (Claude API)
   - SQL validation layer
   - Database connection management
   - Session/conversation management
   - Authentication middleware

2. **Frontend Application** (React)
   - Chat interface
   - Message history display
   - Loading states and error handling
   - User authentication UI

3. **Database Setup Scripts**
   - SQL script to create read-only user
   - Permission grant statements
   - Connection validation script

4. **Configuration Files**
   - Environment variable template (.env.example)
   - Schema definition file (JSON or YAML)
   - Docker Compose for local development

### Documentation Deliverables
1. **Setup Guide** (`docs/setup.md`)
   - Prerequisites (Python, Node.js, PostgreSQL access)
   - Database user creation steps
   - Environment configuration
   - Local development setup
   - Running the application

2. **Deployment Guide** (`docs/deployment.md`)
   - Production environment requirements
   - Database connection security (SSL/TLS)
   - Environment variable configuration
   - Hosting recommendations
   - Health check endpoints

3. **Schema Definition Guide** (`docs/schema-definition.md`)
   - How to define the schema file
   - Adding new tables/columns
   - Enum value documentation
   - Relationship documentation

4. **Troubleshooting Guide** (`docs/troubleshooting.md`)
   - Common setup errors
   - Database connection issues
   - LLM API errors
   - Query validation failures
   - Performance issues

5. **User Guide** (`docs/user-guide.md`)
   - How to ask questions
   - Example queries
   - Understanding responses
   - Conversation tips

## Dependencies

- Access to production PostgreSQL database (or realistic staging copy)
- Permissions to create read-only database user
- Claude API key (or OpenAI API key)
- Hosting environment for FastAPI backend + React frontend
- Authentication system (if integrating with existing)
- SSL/TLS certificates for database connection (production)
- Docker (for local development setup)

## Non-Goals

- This is not a business intelligence tool (no dashboards, charts, or analytics)
- This is not a data modification interface (no CRUD operations)
- This is not a database admin tool (no schema changes, no performance tuning)
- This is not a replacement for structured dashboards (complements, not replaces)

## Success Metrics (Post-Launch)

- Query accuracy rate (% of queries that return correct results)
- User satisfaction (survey or feedback mechanism)
- Query volume (queries per day, per user)
- Response time distribution (p50, p95, p99)
- Cost per query (LLM API costs)
- Error rate (% of queries that fail validation or execution)
- Adoption rate (% of target users actively using the assistant)
