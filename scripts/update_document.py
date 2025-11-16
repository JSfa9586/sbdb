"""
Update Document Script for Knowledge Manager
Update existing documents in database
"""

import os
import sys
import json
import argparse
from typing import Optional, List

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from embeddings import get_embedding
from supabase_client import get_supabase_client


def update_document(
    doc_id: str,
    title: Optional[str] = None,
    content: Optional[str] = None,
    tags: Optional[List[str]] = None,
    regenerate_embedding: bool = False
) -> dict:
    """
    Update document in Supabase

    Args:
        doc_id: Document ID
        title: New title (optional)
        content: New content (optional)
        tags: New tags (optional, replaces existing)
        regenerate_embedding: Regenerate embedding after update

    Returns:
        Updated document data
    """
    client = get_supabase_client()

    # Build update data
    update_data = {}
    if title is not None:
        update_data['title'] = title
    if content is not None:
        update_data['content'] = content

    # Regenerate embedding if requested or content changed
    if regenerate_embedding or content is not None:
        try:
            # Get current document
            result = client.table('documents').select('title, content').eq('id', doc_id).execute()
            if not result.data:
                raise Exception(f"Document not found: {doc_id}")

            current_doc = result.data[0]
            embed_title = title if title is not None else current_doc['title']
            embed_content = content if content is not None else current_doc['content']

            print("Regenerating embedding...", file=sys.stderr)
            embed_text = f"{embed_title}\n\n{embed_content}"
            embedding = get_embedding(embed_text)
            update_data['embedding'] = embedding
            print("✓ Embedding regenerated", file=sys.stderr)
        except Exception as e:
            print(f"Warning: Failed to regenerate embedding: {e}", file=sys.stderr)

    # Update document
    if update_data:
        print(f"Updating document {doc_id}...", file=sys.stderr)
        result = client.table('documents').update(update_data).eq('id', doc_id).execute()

        if not result.data:
            raise Exception("Failed to update document")

        print("✓ Document updated", file=sys.stderr)
    else:
        # Just fetch current document
        result = client.table('documents').select('*').eq('id', doc_id).execute()
        if not result.data:
            raise Exception(f"Document not found: {doc_id}")

    document = result.data[0]

    # Update tags if provided
    if tags is not None:
        print(f"Updating tags...", file=sys.stderr)

        # Delete existing tags
        client.table('document_tags').delete().eq('document_id', doc_id).execute()

        # Add new tags
        for tag_name in tags:
            try:
                # Get or create tag
                result = client.rpc('get_or_create_tag', {'tag_name': tag_name}).execute()
                tag_id = result.data

                # Link document to tag
                client.table('document_tags').insert({
                    'document_id': doc_id,
                    'tag_id': tag_id
                }).execute()
            except Exception as e:
                print(f"Warning: Failed to update tag '{tag_name}': {e}", file=sys.stderr)

        print(f"✓ Tags updated: {', '.join(tags)}", file=sys.stderr)

    return document


# CLI interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Update a document in Knowledge Manager")
    parser.add_argument("doc_id", help="Document ID to update")
    parser.add_argument("--title", help="New title")
    parser.add_argument("--content", help="New content")
    parser.add_argument("--file", help="Read new content from file")
    parser.add_argument("--tags", help="New tags (comma-separated, replaces existing)")
    parser.add_argument("--regenerate-embedding", action="store_true", help="Regenerate embedding")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    # Get content from file if specified
    content = None
    if args.file:
        # Check if UNC path (network path)
        # UNC paths start with \\ but may appear as single \ in Python
        # They don't have drive letters (no ':' in first 3 chars)
        is_unc_path = (args.file.startswith('\\') and ':' not in args.file[:3]) or args.file.startswith('//')

        if is_unc_path:
            print("=" * 70, file=sys.stderr)
            print("⚠️  WARNING: Network path (UNC) detected!", file=sys.stderr)
            print("=" * 70, file=sys.stderr)
            print(f"Path: {args.file}", file=sys.stderr)
            print("", file=sys.stderr)
            print("Python scripts CANNOT directly access network paths with Windows credentials.", file=sys.stderr)
            print("", file=sys.stderr)
            print("✅ SOLUTION:", file=sys.stderr)
            print("1. Use Claude Code's Read tool to extract the file content first", file=sys.stderr)
            print("2. Then pass the content using --content parameter:", file=sys.stderr)
            print(f"   python update_document.py {args.doc_id} --content \"[extracted content]\"", file=sys.stderr)
            print("", file=sys.stderr)
            print("The Read tool uses Windows native file system API and can access", file=sys.stderr)
            print("network files with stored credentials.", file=sys.stderr)
            print("=" * 70, file=sys.stderr)
            sys.exit(1)

        try:
            with open(args.file, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            print(f"Error reading file: {e}", file=sys.stderr)
            print("", file=sys.stderr)
            print("If this is a network path, use the Read tool instead.", file=sys.stderr)
            sys.exit(1)
    elif args.content:
        content = args.content

    # Parse tags
    tags = None
    if args.tags:
        tags = [t.strip() for t in args.tags.split(',') if t.strip()]

    # Update document
    try:
        document = update_document(
            doc_id=args.doc_id,
            title=args.title,
            content=content,
            tags=tags,
            regenerate_embedding=args.regenerate_embedding
        )

        if args.json:
            print(json.dumps(document, indent=2, ensure_ascii=False))
        else:
            print(f"\n✓ Document updated successfully!")
            print(f"  ID: {document['id']}")
            print(f"  Title: {document['title']}")
            print(f"  Updated: {document['updated_at']}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
