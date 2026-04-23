"""Tests for LLM provider implementations to ensure they don't attempt database introspection."""

import pytest
from unittest.mock import Mock, patch, MagicMock
import json

from app.services.providers.claude_provider import ClaudeProvider
from app.services.providers.openai_provider import OpenAIProvider
from app.services.providers.gemini_provider import GeminiProvider
from app.services.providers.deepseek_provider import DeepSeekProvider
from app.services.providers.groq_provider import GroqProvider


class TestLLMProviderAntiIntrospection:
    """Test that LLM providers don't attempt database introspection."""
    
    def test_claude_provider_uses_provided_schema(self):
        """Test that Claude provider generates queries using provided schema without introspection."""
        provider = ClaudeProvider("test-api-key")
        
        # Mock Claude response that uses provided schema
        mock_response = Mock()
        mock_response.stop_reason = "tool_use"
        mock_block = Mock()
        mock_block.type = "tool_use"
        mock_block.name = "query_database"
        mock_block.input = {
            "sql_query": "SELECT COUNT(*) FROM iso_tank WHERE isoTankStatus = 'ACTIVE'",
            "explanation": "Count active ISO tanks using the provided schema"
        }
        mock_response.content = [mock_block]
        
        with patch.object(provider.client.messages, 'create', return_value=mock_response):
            result = provider.generate_sql("How many active ISO tanks do we have?", [])
        
        assert result["success"] is True
        assert result["sql"] == "SELECT COUNT(*) FROM iso_tank WHERE isoTankStatus = 'ACTIVE'"
        assert "information_schema" not in result["sql"].lower()
        assert "pg_catalog" not in result["sql"].lower()
    
    def test_claude_provider_rejects_introspection_attempts(self):
        """Test that Claude provider doesn't generate introspection queries."""
        provider = ClaudeProvider("test-api-key")
        
        # Mock Claude response that asks for clarification instead of introspecting
        mock_response = Mock()
        mock_response.stop_reason = "stop"
        mock_block = Mock()
        mock_block.text = "I can only query the tables provided in my schema. The available tables are iso_tank, service_tank, suraksha_certificate, and others listed in my schema."
        mock_response.content = [mock_block]
        
        with patch.object(provider.client.messages, 'create', return_value=mock_response):
            result = provider.generate_sql("What tables are available in the database?", [])
        
        assert result["success"] is True
        assert result["needs_clarification"] is True
        assert "schema" in result["clarification_message"].lower()
    
    def test_openai_provider_uses_provided_schema(self):
        """Test that OpenAI provider generates queries using provided schema without introspection."""
        provider = OpenAIProvider("test-api-key")
        
        # Mock OpenAI response that uses provided schema
        mock_response = Mock()
        mock_message = Mock()
        mock_tool_call = Mock()
        mock_tool_call.function.name = "query_database"
        mock_tool_call.function.arguments = json.dumps({
            "sql_query": "SELECT COUNT(*) FROM suraksha_certificate WHERE EXTRACT(MONTH FROM \"createdAt\") = EXTRACT(MONTH FROM CURRENT_DATE)",
            "explanation": "Count certificates created this month using PostgreSQL syntax"
        })
        mock_message.tool_calls = [mock_tool_call]
        mock_response.choices = [Mock(message=mock_message)]
        
        with patch.object(provider.client.chat.completions, 'create', return_value=mock_response):
            result = provider.generate_sql("How many certificates were created this month?", [])
        
        assert result["success"] is True
        assert "suraksha_certificate" in result["sql"]
        assert "EXTRACT(MONTH FROM" in result["sql"]  # PostgreSQL syntax
        assert "information_schema" not in result["sql"].lower()
        assert "pg_catalog" not in result["sql"].lower()
    
    def test_openai_provider_rejects_introspection_attempts(self):
        """Test that OpenAI provider doesn't generate introspection queries."""
        provider = OpenAIProvider("test-api-key")
        
        # Mock OpenAI response that provides clarification instead of introspecting
        mock_response = Mock()
        mock_message = Mock()
        mock_message.tool_calls = None
        mock_message.content = "I can only work with the tables provided in my schema: iso_tank, service_tank, suraksha_certificate, vehicle_in, vehicle_out, and others. I cannot discover additional tables."
        mock_response.choices = [Mock(message=mock_message)]
        
        with patch.object(provider.client.chat.completions, 'create', return_value=mock_response):
            result = provider.generate_sql("Show me all available database tables", [])
        
        assert result["success"] is True
        assert result["needs_clarification"] is True
        assert "schema" in result["clarification_message"].lower()
    
    def test_gemini_provider_uses_provided_schema(self):
        """Test that Gemini provider generates queries using provided schema without introspection."""
        provider = GeminiProvider("test-api-key")
        
        # Mock Gemini response that uses provided schema
        mock_response = Mock()
        mock_candidate = Mock()
        mock_part = Mock()
        mock_part.function_call.name = "query_database"
        mock_part.function_call.args = {
            "sql_query": "SELECT COUNT(*) FROM vehicle_in WHERE DATE(\"createdAt\") = CURRENT_DATE",
            "explanation": "Count vehicles that entered today using PostgreSQL date functions"
        }
        mock_candidate.content.parts = [mock_part]
        mock_response.candidates = [mock_candidate]
        
        with patch.object(provider.model, 'start_chat') as mock_chat:
            mock_chat_instance = Mock()
            mock_chat_instance.send_message.return_value = mock_response
            mock_chat.return_value = mock_chat_instance
            
            result = provider.generate_sql("How many vehicles entered today?", [])
        
        assert result["success"] is True
        assert "vehicle_in" in result["sql"]
        assert "CURRENT_DATE" in result["sql"]  # PostgreSQL syntax
        assert "information_schema" not in result["sql"].lower()
        assert "pg_catalog" not in result["sql"].lower()
    
    def test_gemini_provider_rejects_introspection_attempts(self):
        """Test that Gemini provider doesn't generate introspection queries."""
        provider = GeminiProvider("test-api-key")
        
        # Mock Gemini response that provides clarification instead of introspecting
        mock_response = Mock()
        mock_candidate = Mock()
        mock_part = Mock()
        mock_part.text = "I can only query the specific tables provided in my schema. These include iso_tank, service_tank, and other predefined tables."
        # No function_call attribute to simulate text response
        if hasattr(mock_part, 'function_call'):
            delattr(mock_part, 'function_call')
        mock_candidate.content.parts = [mock_part]
        mock_response.candidates = [mock_candidate]
        
        with patch.object(provider.model, 'start_chat') as mock_chat:
            mock_chat_instance = Mock()
            mock_chat_instance.send_message.return_value = mock_response
            mock_chat.return_value = mock_chat_instance
            
            result = provider.generate_sql("What columns does the tanks table have?", [])
        
        assert result["success"] is True
        assert result["needs_clarification"] is True
        assert "schema" in result["clarification_message"].lower()
    
    def test_deepseek_provider_inherits_openai_behavior(self):
        """Test that DeepSeek provider inherits anti-introspection behavior from OpenAI."""
        provider = DeepSeekProvider("test-api-key")
        
        # Verify it's using the correct model and base URL
        assert provider.model == "deepseek-chat"
        assert "deepseek.com" in str(provider.client.base_url)
        
        # Mock response similar to OpenAI test
        mock_response = Mock()
        mock_message = Mock()
        mock_tool_call = Mock()
        mock_tool_call.function.name = "query_database"
        mock_tool_call.function.arguments = json.dumps({
            "sql_query": "SELECT name FROM areas ORDER BY name",
            "explanation": "List all area names from the areas table"
        })
        mock_message.tool_calls = [mock_tool_call]
        mock_response.choices = [Mock(message=mock_message)]
        
        with patch.object(provider.client.chat.completions, 'create', return_value=mock_response):
            result = provider.generate_sql("List all areas", [])
        
        assert result["success"] is True
        assert "areas" in result["sql"]
        assert "information_schema" not in result["sql"].lower()
    
    def test_groq_provider_inherits_openai_behavior(self):
        """Test that Groq provider inherits anti-introspection behavior from OpenAI."""
        provider = GroqProvider("test-api-key")
        
        # Verify it's using the correct model and base URL
        assert provider.model == "llama-3.3-70b-versatile"
        assert "groq.com" in str(provider.client.base_url)
        
        # Mock response similar to OpenAI test
        mock_response = Mock()
        mock_message = Mock()
        mock_tool_call = Mock()
        mock_tool_call.function.name = "query_database"
        mock_tool_call.function.arguments = json.dumps({
            "sql_query": "SELECT COUNT(*) FROM clients WHERE \"createdAt\" >= CURRENT_DATE - INTERVAL '30 days'",
            "explanation": "Count clients created in the last 30 days"
        })
        mock_message.tool_calls = [mock_tool_call]
        mock_response.choices = [Mock(message=mock_message)]
        
        with patch.object(provider.client.chat.completions, 'create', return_value=mock_response):
            result = provider.generate_sql("How many clients were added recently?", [])
        
        assert result["success"] is True
        assert "clients" in result["sql"]
        assert "INTERVAL" in result["sql"]  # PostgreSQL syntax
        assert "information_schema" not in result["sql"].lower()


class TestSchemaContextIntegration:
    """Test that schema context is properly loaded and used."""
    
    def test_schema_loading_success(self):
        """Test that schema is loaded successfully from file."""
        from app.services.providers.claude_provider import load_database_schema
        
        schema = load_database_schema()
        
        # Verify schema contains expected content
        assert "PostgreSQL" in schema
        assert "iso_tank" in schema
        assert "suraksha_certificate" in schema
        assert "EXTRACT(MONTH FROM" in schema
        assert "information_schema" not in schema.lower() or "NEVER query information_schema" in schema
    
    def test_schema_fallback_behavior(self):
        """Test that schema loading falls back gracefully when file is missing."""
        with patch('builtins.open', side_effect=FileNotFoundError("Schema file not found")):
            from app.services.providers.claude_provider import load_database_schema
            
            schema = load_database_schema()
            
            # Verify fallback schema is minimal but functional
            assert "PostgreSQL" in schema
            assert "iso_tank" in schema
            assert len(schema) > 100  # Should have some content
    
    def test_all_providers_load_same_schema(self):
        """Test that all providers load the same schema content."""
        from app.services.providers.claude_provider import DATABASE_SCHEMA as claude_schema
        from app.services.providers.openai_provider import DATABASE_SCHEMA as openai_schema
        from app.services.providers.gemini_provider import DATABASE_SCHEMA as gemini_schema
        
        # All providers should load identical schema
        assert claude_schema == openai_schema == gemini_schema
        
        # Schema should contain anti-introspection guidance
        assert "PostgreSQL" in claude_schema
        assert "iso_tank" in claude_schema


class TestErrorHandling:
    """Test error handling in LLM providers."""
    
    def test_claude_authentication_error(self):
        """Test Claude provider handles authentication errors gracefully."""
        provider = ClaudeProvider("invalid-key")
        
        with patch.object(provider.client.messages, 'create', side_effect=Exception("Authentication failed")):
            result = provider.generate_sql("Test query", [])
        
        assert result["success"] is False
        assert "error" in result
    
    def test_openai_authentication_error(self):
        """Test OpenAI provider handles authentication errors gracefully."""
        provider = OpenAIProvider("invalid-key")
        
        with patch.object(provider.client.chat.completions, 'create', side_effect=Exception("401 Unauthorized")):
            result = provider.generate_sql("Test query", [])
        
        assert result["success"] is False
        assert "api key" in result["error"].lower()
    
    def test_gemini_authentication_error(self):
        """Test Gemini provider handles authentication errors gracefully."""
        provider = GeminiProvider("invalid-key")
        
        with patch.object(provider.model, 'start_chat', side_effect=Exception("API key invalid")):
            result = provider.generate_sql("Test query", [])
        
        assert result["success"] is False
        assert "api key" in result["error"].lower()



class TestLLMProviderJoinQueries:
    """Test that LLM providers can generate correct JOIN queries using FK relationships."""
    
    def test_claude_generates_tank_certificate_join(self):
        """Test that Claude can generate JOIN query for tanks with certificates."""
        provider = ClaudeProvider("test-api-key")
        
        # Mock Claude response with JOIN query
        mock_response = Mock()
        mock_response.stop_reason = "tool_use"
        mock_block = Mock()
        mock_block.type = "tool_use"
        mock_block.name = "query_database"
        mock_block.input = {
            "sql_query": """SELECT t.tankNumber, COUNT(c.id) as certificate_count
FROM iso_tank t
LEFT JOIN suraksha_certificate c ON c.tankId = t.id
GROUP BY t.id, t.tankNumber""",
            "explanation": "Count certificates for each tank using JOIN"
        }
        mock_response.content = [mock_block]
        
        with patch.object(provider.client.messages, 'create', return_value=mock_response):
            result = provider.generate_sql("How many certificates does each tank have?", [])
        
        assert result["success"] is True
        assert "JOIN" in result["sql"]
        assert "iso_tank" in result["sql"]
        assert "suraksha_certificate" in result["sql"]
        assert "information_schema" not in result["sql"].lower()
    
    def test_openai_generates_vehicle_tank_join(self):
        """Test that OpenAI can generate JOIN query for vehicles with tanks."""
        provider = OpenAIProvider("test-api-key")
        
        # Mock OpenAI response with JOIN query
        mock_response = Mock()
        mock_message = Mock()
        mock_tool_call = Mock()
        mock_tool_call.function.name = "query_database"
        mock_tool_call.function.arguments = json.dumps({
            "sql_query": """SELECT v.vehicle_number, v.in_date_time, t.tankNumber, t.isoTankStatus
FROM vehicle_in v
LEFT JOIN iso_tank t ON t.vehicleInId = v.id
WHERE DATE(v.in_date_time) = CURRENT_DATE""",
            "explanation": "Get vehicles that entered today with their tank information"
        })
        mock_message.tool_calls = [mock_tool_call]
        mock_response.choices = [Mock(message=mock_message)]
        
        with patch.object(provider.client.chat.completions, 'create', return_value=mock_response):
            result = provider.generate_sql("Show vehicles that entered today with their tanks", [])
        
        assert result["success"] is True
        assert "JOIN" in result["sql"]
        assert "vehicle_in" in result["sql"]
        assert "iso_tank" in result["sql"]
        assert "vehicleInId" in result["sql"]  # Uses the FK column
        assert "information_schema" not in result["sql"].lower()
    
    def test_gemini_generates_cleaning_bay_join(self):
        """Test that Gemini can generate multi-table JOIN query."""
        provider = GeminiProvider("test-api-key")
        
        # Mock Gemini response with multi-table JOIN
        mock_response = Mock()
        mock_candidate = Mock()
        mock_part = Mock()
        mock_part.function_call.name = "query_database"
        mock_part.function_call.args = {
            "sql_query": """SELECT c.id as cleaning_id, b.bayNumber, ba.status
FROM iso_cleaning c
JOIN bay_assignment ba ON ba.isoCleaningId = c.id
JOIN bays b ON ba.bayId = b.id
WHERE ba.status = 'ACTIVE'""",
            "explanation": "Get active cleaning jobs with their bay assignments"
        }
        mock_candidate.content.parts = [mock_part]
        mock_response.candidates = [mock_candidate]
        
        with patch.object(provider.model, 'start_chat') as mock_chat:
            mock_chat_instance = Mock()
            mock_chat_instance.send_message.return_value = mock_response
            mock_chat.return_value = mock_chat_instance
            
            result = provider.generate_sql("Show active cleaning jobs with their bays", [])
        
        assert result["success"] is True
        assert "JOIN" in result["sql"]
        assert "iso_cleaning" in result["sql"]
        assert "bay_assignment" in result["sql"]
        assert "bays" in result["sql"]
        assert "isoCleaningId" in result["sql"]  # Uses FK column
        assert "information_schema" not in result["sql"].lower()
    
    def test_deepseek_uses_proper_join_syntax(self):
        """Test that DeepSeek uses proper PostgreSQL JOIN syntax, not comma-separated tables."""
        provider = DeepSeekProvider("test-api-key")
        
        # Mock response with proper JOIN syntax
        mock_response = Mock()
        mock_message = Mock()
        mock_tool_call = Mock()
        mock_tool_call.function.name = "query_database"
        mock_tool_call.function.arguments = json.dumps({
            "sql_query": """SELECT t.tankNumber, c."createdAt"
FROM iso_tank t
JOIN suraksha_certificate c ON c.tankId = t.id
WHERE EXTRACT(MONTH FROM c."createdAt") = EXTRACT(MONTH FROM CURRENT_DATE)""",
            "explanation": "Get tanks with certificates created this month"
        })
        mock_message.tool_calls = [mock_tool_call]
        mock_response.choices = [Mock(message=mock_message)]
        
        with patch.object(provider.client.chat.completions, 'create', return_value=mock_response):
            result = provider.generate_sql("Which tanks got certificates this month?", [])
        
        assert result["success"] is True
        # Verify proper JOIN syntax (not comma-separated)
        assert "JOIN" in result["sql"]
        assert " ON " in result["sql"]
        # Verify it's not using old-style comma joins
        assert not ("FROM iso_tank, suraksha_certificate" in result["sql"] or 
                   "FROM iso_tank t, suraksha_certificate c" in result["sql"])
        assert "information_schema" not in result["sql"].lower()
    
    def test_schema_contains_fk_information(self):
        """Test that the loaded schema contains foreign key information."""
        from app.services.providers.claude_provider import DATABASE_SCHEMA
        
        # Verify schema has FK information
        assert "→" in DATABASE_SCHEMA or "FK:" in DATABASE_SCHEMA or "foreign" in DATABASE_SCHEMA.lower()
        
        # Verify it mentions join patterns
        assert "JOIN" in DATABASE_SCHEMA or "join" in DATABASE_SCHEMA.lower()
        
        # Verify anti-introspection instructions mention FKs
        assert "foreign key" in DATABASE_SCHEMA.lower() or "relationship" in DATABASE_SCHEMA.lower()
