#!/usr/bin/env python3
"""Test database connection and diagnose issues."""

import sys
import os

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_connection():
    """Test database connection and diagnose issues."""
    print("=" * 60)
    print("DATABASE CONNECTION DIAGNOSTICS")
    print("=" * 60)
    print()
    
    # Step 1: Check if .env file exists
    print("1. Checking .env file...")
    env_path = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_path):
        print("   ✓ .env file exists")
    else:
        print("   ✗ .env file NOT found")
        print("   Fix: cp .env.example .env")
        return False
    
    # Step 2: Load configuration
    print()
    print("2. Loading configuration...")
    try:
        from app.core.config import get_settings
        settings = get_settings()
        print("   ✓ Configuration loaded successfully")
        
        # Show database URL (hide password)
        db_url = settings.database_url
        if '@' in db_url:
            parts = db_url.split('@')
            user_part = parts[0].split('://')[1].split(':')[0]
            host_part = parts[1]
            print(f"   Database: {user_part}@{host_part}")
        else:
            print(f"   Database URL: {db_url[:30]}...")
            
        print(f"   LLM Provider: {settings.llm_provider}")
        
    except Exception as e:
        print(f"   ✗ Configuration error: {e}")
        return False
    
    # Step 3: Test database connection
    print()
    print("3. Testing database connection...")
    try:
        from app.core.database import get_db
        db = get_db()
        
        if db.test_connection():
            print("   ✓ Database connection successful!")
        else:
            print("   ✗ Database connection failed")
            print("   Check your DATABASE_URL in .env file")
            return False
            
    except Exception as e:
        print(f"   ✗ Connection error: {e}")
        print()
        print("   Common fixes:")
        print("   - Check PostgreSQL is running: sudo systemctl status postgresql")
        print("   - Verify DATABASE_URL in .env file")
        print("   - Check user exists: psql -U postgres -c '\\du'")
        return False
    
    # Step 4: Check if tables exist
    print()
    print("4. Checking database tables...")
    try:
        # Try to query tanks table
        result = db.execute_query("SELECT COUNT(*) as count FROM tanks")
        count = result[0]['count'] if result else 0
        print(f"   ✓ tanks table exists ({count} rows)")
        
    except Exception as e:
        error_msg = str(e)
        if "does not exist" in error_msg:
            print("   ✗ tanks table does NOT exist")
            print()
            print("   You need to create the database schema.")
            print("   See README.md 'Setup Instructions' section.")
            return False
        else:
            print(f"   ✗ Error querying tanks table: {e}")
            return False
    
    # Step 5: Check other tables
    print()
    print("5. Checking other tables...")
    tables = ['tank_readings', 'tank_types', 'locations', 'alerts', 'maintenance_logs']
    missing_tables = []
    
    for table in tables:
        try:
            db.execute_query(f"SELECT 1 FROM {table} LIMIT 1")
            print(f"   ✓ {table} exists")
        except Exception as e:
            if "does not exist" in str(e):
                print(f"   ✗ {table} does NOT exist")
                missing_tables.append(table)
            else:
                print(f"   ? {table} - error: {str(e)[:50]}")
    
    # Summary
    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    if missing_tables:
        print(f"✗ Missing tables: {', '.join(missing_tables)}")
        print()
        print("Next steps:")
        print("1. Create the missing tables using the schema")
        print("2. Grant SELECT permissions to chatbot_readonly user")
        return False
    else:
        print("✓ All checks passed! Database is ready.")
        print()
        print("You can now start the API server:")
        print("  uvicorn app.main:app --reload")
        return True

if __name__ == "__main__":
    try:
        success = test_connection()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
