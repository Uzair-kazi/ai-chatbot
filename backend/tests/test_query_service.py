"""Tests for SQL query validation service."""

import pytest
import logging
from unittest.mock import Mock, patch, MagicMock
import psycopg
from app.services.query_service import QueryValidator, QueryValidationError


@pytest.fixture
def validator():
    """Create a query validator instance for testing."""
    return QueryValidator()


# Happy Path Tests

def test_valid_simple_select(validator):
    """Happy path: Valid SELECT query on known table passes validation."""
    query = "SELECT * FROM iso_tank"
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_with_where(validator):
    """Happy path: SELECT with WHERE clause passes validation."""
    query = "SELECT id, tankNumber FROM iso_tank WHERE id > 1000"
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_with_join(validator):
    """Happy path: SELECT with JOIN passes validation."""
    query = """
        SELECT it.tankNumber, vi.id, vi."createdAt"
        FROM iso_tank it
        JOIN vehicle_in vi ON it.vehicleInId = vi.id
        WHERE vi."createdAt" > '2024-01-01'
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_with_order_by(validator):
    """Happy path: SELECT with ORDER BY passes validation."""
    query = "SELECT * FROM iso_tank ORDER BY id DESC"
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_with_group_by(validator):
    """Happy path: SELECT with GROUP BY and aggregate functions passes validation."""
    query = """
        SELECT isoTankStatus, COUNT(*) as tank_count
        FROM iso_tank
        GROUP BY isoTankStatus
        HAVING COUNT(*) > 10
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_valid_select_multiple_tables(validator):
    """Happy path: SELECT from multiple known tables passes validation."""
    query = """
        SELECT it.tankNumber, c.name, a.name
        FROM iso_tank it
        JOIN clients c ON it.id = c.id
        JOIN areas a ON it.id = a.id
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


# Error Path Tests - Non-SELECT Queries

def test_insert_query_rejected(validator):
    """Error path: INSERT query is rejected."""
    query = "INSERT INTO iso_tank (tankNumber) VALUES ('Tank X')"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()
    assert "insert" in error.lower()


def test_update_query_rejected(validator):
    """Error path: UPDATE query is rejected."""
    query = "UPDATE iso_tank SET tankNumber = 'Tank Y' WHERE id = 1"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()
    assert "update" in error.lower()


def test_delete_query_rejected(validator):
    """Error path: DELETE query is rejected."""
    query = "DELETE FROM iso_tank WHERE id = 1"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()
    assert "delete" in error.lower()


def test_drop_table_rejected(validator):
    """Error path: DROP TABLE query is rejected."""
    query = "DROP TABLE iso_tank"
    is_valid, error = validator.validate(query)
    
    assert is_valid is False
    assert "only" in error.lower() and "select" in error.lower()


def test_alter_table_rejected(validator):
    """Error path: ALTER TABLE query is rejected."""
    query = "ALTER TABLE iso_tank ADD COLUMN new_field VARCHAR(100)"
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
    query = "TRUNCATE TABLE iso_tank"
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
    query = "SELECT * FROM iso_tank JOIN unknown_table ON iso_tank.id = unknown_table.tank_id"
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
        "select * from iso_tank",
        "SELECT * FROM iso_tank",
        "SeLeCt * FrOm iso_tank"
    ]
    
    for query in queries:
        is_valid, error = validator.validate(query)
        assert is_valid is True, f"Query failed: {query}"
        assert error is None


def test_query_with_comments(validator):
    """Edge case: Query with SQL comments is handled correctly."""
    query = """
        -- Get all tanks
        SELECT * FROM iso_tank
        WHERE id > 1000  -- Only tanks with high IDs
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_query_with_subquery(validator):
    """Happy path: SELECT with subquery passes validation."""
    query = """
        SELECT * FROM iso_tank
        WHERE id IN (SELECT vehicleInId FROM vehicle_in WHERE id > 100)
    """
    is_valid, error = validator.validate(query)
    
    assert is_valid is True
    assert error is None


def test_allowed_tables_list(validator):
    """Verify the list of allowed tables includes real database tables."""
    # Check that some key tables from the extracted schema are present
    expected_tables = {
        "iso_tank",
        "service_tank", 
        "suraksha_certificate",
        "vehicle_in",
        "vehicle_out",
        "clients",
        "areas"
    }
    
    # All expected tables should be in the allowed list
    assert expected_tables.issubset(validator.ALLOWED_TABLES)
    # Should have many more tables (71 total)
    assert len(validator.ALLOWED_TABLES) >= 50


# Query Execution Tests

from unittest.mock import Mock, patch, MagicMock
from app.services.query_service import QueryService, QueryExecutionError


@pytest.fixture
def mock_settings(monkeypatch):
    """Mock settings for testing."""
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/testdb")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "test-key")


@pytest.fixture
def query_service(mock_settings):
    """Create a query service instance for testing."""
    return QueryService()


def test_execute_query_returns_results(query_service):
    """Happy path: Query returns results as list of dictionaries with correct column names."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        mock_db.execute_query.return_value = [
            {"id": "1", "tankNumber": "Tank A", "isoTankStatus": "ACTIVE"},
            {"id": "2", "tankNumber": "Tank B", "isoTankStatus": "INACTIVE"}
        ]
        mock_get_db.return_value = mock_db
        
        # Recreate service with mocked db
        service = QueryService()
        result = service.execute_query("SELECT * FROM iso_tank")
        
        assert result["success"] is True
        assert len(result["data"]) == 2
        assert result["data"][0]["tankNumber"] == "Tank A"
        assert result["data"][1]["tankNumber"] == "Tank B"
        assert result["row_count"] == 2
        assert result["truncated"] is False
        assert "executed_at" in result


def test_execute_query_returns_empty_list(query_service):
    """Happy path: Query with no results returns empty list."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        mock_db.execute_query.return_value = []
        mock_get_db.return_value = mock_db
        
        service = QueryService()
        result = service.execute_query("SELECT * FROM iso_tank WHERE id = '999'")
        
        assert result["success"] is True
        assert result["data"] == []
        assert result["row_count"] == 0
        assert result["truncated"] is False


def test_execute_query_truncates_large_results(query_service):
    """Edge case: Query returning large result set is truncated with warning."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        # Create 150 rows (exceeds default max of 100)
        large_result = [{"id": str(i), "tankNumber": f"Tank {i}"} for i in range(150)]
        mock_db.execute_query.return_value = large_result
        mock_get_db.return_value = mock_db
        
        service = QueryService()
        result = service.execute_query("SELECT * FROM iso_tank")
        
        assert result["success"] is True
        assert len(result["data"]) == 100  # Truncated to max_result_rows
        assert result["row_count"] == 150  # Original count
        assert result["truncated"] is True


def test_execute_query_validation_failure(query_service):
    """Error path: Invalid query returns validation error."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        mock_get_db.return_value = mock_db
        
        service = QueryService()
        result = service.execute_query("INSERT INTO iso_tank VALUES (1, 'Tank X')")
        
        assert result["success"] is False
        assert "error" in result
        assert "only" in result["error"].lower() and "select" in result["error"].lower()
        assert "data" not in result


def test_execute_query_syntax_error(query_service):
    """Error path: Query with syntax error returns clear error message."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        # Use a valid query structure that will pass validation but fail at execution
        mock_db.execute_query.side_effect = psycopg.errors.SyntaxError("syntax error at or near 'SELCT'")
        mock_get_db.return_value = mock_db
        
        service = QueryService()
        # This query passes validation (valid SELECT on known table) but will fail at execution
        result = service.execute_query("SELECT * FROM iso_tank")
        
        assert result["success"] is False
        assert "syntax error" in result["error"].lower()


def test_execute_query_database_error(query_service):
    """Error path: Database error during execution is handled gracefully."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        mock_db.execute_query.side_effect = psycopg.DatabaseError("column 'invalid_column' does not exist")
        mock_get_db.return_value = mock_db
        
        service = QueryService()
        result = service.execute_query("SELECT invalid_column FROM iso_tank")
        
        assert result["success"] is False
        assert "database error" in result["error"].lower()


def test_execute_query_connection_failure(query_service):
    """Error path: Database connection failure is handled gracefully."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        mock_db.execute_query.side_effect = ConnectionError("Failed to connect to database")
        mock_get_db.return_value = mock_db
        
        service = QueryService()
        result = service.execute_query("SELECT * FROM iso_tank")
        
        assert result["success"] is False
        assert "failed to connect" in result["error"].lower()


def test_execute_query_logs_execution(query_service, caplog):
    """Integration: Query execution is logged."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        mock_db.execute_query.return_value = [{"id": "1", "tankNumber": "Tank A"}]
        mock_get_db.return_value = mock_db
        
        service = QueryService()
        with caplog.at_level(logging.INFO):
            result = service.execute_query("SELECT * FROM iso_tank")
        
        assert result["success"] is True
        # Check that query was logged
        assert any("Query execution requested" in record.message for record in caplog.records)
        assert any("Query executed successfully" in record.message for record in caplog.records)


def test_execute_query_empty_string(query_service):
    """Edge case: Empty query string returns validation error."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        mock_get_db.return_value = mock_db
        
        service = QueryService()
        result = service.execute_query("")
        
        assert result["success"] is False
        assert "empty" in result["error"].lower()


def test_execute_query_unknown_table(query_service):
    """Edge case: Query on unknown table returns validation error."""
    with patch('app.services.query_service.get_db') as mock_get_db:
        mock_db = MagicMock()
        mock_get_db.return_value = mock_db
        
        service = QueryService()
        result = service.execute_query("SELECT * FROM unknown_table")
        
        assert result["success"] is False
        assert "unknown table" in result["error"].lower()
