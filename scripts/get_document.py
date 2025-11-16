"""
Get document content from Supabase by ID
"""

import sys
import argparse
from supabase_client import get_supabase_client


def get_document(document_id: str):
    """
    Get document content by ID

    Args:
        document_id: Document ID to retrieve

    Returns:
        Document data dictionary
    """
    client = get_supabase_client()

    try:
        result = client.table('documents').select('*').eq('id', document_id).execute()

        if not result.data:
            print(f"✗ Document not found: {document_id}", file=sys.stderr)
            return None

        return result.data[0]

    except Exception as e:
        print(f"✗ Error retrieving document: {e}", file=sys.stderr)
        return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Get document by ID")
    parser.add_argument("document_id", help="Document ID to retrieve")
    parser.add_argument("--content-only", action="store_true", help="Print only content")
    parser.add_argument("--output", "-o", help="Save to file")

    args = parser.parse_args()

    doc = get_document(args.document_id)

    if doc:
        if args.content_only:
            content = doc.get('content', '')
            if args.output:
                with open(args.output, 'w', encoding='utf-8') as f:
                    f.write(content)
                print(f"✓ Saved to {args.output}", file=sys.stderr)
            else:
                print(content)
        else:
            print(f"ID: {doc['id']}")
            print(f"Title: {doc['title']}")
            print(f"Type: {doc['content_type']}")
            print(f"Created: {doc['created_at']}")
            print(f"Tags: {doc.get('tags', [])}")
            print(f"\nContent length: {len(doc.get('content', ''))} characters")
            print(f"\n{'='*50}")
            print(doc.get('content', ''))
    else:
        sys.exit(1)
