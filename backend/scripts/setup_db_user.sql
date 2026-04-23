-- Create read-only user for the tank management assistant
-- Run this script as a PostgreSQL superuser

-- Create the user (change password as needed)
CREATE USER chatbot_readonly WITH PASSWORD 'your_secure_password_here';

-- Grant USAGE on the public schema
GRANT USAGE ON SCHEMA public TO chatbot_readonly;

-- Grant SELECT on all existing tables in public schema
GRANT SELECT ON ALL TABLES IN SCHEMA public TO chatbot_readonly;

-- Grant SELECT on all future tables in public schema
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO chatbot_readonly;

-- Verify permissions (optional - run as superuser to check)
-- SELECT grantee, privilege_type 
-- FROM information_schema.role_table_grants 
-- WHERE grantee = 'chatbot_readonly';

-- Test the user (optional - connect as chatbot_readonly and try)
-- SELECT * FROM vehicle_in LIMIT 1;
