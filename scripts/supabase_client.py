"""
Supabase Client Helper for Knowledge Manager
Provides easy access to Supabase database
"""

import os
import sys
from typing import Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'config', '.env'))

# Configuration
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Singleton client
_supabase_client = None


def get_supabase_client():
    """
    Get or create Supabase client (singleton pattern)

    Returns:
        Supabase client instance
    """
    global _supabase_client

    if _supabase_client is None:
        try:
            from supabase import create_client, Client
        except ImportError:
            raise ImportError(
                "Supabase library not installed. "
                "Install with: pip install supabase"
            )

        if not SUPABASE_URL:
            raise ValueError(
                "SUPABASE_URL not found in environment variables. "
                "Please set it in .env file"
            )

        if not SUPABASE_KEY:
            raise ValueError(
                "SUPABASE_KEY not found in environment variables. "
                "Please set it in .env file"
            )

        try:
            _supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
            print(f"Connected to Supabase: {SUPABASE_URL}", file=sys.stderr)
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Supabase: {e}")

    return _supabase_client


def test_connection() -> bool:
    """
    Test Supabase connection

    Returns:
        True if connection successful, False otherwise
    """
    try:
        client = get_supabase_client()
        # Try a simple query to test connection
        result = client.table('documents').select('id').limit(1).execute()
        print("✓ Supabase connection successful!")
        return True
    except Exception as e:
        print(f"✗ Supabase connection failed: {e}", file=sys.stderr)
        return False


# CLI interface for testing
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test Supabase connection")
    parser.add_argument("--test", action="store_true", help="Test connection")
    parser.add_argument("--url", help="Override SUPABASE_URL")
    parser.add_argument("--key", help="Override SUPABASE_KEY")

    args = parser.parse_args()

    # Override env vars if provided
    if args.url:
        os.environ["SUPABASE_URL"] = args.url

    if args.key:
        os.environ["SUPABASE_KEY"] = args.key

    if args.test:
        success = test_connection()
        sys.exit(0 if success else 1)
    else:
        print(f"Supabase URL: {SUPABASE_URL}")
        print(f"Supabase Key: {'*' * 20}...")
        print("\nUse --test to test connection")
