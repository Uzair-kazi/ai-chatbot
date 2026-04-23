---
title: fix: Prevent LLM providers from attempting database schema introspection
type: fix
status: completed
date: 2026-04-23
---

# fix: Prevent LLM providers from attempting database schema introspection

## Overview

The Tank Management Assistant backend LLM providers are generating SQL queries that attempt to access PostgreSQL system tables like `information_schema`, which are correctly blocked by our security validator. Despite having extracted and integrated the complete database schema, LLM providers are still trying to introspect the database structure instead of using the provided schema information.

---

## Problem Frame

The system has a comprehensive schema extraction system that discovered all 71 tables with complete metadata and generated auto-updating schema files. However, LLM providers are still generating queries like:

```sql
SELECT table_name, column_name, data_type 
FROM information_schema.columns 
WHERE table_name IN ('iso_tank', 'survey_checklist', 'surveyForm') 
ORDER BY table_name, ordinal_position;
```

This indicates the LLMs are trying to discover schema information instead of using the comprehensive schema already provided in `backend/schema/llm_schema.md`.

---

## Requirements Trace

- R1. LLM providers must use the extracted schema files instead of attempting database introspection
- R2. All queries must be generated using the known table and column information from `backend/schema/llm_schema.md`
- R3. System must prevent any attempts to query `information_schema`, `pg_catalog`, or other system tables
- R4. LLM providers must generate correct PostgreSQL syntax using the provided schema context

---

## Scope Boundaries

- Modifying the core query validation logic (already working correctly)
- Adding new LLM providers beyond the existing five
- Changing the database schema extraction process (already complete)

---

## Context & Research

### Relevant Code and Patterns

- `backend/app/services/providers/` - All LLM provider implementations with schema loading
- `backend/schema/llm_schema.md` - PostgreSQL-specific schema for LLMs with examples
- `backend/app/services/query_service.py` - Query validation (working correctly)
- `backend/schema/allowed_tables.py` - Auto-generated table list (integrated)

### Current Issue Analysis

The error shows the LLM is generating introspection queries instead of using the comprehensive schema context that includes:
- All 71 tables with row counts
- PostgreSQL-specific syntax examples
- Column information with proper quoting requirements
- Common query patterns

---

## Key Technical Decisions

- **Schema Context Enhancement**: Strengthen the schema context in LLM provider prompts to make it clear that all necessary schema information is already provided
- **Explicit Instruction Addition**: Add explicit instructions to prevent database introspection attempts
- **Context Positioning**: Move schema information to the beginning of system prompts for higher priority
- **Example Query Enhancement**: Include more PostgreSQL-specific examples in the schema context

---

## Implementation Units

- [x] U1. **Enhance LLM Provider Schema Context**

**Goal:** Update all LLM providers to use stronger schema context that prevents introspection attempts

**Requirements:** R1, R2, R3, R4

**Dependencies:** None

**Files:**
- Modify: `backend/app/services/providers/claude_provider.py`
- Modify: `backend/app/services/providers/openai_provider.py` 
- Modify: `backend/app/services/providers/gemini_provider.py`

**Approach:**
- Add explicit anti-introspection instructions to system prompts
- Emphasize that complete schema information is already provided
- Include more PostgreSQL syntax examples
- Position schema context at the beginning of system messages for higher priority

**Test scenarios:**
- Happy path: LLM generates valid query using provided schema without introspection attempts
- Error path: LLM receives question about unknown table and asks for clarification instead of trying to discover schema
- Integration: End-to-end test with real question generates correct PostgreSQL query using known tables

**Verification:**
- All LLM providers generate queries using only tables from the provided schema
- No queries attempt to access `information_schema` or other system tables
- Generated queries use correct PostgreSQL syntax with proper column quoting

- [x] U2. **Add Comprehensive LLM Provider Tests**

**Goal:** Create tests that verify LLM providers don't attempt database introspection

**Requirements:** R1, R3

**Dependencies:** U1

**Files:**
- Create: `backend/tests/test_llm_providers.py`

**Approach:**
- Mock LLM API responses to return introspection queries
- Verify that such responses are handled appropriately
- Test that providers use provided schema context correctly
- Ensure no system table access attempts

**Test scenarios:**
- Happy path: Provider generates valid query using provided schema
- Error path: Provider attempts introspection and system handles it gracefully
- Edge case: Provider receives ambiguous question and asks for clarification
- Integration: Full query flow from question to validated SQL

**Verification:**
- Tests pass showing providers don't generate introspection queries
- Mock scenarios demonstrate proper schema usage
- Error handling works when providers generate invalid queries

- [x] U3. **Update Schema Loading Error Handling**

**Goal:** Improve error handling when schema files cannot be loaded

**Requirements:** R2

**Dependencies:** None

**Files:**
- Modify: `backend/app/services/providers/claude_provider.py`
- Modify: `backend/app/services/providers/openai_provider.py`
- Modify: `backend/app/services/providers/gemini_provider.py`

**Approach:**
- Add better fallback behavior when schema files are missing
- Log warnings when falling back to minimal schema
- Ensure graceful degradation without system table access

**Test scenarios:**
- Error path: Schema file missing, provider uses minimal fallback schema
- Error path: Schema file corrupted, provider handles gracefully
- Happy path: Schema loads successfully and is used correctly

**Verification:**
- Providers handle missing schema files gracefully
- Fallback schemas don't include system table references
- Appropriate warnings are logged for debugging

---

## System-Wide Impact

- **Error propagation:** Schema loading failures should not cause system crashes, only degraded functionality with warnings
- **Integration coverage:** End-to-end tests should verify the complete flow from user question to valid SQL without introspection
- **Unchanged invariants:** Query validation logic remains unchanged and continues to block system table access

---

## Risks & Dependencies

| Risk | Mitigation |
|------|------------|
| LLMs still attempt introspection despite stronger prompts | Add explicit validation in provider code to catch and reject introspection queries |
| Schema context becomes too large for LLM context windows | Monitor token usage and optimize schema presentation if needed |
| Fallback schemas are too minimal for useful queries | Ensure fallback includes core tables like iso_tank, suraksha_certificate |

---

## Sources & References

- **Current error:** LLM generating `SELECT ... FROM information_schema.columns` queries
- **Schema files:** `backend/schema/llm_schema.md`, `backend/schema/allowed_tables.py`
- **Provider implementations:** `backend/app/services/providers/`
- **Query validation:** `backend/app/services/query_service.py`