"""
Supabase Multi-Database Client Pool
Manages multiple Supabase database connections for personal/company separation
"""

import os
import sys
from typing import Optional, Dict, List
from threading import RLock
from dotenv import load_dotenv

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'config', '.env'))


class SupabaseClientPool:
    """
    Thread-safe client pool for managing multiple Supabase database connections

    Features:
    - Multiple database support (personal, company, etc.)
    - Client caching for performance
    - Thread-safe operations
    - Backward compatibility with single DB setup
    """

    def __init__(self):
        self._clients: Dict[str, any] = {}  # Database name -> Client instance
        self._configs: Dict[str, dict] = {}  # Database name -> {url, key}
        self._current_db: str = "default"  # Active database
        self._lock = RLock()  # Thread safety
        self._initialized = False

    def initialize(self):
        """
        Initialize client pool by loading database configurations from environment

        Environment variables:
        - SUPABASE_URL, SUPABASE_KEY: Default database (backward compatibility)
        - SUPABASE_DATABASES: Comma-separated list of database names (e.g., "personal,company")
        - SUPABASE_{NAME}_URL, SUPABASE_{NAME}_KEY: Specific database credentials
        """
        if self._initialized:
            return

        with self._lock:
            if self._initialized:  # Double-check after acquiring lock
                return

            # Load default database (backward compatibility)
            default_url = os.getenv("SUPABASE_URL")
            default_key = os.getenv("SUPABASE_KEY")

            if default_url and default_key:
                self._configs["default"] = {
                    "url": default_url,
                    "key": default_key
                }
                print(f"[Pool] Loaded default DB: {default_url}", file=sys.stderr)

            # Load additional databases
            databases_str = os.getenv("SUPABASE_DATABASES", "")
            if databases_str:
                database_names = [name.strip() for name in databases_str.split(",")]

                for db_name in database_names:
                    if not db_name:
                        continue

                    # Environment variable names: SUPABASE_PERSONAL_URL, SUPABASE_COMPANY_KEY, etc.
                    env_prefix = f"SUPABASE_{db_name.upper()}"
                    db_url = os.getenv(f"{env_prefix}_URL")
                    db_key = os.getenv(f"{env_prefix}_KEY")

                    if db_url and db_key:
                        self._configs[db_name] = {
                            "url": db_url,
                            "key": db_key
                        }
                        print(f"[Pool] Loaded {db_name} DB: {db_url}", file=sys.stderr)
                    else:
                        print(
                            f"[Pool] Warning: {db_name} DB configured in SUPABASE_DATABASES "
                            f"but {env_prefix}_URL or {env_prefix}_KEY not found",
                            file=sys.stderr
                        )

            if not self._configs:
                raise ValueError(
                    "No Supabase databases configured. "
                    "Please set SUPABASE_URL/KEY in .env file"
                )

            self._initialized = True
            print(f"[Pool] Initialized with {len(self._configs)} database(s): {list(self._configs.keys())}", file=sys.stderr)

    def get_client(self, db_name: Optional[str] = None):
        """
        Get Supabase client for specified database (cached)

        Args:
            db_name: Database name (e.g., "personal", "company", "default")
                    If None, returns current active database

        Returns:
            Supabase client instance

        Raises:
            ValueError: If database not configured
            ImportError: If supabase library not installed
            ConnectionError: If connection fails
        """
        self.initialize()

        # Use current DB if not specified
        if db_name is None:
            db_name = self._current_db

        # Check if database is configured
        if db_name not in self._configs:
            available = list(self._configs.keys())
            raise ValueError(
                f"Database '{db_name}' not configured. "
                f"Available databases: {available}"
            )

        # Return cached client if exists
        if db_name in self._clients:
            return self._clients[db_name]

        # Create new client
        with self._lock:
            # Double-check after acquiring lock
            if db_name in self._clients:
                return self._clients[db_name]

            try:
                from supabase import create_client
            except ImportError:
                raise ImportError(
                    "Supabase library not installed. "
                    "Install with: pip install supabase"
                )

            config = self._configs[db_name]
            try:
                client = create_client(config["url"], config["key"])
                self._clients[db_name] = client
                print(f"[Pool] Created client for '{db_name}' DB", file=sys.stderr)
                return client
            except Exception as e:
                raise ConnectionError(
                    f"Failed to connect to '{db_name}' database at {config['url']}: {e}"
                )

    def set_current_database(self, db_name: str):
        """
        Set active database for subsequent operations

        Args:
            db_name: Database name to activate

        Raises:
            ValueError: If database not configured
        """
        self.initialize()

        if db_name not in self._configs:
            available = list(self._configs.keys())
            raise ValueError(
                f"Database '{db_name}' not configured. "
                f"Available databases: {available}"
            )

        self._current_db = db_name
        print(f"[Pool] Active database: {db_name}", file=sys.stderr)

    def get_current_database(self) -> str:
        """Get name of current active database"""
        return self._current_db

    def list_databases(self) -> List[str]:
        """Get list of all configured database names"""
        self.initialize()
        return list(self._configs.keys())

    def test_connection(self, db_name: Optional[str] = None) -> bool:
        """
        Test database connection

        Args:
            db_name: Database name to test (None = current)

        Returns:
            True if connection successful, False otherwise
        """
        try:
            client = self.get_client(db_name)
            # Simple query to test connection
            result = client.table('documents').select('id').limit(1).execute()

            tested_db = db_name or self._current_db
            print(f"✓ Connection successful: {tested_db}", file=sys.stderr)
            return True
        except Exception as e:
            tested_db = db_name or self._current_db
            print(f"✗ Connection failed ({tested_db}): {e}", file=sys.stderr)
            return False

    def test_all_connections(self) -> Dict[str, bool]:
        """
        Test all configured database connections

        Returns:
            Dictionary of {db_name: success_status}
        """
        self.initialize()
        results = {}

        for db_name in self._configs.keys():
            results[db_name] = self.test_connection(db_name)

        return results


# Global singleton instance
_client_pool = None
_pool_lock = RLock()


def get_client_pool() -> SupabaseClientPool:
    """
    Get global client pool instance (singleton)

    Returns:
        SupabaseClientPool instance
    """
    global _client_pool

    if _client_pool is None:
        with _pool_lock:
            if _client_pool is None:
                _client_pool = SupabaseClientPool()
                _client_pool.initialize()

    return _client_pool


def get_client(db_name: Optional[str] = None):
    """
    Convenience function to get Supabase client

    Args:
        db_name: Database name (None = current active database)

    Returns:
        Supabase client instance
    """
    pool = get_client_pool()
    return pool.get_client(db_name)


def set_current_database(db_name: str):
    """
    Set active database

    Args:
        db_name: Database name to activate
    """
    pool = get_client_pool()
    pool.set_current_database(db_name)


def get_current_database() -> str:
    """Get name of current active database"""
    pool = get_client_pool()
    return pool.get_current_database()


def list_databases() -> List[str]:
    """Get list of all configured databases"""
    pool = get_client_pool()
    return pool.list_databases()


def test_connection(db_name: Optional[str] = None) -> bool:
    """Test database connection"""
    pool = get_client_pool()
    return pool.test_connection(db_name)


def test_all_connections() -> Dict[str, bool]:
    """Test all database connections"""
    pool = get_client_pool()
    return pool.test_all_connections()


# CLI interface
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Multi-Database Supabase Client Pool Manager"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Test all database connections"
    )
    parser.add_argument(
        "--test-db",
        metavar="NAME",
        help="Test specific database connection"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List all configured databases"
    )
    parser.add_argument(
        "--current",
        action="store_true",
        help="Show current active database"
    )
    parser.add_argument(
        "--set-current",
        metavar="NAME",
        help="Set current active database"
    )

    args = parser.parse_args()

    try:
        if args.list:
            databases = list_databases()
            print(f"\nConfigured databases ({len(databases)}):")
            for db_name in databases:
                current = " (current)" if db_name == get_current_database() else ""
                print(f"  - {db_name}{current}")

        elif args.current:
            current = get_current_database()
            print(f"\nCurrent active database: {current}")

        elif args.set_current:
            set_current_database(args.set_current)
            print(f"\n✓ Active database set to: {args.set_current}")

        elif args.test_db:
            success = test_connection(args.test_db)
            sys.exit(0 if success else 1)

        elif args.test:
            print("\nTesting all database connections...\n")
            results = test_all_connections()

            print(f"\nResults ({len(results)} databases):")
            all_success = True
            for db_name, success in results.items():
                status = "✓ SUCCESS" if success else "✗ FAILED"
                print(f"  {db_name}: {status}")
                if not success:
                    all_success = False

            sys.exit(0 if all_success else 1)

        else:
            parser.print_help()

    except Exception as e:
        print(f"\nError: {e}", file=sys.stderr)
        sys.exit(1)
