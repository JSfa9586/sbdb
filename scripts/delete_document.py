"""
Delete Document Script for Knowledge Manager
Delete documents from database
"""

import os
import sys
import json
import argparse

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client import get_supabase_client


def delete_document(doc_id: str, confirm: bool = False) -> dict:
    """
    Delete document from Supabase

    Args:
        doc_id: Document ID
        confirm: Confirmation flag (safety check)

    Returns:
        Deleted document data
    """
    client = get_supabase_client()

    # Get document first to return it
    result = client.table('documents').select('*').eq('id', doc_id).execute()

    if not result.data:
        raise Exception(f"Document not found: {doc_id}")

    document = result.data[0]

    # Confirm deletion
    if not confirm:
        raise Exception(
            "Deletion not confirmed. Use --confirm flag to confirm deletion. "
            "This action cannot be undone!"
        )

    # Delete document (cascade will delete tags automatically)
    print(f"Deleting document {doc_id}...", file=sys.stderr)
    client.table('documents').delete().eq('id', doc_id).execute()

    print("✓ Document deleted", file=sys.stderr)

    return document


# CLI interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Delete a document from Knowledge Manager")
    parser.add_argument("doc_id", help="Document ID to delete")
    parser.add_argument("--confirm", action="store_true", help="Confirm deletion (required)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    # Delete document
    try:
        document = delete_document(doc_id=args.doc_id, confirm=args.confirm)

        if args.json:
            print(json.dumps(document, indent=2, ensure_ascii=False))
        else:
            print(f"\n✓ Document deleted successfully!")
            print(f"  ID: {document['id']}")
            print(f"  Title: {document['title']}")
            print(f"  This action cannot be undone.")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
