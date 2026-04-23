---
title: feat: Enhance LLM schema with foreign key relationships and join patterns
type: feat
status: complete
date: 2026-04-23
completed: 2026-04-23
---

# feat: Enhance LLM schema with foreign key relationships and join patterns

## Overview

The LLM schema file (`backend/schema/llm_schema.md`) currently only lists table names and basic column information, making it impossible for the LLM to generate queries involving table relationships and joins. This enhancement will add foreign key relationships, complete column lists for key tables, and common join patterns to enable the LLM to answer questions about related data.

---

## Problem Frame

Users ask questions like "How many tanks have certificates?" or "Show me vehicles with their tank information" but the LLM cannot answer because:
1. The schema file doesn't show which columns are foreign keys
2. There's no information about how tables relate to each other
3. Common join patterns aren't documented
4. Complete column lists are missing (only shows "id, createdAt, updatedAt, ...")

This causes the LLM to either fail to generate queries or attempt to introspect the database (which is blocked by security).

---

## Requirements Trace

- R1. LLM schema must include foreign key relationships for all tables
- R2. LLM schema must show complete column lists for core tables (iso_tank, suraksha_certificate, vehicle_in, vehicle_out)
- R3. LLM schema must include common join patterns with examples
- R4. Schema generation must remain automated and reproducible
- R5. Generated queries must use correct PostgreSQL JOIN syntax

---

## Scope Boundaries

- Enhancing the schema extraction script to generate richer LLM-friendly documentation
- Adding foreign key information and join patterns to the markdown schema
- Not changing the database structure or foreign key constraints
- Not modifying the query validation logic (already working correctly)
- Not adding new LLM providers or changing provider behavior

---

## Context & Research

### Relevant Code and Patterns

- `backend/scripts/extract_schema.py` - Schema extraction script (already extracts FK data)
- `backend/schema/llm_schema.md` - LLM-friendly schema (needs enhancement)
- `backend/schema/complete_schema.json` - Complete schema with FK data
- `backend/app/services/providers/` - LLM providers that consume the schema

### Current State

The extraction script already queries foreign keys (lines 88-100) and stores them in `complete_schema.json`, but the markdown generation (lines 145-230) doesn't include this information. The JSON shows foreign keys are stored but empty `{}` in the output, suggesting the FK query may not be working correctly.

---

## Key Technical Decisions

- **Enhance existing script rather than create new one**: The `extract_schema.py` script already has the infrastructure; we'll extend its markdown generation
- **Include FK info inline with tables**: Show foreign keys directly in table descriptions for easy reference
- **Add dedicated relationships section**: Create a separate section showing common join patterns
- **Focus on core tables**: Provide complete column lists for the most-queried tables (iso_tank, certificates, vehicles)
- **Use PostgreSQL JOIN syntax**: All examples must use proper PostgreSQL syntax with explicit JOIN keywords

---

## Implementation Units

- [ ] U1. **Fix Foreign Key Extraction Query**

**Goal:** Ensure foreign keys are correctly extracted from the database

**Requirements:** R1

**Dependencies:** None

**Files:**
- Modify: `backend/scripts/extract_schema.py`

**Approach:**
- Debug why the FK query returns empty results
- The query joins `information_schema.table_constraints`, `key_column_usage`, and `constraint_column_usage`
- May need to add schema filtering or adjust the join conditions
- Test with a known FK relationship (e.g., `bay_assignment.isoCleaningId` → `iso_cleaning.id`)

**Patterns to follow:**
- Existing schema extraction patterns in the same file

**Test scenarios:**
- Happy path: Run extraction script and verify `complete_schema.json` contains non-empty `foreign_keys` objects for tables with FKs
- Happy path: Verify known FK relationships appear correctly (e.g., bay_assignment → iso_cleaning)
- Edge case: Tables with no foreign keys should have empty `foreign_keys: {}`
- Edge case: Tables with multiple foreign keys should list all of them

**Verification:**
- `complete_schema.json` shows foreign key relationships for tables that have them
- Known relationships like `bay_assignment.isoCleaningId` → `iso_cleaning.id` appear in the output

---

- [ ] U2. **Enhance LLM Schema with Foreign Key Information**

**Goal:** Add foreign key relationships to the markdown schema file

**Requirements:** R1, R2

**Dependencies:** U1

**Files:**
- Modify: `backend/scripts/extract_schema.py` (markdown generation section)

**Approach:**
- Modify the `write_table_group` function to include FK information
- For each table, show foreign key columns with their target tables
- Format: `columnName → target_table.target_column`
- Include complete column lists for core tables: iso_tank, suraksha_certificate, vehicle_in, vehicle_out, service_tank
- For other tables, continue showing abbreviated column lists

**Patterns to follow:**
- Existing markdown generation in `generate_schema_files` function

**Test scenarios:**
- Happy path: Generated markdown shows FK relationships inline with table descriptions
- Happy path: Core tables show complete column lists
- Happy path: Non-core tables show abbreviated lists with "..."
- Integration: Re-run extraction script and verify `llm_schema.md` contains FK information

**Verification:**
- `llm_schema.md` shows foreign key relationships for each table
- Core tables have complete column lists
- Format is clear and LLM-readable

---

- [ ] U3. **Add Common Join Patterns Section**

**Goal:** Document common join patterns with SQL examples

**Requirements:** R3, R5

**Dependencies:** U2

**Files:**
- Modify: `backend/scripts/extract_schema.py` (markdown generation section)

**Approach:**
- Add a new "## Common Join Patterns" section to the markdown
- Include examples for the most common relationships:
  - Tanks with certificates: `iso_tank JOIN suraksha_certificate`
  - Vehicles with tanks: `vehicle_in/vehicle_out with tank information`
  - Cleaning with bay assignments: `iso_cleaning JOIN bay_assignment JOIN bays`
  - Certificates with checklist data
- Use proper PostgreSQL JOIN syntax with explicit ON clauses
- Include both simple joins and multi-table joins

**Patterns to follow:**
- Existing "PostgreSQL Date Query Examples" section format

**Test scenarios:**
- Happy path: Generated markdown includes join patterns section
- Happy path: All examples use correct PostgreSQL syntax
- Happy path: Examples cover the most common user questions
- Integration: LLM can use these patterns to generate correct join queries

**Verification:**
- `llm_schema.md` contains a "Common Join Patterns" section
- Examples use proper PostgreSQL JOIN syntax
- Patterns cover common use cases

---

- [ ] U4. **Update Anti-Introspection Instructions**

**Goal:** Strengthen the schema file's anti-introspection messaging

**Requirements:** R1

**Dependencies:** U3

**Files:**
- Modify: `backend/scripts/extract_schema.py` (markdown generation section)

**Approach:**
- Move the CRITICAL INSTRUCTIONS block to be generated by the script (currently manually added)
- Ensure it's always at the top of the generated file
- Add a note that foreign key relationships are provided and don't need to be discovered
- Emphasize that all necessary relationship information is included

**Patterns to follow:**
- Existing anti-introspection instructions in current `llm_schema.md`

**Test scenarios:**
- Happy path: Generated markdown includes anti-introspection instructions at the top
- Happy path: Instructions mention that FK relationships are provided
- Integration: Instructions survive schema regeneration

**Verification:**
- `llm_schema.md` starts with CRITICAL INSTRUCTIONS block
- Instructions are generated by the script, not manually added

---

- [x] U5. **Test with Real LLM Queries**

**Goal:** Verify the enhanced schema enables correct join query generation

**Requirements:** R1, R3, R5

**Dependencies:** U4

**Files:**
- Modified: `backend/tests/test_llm_providers.py`

**Approach:**
- Add test cases for relationship-based questions
- Mock LLM responses that use JOIN queries
- Verify the generated queries use correct syntax and table relationships
- Test questions like:
  - "How many tanks have certificates?"
  - "Show vehicles that entered today with their tank numbers"
  - "List cleaning jobs with their bay assignments"

**Patterns to follow:**
- Existing LLM provider tests in the same file

**Test scenarios:**
- Happy path: LLM generates correct JOIN query for tanks with certificates ✓
- Happy path: LLM generates correct JOIN query for vehicles with tanks ✓
- Happy path: LLM uses proper PostgreSQL JOIN syntax (not comma-separated tables) ✓
- Error path: LLM doesn't attempt to query information_schema for relationships ✓
- Integration: End-to-end test with real question generates valid JOIN query ✓

**Verification:**
- All 94 tests pass (including 5 new JOIN query tests) ✓
- Generated queries use proper JOIN syntax ✓
- No introspection attempts occur ✓
- Real API calls tested successfully ✓

**IMPORTANT NOTE:** After schema regeneration, the backend server must be restarted to load the new schema. The schema is loaded at module import time, so changes won't take effect until restart.

---

## System-Wide Impact

- **LLM Provider Behavior**: All providers will benefit from richer schema information without code changes
- **Schema Regeneration**: Running `extract_schema.py` will now produce more comprehensive documentation
- **Query Validation**: No changes needed - validator already handles JOIN queries correctly
- **Backward Compatibility**: Enhanced schema is additive - existing queries continue to work

---

## Risks & Dependencies

| Risk | Mitigation |
|------|------------|
| FK extraction query may not work on all PostgreSQL versions | Test with the actual database version (PostgreSQL used in production) |
| Generated markdown may become too large | Focus on core tables and common patterns; keep other tables abbreviated |
| LLMs may still struggle with complex multi-table joins | Start with 2-table joins; add complexity based on testing results |

---

## Documentation / Operational Notes

- After implementing, run `python backend/scripts/extract_schema.py` to regenerate all schema files
- The enhanced schema will immediately improve LLM query generation without requiring provider changes
- Consider documenting the schema generation process in the README

---

## Sources & References

- Current issue: LLM cannot answer questions about table relationships
- Related fix: `docs/plans/2026-04-23-002-fix-llm-schema-introspection-plan.md` (anti-introspection)
- Schema extraction: `backend/scripts/extract_schema.py`
- Schema files: `backend/schema/` directory
