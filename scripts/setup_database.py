"""
Automatic Database Setup Script for Knowledge Manager
Connects directly to PostgreSQL and executes schema
"""

import os
import sys
import re
from dotenv import load_dotenv

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'config', '.env'))

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Parse Supabase project ref from URL
# https://uouhocnkzepzsqdzvunn.supabase.co -> uouhocnkzepzsqdzvunn
def get_project_ref(url):
    match = re.match(r'https://([^.]+)\.supabase\.co', url)
    if match:
        return match.group(1)
    return None

def setup_database(password=None):
    """
    Setup database schema by connecting directly to PostgreSQL

    Args:
        password: PostgreSQL database password (optional, will prompt if not provided)
    """
    try:
        import psycopg2
    except ImportError:
        print("Error: psycopg2-binary not installed")
        print("Install with: pip install psycopg2-binary")
        sys.exit(1)

    if not SUPABASE_URL:
        print("Error: SUPABASE_URL not found in .env file")
        sys.exit(1)

    project_ref = get_project_ref(SUPABASE_URL)
    if not project_ref:
        print(f"Error: Could not parse project ref from URL: {SUPABASE_URL}")
        sys.exit(1)

    # Get password
    if not password:
        import getpass
        password = getpass.getpass("Enter Supabase database password: ")

    # Connection parameters
    conn_params = {
        'host': f'db.{project_ref}.supabase.co',
        'port': 5432,
        'database': 'postgres',
        'user': 'postgres',
        'password': password,
        'sslmode': 'require'
    }

    print(f"Connecting to PostgreSQL...")
    print(f"  Host: {conn_params['host']}")
    print(f"  Database: {conn_params['database']}")
    print()

    try:
        # Connect to PostgreSQL
        conn = psycopg2.connect(**conn_params)
        conn.autocommit = True
        cursor = conn.cursor()

        print("✓ Connected to database!")
        print()

        # Read schema file
        schema_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'schema.sql')
        with open(schema_path, 'r', encoding='utf-8') as f:
            schema_sql = f.read()

        print("Executing database schema...")
        print("=" * 60)

        # Execute the entire schema
        try:
            cursor.execute(schema_sql)
            print("✓ Schema executed successfully!")
        except Exception as e:
            print(f"Error executing schema: {e}")
            # Try to continue - some errors might be okay (e.g., "already exists")

        print()

        # Verify tables were created
        print("Verifying tables...")
        cursor.execute("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_name IN ('documents', 'tags', 'document_tags')
            ORDER BY table_name
        """)

        tables = cursor.fetchall()
        if len(tables) == 3:
            print("✓ All tables created:")
            for table in tables:
                print(f"  - {table[0]}")
        else:
            print(f"Warning: Expected 3 tables, found {len(tables)}")

        print()

        # Verify functions were created
        print("Verifying functions...")
        cursor.execute("""
            SELECT routine_name
            FROM information_schema.routines
            WHERE routine_schema = 'public'
            AND routine_name IN ('search_documents', 'get_documents_by_tag', 'get_or_create_tag')
            ORDER BY routine_name
        """)

        functions = cursor.fetchall()
        if len(functions) == 3:
            print("✓ All functions created:")
            for func in functions:
                print(f"  - {func[0]}()")
        else:
            print(f"Warning: Expected 3 functions, found {len(functions)}")

        print()
        print("=" * 60)
        print("✓ Database setup complete!")
        print()
        print("You can now use the knowledge-manager skill:")
        print("  /skill knowledge-manager")
        print()

        cursor.close()
        conn.close()

    except psycopg2.OperationalError as e:
        print(f"\n✗ Connection failed: {e}")
        print("\nTroubleshooting:")
        print("1. Check your database password")
        print("2. Ensure your IP is allowed in Supabase settings:")
        print(f"   https://supabase.com/dashboard/project/{project_ref}/settings/database")
        print("3. Check 'Connection Pooling' settings")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Setup Knowledge Manager database schema")
    parser.add_argument("--password", help="Database password (will prompt if not provided)")

    args = parser.parse_args()

    setup_database(password=args.password)
