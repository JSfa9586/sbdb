"""
List Documents Script for Knowledge Manager
List and filter documents from database
"""

import os
import sys
import json
import argparse
from typing import List, Optional, Dict
from datetime import datetime

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client import get_supabase_client


def list_documents(
    limit: int = 9999,
    offset: int = 0,
    tag: Optional[str] = None,
    content_type: Optional[str] = None,
    order_by: str = "created_at",
    ascending: bool = False
) -> List[Dict]:
    """
    List documents with filtering and sorting

    Args:
        limit: Maximum number of results
        offset: Result offset for pagination
        tag: Filter by tag
        content_type: Filter by content type
        order_by: Sort field (created_at, updated_at, title)
        ascending: Sort in ascending order

    Returns:
        List of documents
    """
    client = get_supabase_client()

    query = client.table('documents').select('*')

    # Apply filters
    if content_type:
        query = query.eq('content_type', content_type)

    # Apply sorting
    query = query.order(order_by, desc=not ascending)

    # Apply pagination
    query = query.limit(limit).offset(offset)

    result = query.execute()
    documents = result.data

    # Load tags for each document
    for doc in documents:
        try:
            tags_result = client.table('document_tags').select('tags(name)').eq('document_id', doc['id']).execute()
            doc['tags'] = [t['tags']['name'] for t in tags_result.data if t.get('tags')]
        except:
            doc['tags'] = []

    # Filter by tag if specified
    if tag:
        documents = [d for d in documents if tag in d.get('tags', [])]

    return documents


def format_document_list(documents: List[Dict], show_summary: bool = True) -> str:
    """
    Format document list for display

    Args:
        documents: List of documents
        show_summary: Show document summary

    Returns:
        Formatted string
    """
    lines = []

    for i, doc in enumerate(documents, 1):
        lines.append(f"{i}. 📄 {doc['title']}")
        lines.append(f"   ID: {doc['id']}")

        # Metadata
        metadata = []
        if doc.get('content_type'):
            metadata.append(f"Type: {doc['content_type']}")
        if doc.get('created_at'):
            created = datetime.fromisoformat(doc['created_at'].replace('Z', '+00:00'))
            metadata.append(f"Created: {created.strftime('%Y-%m-%d %H:%M')}")

        if metadata:
            lines.append(f"   {' | '.join(metadata)}")

        # Tags
        if doc.get('tags'):
            tags_str = ', '.join(doc['tags'])
            lines.append(f"   Tags: {tags_str}")

        # Summary
        if show_summary and doc.get('summary'):
            lines.append(f"   {doc['summary']}")

        lines.append("")  # Blank line

    return '\n'.join(lines)


# CLI interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="List documents in Knowledge Manager")
    parser.add_argument("--limit", type=int, default=9999, help="Maximum number of results (default: unlimited)")
    parser.add_argument("--offset", type=int, default=0, help="Result offset for pagination")
    parser.add_argument("--tag", help="Filter by tag")
    parser.add_argument("--type", choices=['text', 'markdown', 'json'], help="Filter by content type")
    parser.add_argument("--sort", choices=['created_at', 'updated_at', 'title'], default='created_at', help="Sort field")
    parser.add_argument("--asc", action="store_true", help="Sort in ascending order")
    parser.add_argument("--no-summary", action="store_true", help="Hide summaries")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    # List documents
    try:
        documents = list_documents(
            limit=args.limit,
            offset=args.offset,
            tag=args.tag,
            content_type=args.type,
            order_by=args.sort,
            ascending=args.asc
        )

        if args.json:
            print(json.dumps(documents, indent=2, ensure_ascii=False))
        else:
            print(f"\n{'='*60}")
            print(f"Documents: {len(documents)} found")
            print(f"{'='*60}\n")

            if documents:
                print(format_document_list(documents, show_summary=not args.no_summary))
            else:
                print("No documents found.\n")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
