"""Test script to verify both database connections are working."""

import sys
from app.core.database import get_db, get_app_db
from app.core.config import get_settings

def test_readonly_connection():
    """Test readonly connection (chatbot_readonly user)."""
    print("\n=== Testing Readonly Connection (chatbot_readonly) ===")
    try:
        db = get_db()
        
        # Test connection
        if db.test_connection():
            print("✅ Connection successful")
        else:
            print("❌ Connection failed")
            return False
        
        # Try to read from iso_tank table (one of the tank tables)
        with db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) as count FROM iso_tank")
                result = cur.fetchone()
                print(f"✅ Can read from iso_tank table: {result['count']} tanks found")
        
        # Verify cannot write to iso_tank table
        try:
            with db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("INSERT INTO iso_tank (id, tank_no) VALUES ('test-id', 'test-tank')")
                    conn.commit()
            print("❌ ERROR: Should not be able to write to iso_tank table!")
            return False
        except Exception as e:
            if "permission denied" in str(e).lower():
                print("✅ Correctly blocked from writing to iso_tank table")
            else:
                print(f"⚠️  Unexpected error: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def test_app_connection():
    """Test app connection (chatbot_app user)."""
    print("\n=== Testing App Connection (chatbot_app) ===")
    try:
        db = get_app_db()
        
        # Test connection
        if db.test_connection():
            print("✅ Connection successful")
        else:
            print("❌ Connection failed")
            return False
        
        # Check if session tables exist
        with db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT COUNT(*) as count 
                    FROM information_schema.tables 
                    WHERE table_name IN ('chat_sessions', 'chat_messages')
                """)
                result = cur.fetchone()
                if result['count'] == 2:
                    print("✅ Session tables exist (chat_sessions, chat_messages)")
                else:
                    print(f"❌ Session tables missing (found {result['count']}/2)")
                    return False
        
        # Test write to session tables
        import uuid
        from datetime import datetime, timezone, timedelta
        
        test_session_id = str(uuid.uuid4())
        
        with db.get_connection() as conn:
            with conn.cursor() as cur:
                # Insert test session
                cur.execute("""
                    INSERT INTO chat_sessions (id, created_at, last_activity, expires_at)
                    VALUES (%s, %s, %s, %s)
                """, (
                    test_session_id,
                    datetime.now(timezone.utc),
                    datetime.now(timezone.utc),
                    datetime.now(timezone.utc) + timedelta(hours=1)
                ))
                
                # Insert test message
                cur.execute("""
                    INSERT INTO chat_messages (session_id, role, content)
                    VALUES (%s, %s, %s)
                """, (test_session_id, 'user', 'test message'))
                
                conn.commit()
                print("✅ Can write to session tables")
                
                # Read back the data
                cur.execute("SELECT COUNT(*) as count FROM chat_sessions WHERE id = %s", (test_session_id,))
                session_count = cur.fetchone()['count']
                
                cur.execute("SELECT COUNT(*) as count FROM chat_messages WHERE session_id = %s", (test_session_id,))
                message_count = cur.fetchone()['count']
                
                if session_count == 1 and message_count == 1:
                    print("✅ Can read from session tables")
                else:
                    print(f"❌ Data mismatch: sessions={session_count}, messages={message_count}")
                
                # Clean up test data
                cur.execute("DELETE FROM chat_sessions WHERE id = %s", (test_session_id,))
                conn.commit()
                print("✅ Can delete from session tables")
        
        # Verify cannot access tank tables
        try:
            with db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) FROM iso_tank")
                    result = cur.fetchone()
            print("❌ ERROR: Should not be able to read iso_tank table!")
            return False
        except Exception as e:
            if "permission denied" in str(e).lower():
                print("✅ Correctly blocked from accessing iso_tank table")
            else:
                print(f"⚠️  Unexpected error: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all connection tests."""
    print("=" * 60)
    print("Database Connection Test")
    print("=" * 60)
    
    # Load settings
    try:
        settings = get_settings()
        print(f"\n📋 Configuration:")
        print(f"   Database: {settings.database_url.split('@')[1] if '@' in settings.database_url else 'unknown'}")
        print(f"   LLM Provider: {settings.llm_provider}")
    except Exception as e:
        print(f"❌ Failed to load settings: {e}")
        return 1
    
    # Run tests
    readonly_ok = test_readonly_connection()
    app_ok = test_app_connection()
    
    # Summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    
    if readonly_ok and app_ok:
        print("✅ All tests passed! Both connections are working correctly.")
        return 0
    else:
        print("❌ Some tests failed. Check the output above.")
        if not readonly_ok:
            print("   - Readonly connection (chatbot_readonly) has issues")
        if not app_ok:
            print("   - App connection (chatbot_app) has issues")
        return 1


if __name__ == "__main__":
    sys.exit(main())
