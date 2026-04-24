-- Create chatbot_app database user with permissions for session tables
-- Run this script as PostgreSQL superuser

-- Create user (skip if already exists)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_user WHERE usename = 'chatbot_app') THEN
        CREATE USER chatbot_app WITH PASSWORD '123456';
        RAISE NOTICE 'User chatbot_app created';
    ELSE
        RAISE NOTICE 'User chatbot_app already exists';
    END IF;
END
$$;

-- Grant connection to database
GRANT CONNECT ON DATABASE croyance TO chatbot_app;

-- Grant permissions on session tables
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE chat_sessions TO chatbot_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE chat_messages TO chatbot_app;

-- Grant sequence permissions for auto-incrementing message IDs
GRANT USAGE, SELECT ON SEQUENCE chat_messages_id_seq TO chatbot_app;

-- Verify permissions (run these queries to check)
-- SELECT grantee, table_name, privilege_type 
-- FROM information_schema.role_table_grants 
-- WHERE grantee = 'chatbot_app' 
-- ORDER BY table_name, privilege_type;

-- Verify user cannot access tank data tables (should return permission denied)
-- SET ROLE chatbot_app;
-- SELECT * FROM tanks LIMIT 1;  -- Should fail with permission denied
-- RESET ROLE;

-- IMPORTANT: Replace 'your_secure_password_here' with a strong password
-- IMPORTANT: Replace 'your_database_name' with your actual database name
