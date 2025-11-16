"""
Remove Prefixes Script
기존 문서의 Prefix를 모두 제거
"""

import os
import sys
import re

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client

# Prefix patterns to remove
PREFIX_PATTERNS = [
    r'^\[계획\]\s*',
    r'^\[보고서\]\s*',
    r'^\[규정\]\s*',
    r'^\[회의록\]\s*',
    r'^\[매뉴얼\]\s*',
    r'^\[명세\]\s*',
    r'^\[제안\]\s*',
]


def remove_prefix(title: str) -> str:
    """Remove prefix from title"""
    original = title
    for pattern in PREFIX_PATTERNS:
        title = re.sub(pattern, '', title)

    if title != original:
        return title, True
    return title, False


def remove_all_prefixes(db_name: str = None):
    """Remove all prefixes from documents"""

    # Get client
    try:
        client = get_client(db_name)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Get all documents
    print("Fetching documents...")
    result = client.table('documents').select('id, title').execute()
    documents = result.data

    print(f"Found {len(documents)} documents\n")

    # Remove prefixes
    updated_count = 0

    for doc in documents:
        doc_id = doc['id']
        title = doc['title']

        new_title, changed = remove_prefix(title)

        if changed:
            # Update document
            client.table('documents').update({'title': new_title}).eq('id', doc_id).execute()
            updated_count += 1
            print(f"Updated: \"{title}\" -> \"{new_title}\"")

    print(f"\nTotal updated: {updated_count}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Remove all prefixes from documents")
    parser.add_argument("--db-name", help="Database name (e.g., personal, company)")

    args = parser.parse_args()

    confirm = input("This will remove ALL prefixes from documents. Continue? (yes/no): ")
    if confirm.lower() != 'yes':
        print("Cancelled.")
        sys.exit(0)

    remove_all_prefixes(args.db_name)
