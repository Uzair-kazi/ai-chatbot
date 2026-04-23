"""Tests for SQL query validation service."""

import pytest
from app.services.query_service import QueryValidator, QueryValidationError


@pytest.fixture
def validator():
    """Create a query validator instance for testing."""
    return QueryValidator()


# Happy Path Tests

def test_valid_simple_select(validator):
    """Happy path: Valid SELECT query on known table passes validation."""
    query = "SELECT * FROM tanks"
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_with_where(validator):
    """Happy path: SELECT with WHERE clause passes validation."""
    query = "SELECT id, name, capacity FROM tanks WHERE capacity > 1000"
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_with_join(validator):
    """Happy path: SELECT with JOIN passes validation."""
    query = """
        SELECT t.name, tr.reading_value, tr.reading_date
        FROM tanks t
        JOIN tank_readings tr ON t.id = tr.tank_id
        WHERE tr.reading_date > '2024-01-01'
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_with_order_by(validator):
    """Happy path: SELECT with ORDER BY passes validation."""
    query = "SELECT * FROM tanks ORDER BY capacity DESC"
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_with_group_by(validator):
    """Happy path: SELECT with GROUP BY and aggregate functions passes validation."""
    query = """
        SELECT tank_id, COUNT(*) as reading_count, AVG(reading_value) as avg_value
        FROM tank_readings
        GROUP BY tank_id
        HAVING COUNT(*) > 10
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_multiple_tables(validator):
    """Happy path: SELECT from multiple known tables passes validation."""
    query = """
        SELECT t.name, l.location_name, tt.type_name
        FROM tanks t
        JOIN locations l ON t.location_id = l.id
        JOIN tank_types tt ON t.type_id = tt.id
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


# Error Path Tests - Non-SELECT Queries

def test_insert_query_rejected(validator):
    """Error path: INSERT query is rejected."""
    query = "INSERT INTO tanks (name, capacity) VALUES ('Tank X', 5000)"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()
    assert "insert" in error.lower()


def test_update_query_rejected(validator):
    """Error path: UPDATE query is rejected."""
    query = "UPDATE tanks SET capacity = 6000 WHERE id = 1"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()
    assert "update" in error.lower()


def test_delete_query_rejected(validator):
    """Error path: DELETE query is rejected."""
    query = "DELETE FROM tanks WHERE id = 1"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()
    assert "delete" in error.lower()


def test_drop_table_rejected(validator):
    """Error path: DROP TABLE query is rejected."""
    query = "DROP TABLE tanks"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()


def test_alter_table_rejected(validator):
    """Error path: ALTER TABLE query is rejected."""
    query = "ALTER TABLE tanks ADD COLUMN new_field VARCHAR(100)"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()


def test_create_table_rejected(validator):
    """Error path: CREATE TABLE query is rejected."""
    query = "CREATE TABLE new_table (id INT PRIMARY KEY)"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()


def test_truncate_rejected(validator):
    """Error path: TRUNCATE query is rejected."""
    query = "TRUNCATE TABLE tanks"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()


# Error Path Tests - Dangerous Patterns

def test_information_schema_access_rejected(validator):
    """Error path: Query accessing information_schema is rejected."""
    query = "SELECT * FROM information_schema.tables"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "system tables" in error.lower() or "information_schema" in error.lower()


def test_pg_catalog_access_rejected(validator):
    """Error path: Query accessing pg_catalog is rejected."""
    query = "SELECT * FROM pg_catalog.pg_tables"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "system tables" in error.lower() or "pg_catalog" in error.lower()


def test_pg_system_table_rejected(validator):
    """Error path: Query accessing pg_ system tables is rejected."""
    query = "SELECT * FROM pg_stat_activity"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "system tables" in error.lower() or "pg_" in error.lower()


def test_version_function_rejected(validator):
    """Error path: Query using version() function is rejected."""
    query = "SELECT version()"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "system" in error.lower()


# Error Path Tests - Unknown Tables

def test_unknown_table_rejected(validator):
    """Edge case: SELECT on non-existent table fails with clear error message."""
    query = "SELECT * FROM unknown_table"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "unknown table" in error.lower()
    assert "unknown_table" in error.lower()


def test_multiple_unknown_tables_rejected(validator):
    """Edge case: SELECT with multiple unknown tables shows all unknown tables."""
    query = "SELECT * FROM unknown1 JOIN unknown2 ON unknown1.id = unknown2.id"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "unknown table" in error.lower()


def test_mixed_known_unknown_tables_rejected(validator):
    """Edge case: SELECT with mix of known and unknown tables is rejected."""
    query = "SELECT * FROM tanks JOIN unknown_table ON tanks.id = unknown_table.tank_id"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "unknown table" in error.lower()
    assert "unknown_table" in error.lower()


# Edge Case Tests

def test_empty_query_rejected(validator):
    """Edge case: Empty query string returns validation error."""
    query = ""
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "empty" in error.lower()


def test_whitespace_only_query_rejected(validator):
    """Edge case: Whitespace-only query returns validation error."""
    query = "   \n\t  "
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "empty" in error.lower()


def test_malformed_sql_rejected(validator):
    """Edge case: Malformed SQL returns parse error with helpful message."""
    query = "SELECT * FROM WHERE"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert error is not None


def test_multiple_statements_rejected(validator):
    """Edge case: Multiple SQL statements are rejected."""
    query = "SELECT * FROM tanks; SELECT * FROM tank_readings;"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "single" in error.lower() or "multiple" in error.lower()


def test_case_insensitive_validation(validator):
    """Edge case: Validation works regardless of SQL keyword case."""
    queries = [
        "select * from tanks",
        "SELECT * FROM tanks",
        "SeLeCt * FrOm tanks"
    ]
    
    for query in queries:
        is_valid, error = validator.validate(query)
        assert is_valid is True, f"Query failed: {query}"
        assert error is None


def test_query_with_comments(validator):
    """Edge case: Query with SQL comments is handled correctly."""
    query = """
        -- Get all tanks
        SELECT * FROM tanks
        WHERE capacity > 1000  -- Only large tanks
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_query_with_subquery(validator):
    """Happy path: SELECT with subquery passes validation."""
    query = """
        SELECT * FROM tanks
        WHERE id IN (SELECT tank_id FROM tank_readings WHERE reading_value > 100)
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_allowed_tables_list(validator):
    """Verify the list of allowed tables is correct."""
    expected_tables = {
        "tanks",
        "tank_readings",
        "tank_types",
        "locations",
        "alerts",
        "maintenance_logs"
    }
    
    assert validator.ALLOWED_TABLES == expected_tables
