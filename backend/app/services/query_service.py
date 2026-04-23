"""SQL query validation and execution service."""

import sqlparse
from sqlparse.sql import Statement, Token
from sqlparse.tokens import Keyword, DML
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class QueryValidationError(Exception):
    """Raised when query validation fails."""
    pass


class QueryValidator:
    """Validates SQL queries for safety before execution."""
    
    # Known tables in the tank management database
    ALLOWED_TABLES = {
        "tanks",
        "tank_readings",
        "tank_types",
        "locations",
        "alerts",
        "maintenance_logs"
    }
    
    # Dangerous patterns to reject
    FORBIDDEN_PATTERNS = {
        "information_schema",
        "pg_catalog",
        "pg_",
        "current_user",
        "session_user",
        "version()"
    }
    
    def validate(self, query: str) -> tuple[bool, Optional[str]]:
        """
        Validate a SQL query for safety.
        
        Args:
            query: SQL query string to validate
            
        Returns:
            Tuple of (is_valid, error_message)
            - (True, None) if query is valid
            - (False, error_message) if query is invalid
        """
        # Check for empty query
        if not query or not query.strip():
            return False, "Query cannot be empty"
        
        try:
            # Parse the query
            parsed = sqlparse.parse(query)
            
            if not parsed:
                return False, "Failed to parse SQL query"
            
            # Check each statement (should only be one)
            if len(parsed) > 1:
                return False, "Only single SQL statements are allowed"
            
            statement = parsed[0]
            
            # Validate it's a SELECT statement
            is_valid, error = self._validate_select_only(statement)
            if not is_valid:
                return False, error
            
            # Check for dangerous patterns
            is_valid, error = self._check_dangerous_patterns(query.lower())
            if not is_valid:
                return False, error
            
            # Validate table references
            is_valid, error = self._validate_table_references(statement)
            if not is_valid:
                return False, error
            
            return True, None
            
        except Exception as e:
            logger.error(f"Query validation error: {e}")
            return False, f"Query validation failed: {str(e)}"
    
    def _validate_select_only(self, statement: Statement) -> tuple[bool, Optional[str]]:
        """Ensure query is SELECT-only."""
        # Get the first meaningful token
        first_token = statement.token_first(skip_ws=True, skip_cm=True)
        
        if not first_token:
            return False, "Empty query"
        
        # Check if it's a SELECT statement
        if first_token.ttype is DML and first_token.value.upper() == 'SELECT':
            return True, None
        
        # Check for other DML operations
        forbidden_operations = ['INSERT', 'UPDATE', 'DELETE', 'DROP', 'ALTER', 
                               'CREATE', 'TRUNCATE', 'GRANT', 'REVOKE']
        
        if first_token.ttype is Keyword or first_token.ttype is DML:
            if first_token.value.upper() in forbidden_operations:
                return False, f"Only SELECT queries are allowed. {first_token.value.upper()} is not permitted"
        
        return False, "Only SELECT queries are allowed"
    
    def _check_dangerous_patterns(self, query_lower: str) -> tuple[bool, Optional[str]]:
        """Check for dangerous patterns in the query."""
        for pattern in self.FORBIDDEN_PATTERNS:
            if pattern in query_lower:
                return False, f"Access to system tables/functions is not allowed (found: {pattern})"
        
        return True, None
    
    def _validate_table_references(self, statement: Statement) -> tuple[bool, Optional[str]]:
        """Validate that all referenced tables exist in the known schema."""
        # Extract table names from the query
        tables = self._extract_table_names(statement)
        
        if not tables:
            return False, "No valid table references found in query"
        
        # Check if all tables are in the allowed list
        unknown_tables = tables - self.ALLOWED_TABLES
        
        if unknown_tables:
            return False, f"Unknown table(s): {', '.join(sorted(unknown_tables))}. Allowed tables: {', '.join(sorted(self.ALLOWED_TABLES))}"
        
        return True, None
    
    def _extract_table_names(self, statement: Statement) -> set[str]:
        """Extract table names from a SQL statement."""
        tables = set()
        from_seen = False
        join_seen = False
        
        for token in statement.tokens:
            # Skip whitespace and comments
            if token.is_whitespace or token.ttype in (sqlparse.tokens.Comment.Single, sqlparse.tokens.Comment.Multiline):
                continue
            
            # Look for FROM or JOIN keywords
            if token.ttype is Keyword:
                token_upper = token.value.upper()
                if token_upper == 'FROM':
                    from_seen = True
                    join_seen = False
                    continue
                elif 'JOIN' in token_upper:
                    join_seen = True
                    from_seen = False
                    continue
                elif token_upper in ('WHERE', 'ORDER', 'GROUP', 'HAVING', 'LIMIT', 'OFFSET'):
                    from_seen = False
                    join_seen = False
                    continue
            
            # After FROM/JOIN, look for identifiers
            if from_seen or join_seen:
                # Handle identifier lists and single identifiers
                if hasattr(token, 'get_real_name'):
                    name = token.get_real_name()
                    if name:
                        tables.add(name.lower())
                        from_seen = False
                        join_seen = False
                elif not token.is_whitespace and token.ttype not in (sqlparse.tokens.Punctuation,):
                    # Try to extract identifier from token value
                    value = str(token).strip().strip(',').strip()
                    if value and value.upper() not in ('AS', 'ON', 'USING', 'BY', 'DESC', 'ASC'):
                        # Remove alias if present (e.g., "tanks t" -> "tanks")
                        parts = value.split()
                        if parts:
                            table_name = parts[0].strip('`"[]').lower()
                            if table_name and table_name.upper() not in ('INNER', 'LEFT', 'RIGHT', 'OUTER', 'CROSS', 'FULL'):
                                tables.add(table_name)
                                from_seen = False
                                join_seen = False
        
        return tables


def get_query_validator() -> QueryValidator:
    """Get or create the global query validator instance."""
    return QueryValidator()
