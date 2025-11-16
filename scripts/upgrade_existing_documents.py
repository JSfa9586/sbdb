"""
Upgrade Existing Documents Script
기존 문서를 개선된 기능으로 일괄 업그레이드
"""

import os
import sys
import json
import argparse
import re
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import time
from collections import defaultdict

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client
from embeddings import get_embedding
from dotenv import load_dotenv

# Import utility functions from save_document
from save_document import (
    is_meaningful_title,
    DOC_TYPE_PATTERNS,
    AUTO_GENERATE_TITLE,
    AUTO_ADD_PREFIX,
    OPENAI_API_KEY
)

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'config', '.env'))

# OpenAI for title generation
try:
    import openai
    openai.api_key = OPENAI_API_KEY
    LLM_AVAILABLE = bool(OPENAI_API_KEY)
except ImportError:
    LLM_AVAILABLE = False


def generate_title_with_llm(content: str, max_retries: int = 3) -> Optional[str]:
    """
    Generate meaningful title using LLM

    Args:
        content: Document content
        max_retries: Maximum retry attempts

    Returns:
        Generated title or None if failed
    """
    if not LLM_AVAILABLE:
        print("  ⚠️  LLM not available (missing OpenAI API key)", file=sys.stderr)
        return None

    try:
        # Truncate content to first 500 characters
        content_preview = content[:500]

        response = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful assistant that generates concise, meaningful document titles in Korean or English based on content."
                },
                {
                    "role": "user",
                    "content": f"Generate a short, meaningful title (max 50 characters) for this document:\n\n{content_preview}"
                }
            ],
            max_tokens=50,
            temperature=0.3
        )

        title = response.choices[0].message.content.strip().strip('"').strip("'")
        print(f"  ✓ LLM generated title: \"{title}\"", file=sys.stderr)
        return title

    except Exception as e:
        print(f"  ✗ LLM title generation failed: {e}", file=sys.stderr)
        return None


def extract_series_info(title: str) -> Optional[Tuple[str, int, int]]:
    """
    Extract series information from title

    Args:
        title: Document title

    Returns:
        Tuple of (series_base, part_num, total_parts) or None
    """
    # Pattern: "Title - Part X/Y" or "Title Part X/Y"
    patterns = [
        r'(.+?)\s*-\s*Part\s+(\d+)/(\d+)',
        r'(.+?)\s+Part\s+(\d+)/(\d+)',
    ]

    for pattern in patterns:
        match = re.match(pattern, title, re.IGNORECASE)
        if match:
            series_base = match.group(1).strip()
            part_num = int(match.group(2))
            total_parts = int(match.group(3))
            return (series_base, part_num, total_parts)

    return None


def analyze_series(documents: List[Dict], client) -> Dict[str, str]:
    """
    Analyze series documents and determine consistent prefix for each series

    Args:
        documents: List of all documents
        client: Supabase client

    Returns:
        Dictionary mapping series_base to recommended prefix
    """
    series_groups = defaultdict(list)

    # Group documents by series
    for doc in documents:
        series_info = extract_series_info(doc['title'])
        if series_info:
            series_base, part_num, total_parts = series_info
            series_groups[series_base].append({
                'doc': doc,
                'part_num': part_num,
                'total_parts': total_parts
            })

    # Determine prefix for each series
    series_prefixes = {}

    for series_base, parts in series_groups.items():
        # Sort by part number
        parts.sort(key=lambda x: x['part_num'])

        # Use the first part (or lowest numbered part) to determine classification
        first_part = parts[0]['doc']
        content = first_part.get('content', '')

        # Detect document type from content
        content_lower = content.lower()
        detected_prefix = None

        for doc_type, keywords in DOC_TYPE_PATTERNS.items():
            for keyword in keywords:
                if keyword.lower() in content_lower:
                    detected_prefix = doc_type
                    break
            if detected_prefix:
                break

        if detected_prefix:
            series_prefixes[series_base] = detected_prefix
            print(f"  📚 Series detected: \"{series_base}\" ({len(parts)} parts) → [{detected_prefix}]", file=sys.stderr)

    return series_prefixes


def detect_doc_type_and_add_prefix(title: str, content: str, series_prefix: Optional[str] = None) -> str:
    """
    Detect document type and add prefix if not present

    Args:
        title: Current title
        content: Document content
        series_prefix: Pre-determined prefix for series documents

    Returns:
        Title with prefix added
    """
    # Check if title already has a prefix
    if title.startswith('[') and ']' in title:
        return title

    # If this is a series document with predetermined prefix, use it
    if series_prefix:
        new_title = f"[{series_prefix}] {title}"
        print(f"  ✓ Added series prefix: {series_prefix}", file=sys.stderr)
        return new_title

    # Detect document type from content
    content_lower = content.lower()

    for doc_type, keywords in DOC_TYPE_PATTERNS.items():
        for keyword in keywords:
            if keyword.lower() in content_lower:
                new_title = f"[{doc_type}] {title}"
                print(f"  ✓ Added prefix: {doc_type}", file=sys.stderr)
                return new_title

    # No match found
    return title


def suggest_tags_from_similar_docs(
    content: str,
    title: str,
    client,
    limit: int = 5,
    min_similarity: float = 0.5
) -> List[str]:
    """
    Suggest tags based on similar documents

    Args:
        content: Document content
        title: Document title
        client: Supabase client
        limit: Number of similar docs to check
        min_similarity: Minimum similarity threshold

    Returns:
        List of suggested tag names
    """
    try:
        # Get embedding for current document
        query_embedding = get_embedding(content)

        if not query_embedding:
            return []

        # Search for similar documents
        result = client.rpc(
            'search_documents',
            {
                'query_embedding': query_embedding,
                'match_threshold': min_similarity,
                'match_count': limit
            }
        ).execute()

        if not result.data:
            return []

        # Collect tags from similar documents with weighted voting
        tag_scores = {}

        for doc in result.data:
            doc_id = doc.get('id')
            similarity = doc.get('similarity', 0)

            # Get tags for this document
            tags_result = client.table('document_tags').select('tag_id, tags(name)').eq('document_id', doc_id).execute()

            for tag_data in tags_result.data:
                tag_name = tag_data['tags']['name']
                # Weight by similarity
                tag_scores[tag_name] = tag_scores.get(tag_name, 0) + similarity

        # Sort by score and return top suggestions
        sorted_tags = sorted(tag_scores.items(), key=lambda x: x[1], reverse=True)
        suggested = [tag for tag, score in sorted_tags[:5]]

        if suggested:
            print(f"  💡 Suggested tags: {', '.join(suggested)}", file=sys.stderr)

        return suggested

    except Exception as e:
        print(f"  ✗ Tag suggestion failed: {e}", file=sys.stderr)
        return []


def upgrade_document(
    doc: Dict,
    client,
    series_prefix: Optional[str] = None,
    dry_run: bool = False,
    fix_title: bool = True,
    add_prefix: bool = True,
    suggest_tags: bool = True,
    regenerate_embedding: bool = True
) -> Dict:
    """
    Upgrade a single document

    Args:
        doc: Document data
        client: Supabase client
        series_prefix: Pre-determined prefix for series documents
        dry_run: If True, only simulate changes
        fix_title: Fix meaningless titles
        add_prefix: Add document type prefix
        suggest_tags: Suggest tags for documents without tags
        regenerate_embedding: Regenerate missing embeddings

    Returns:
        Dictionary with upgrade results
    """
    doc_id = doc['id']
    title = doc['title']
    content = doc.get('content', '')

    result = {
        'id': doc_id,
        'original_title': title,
        'changes': [],
        'success': True,
        'error': None
    }

    try:
        updates = {}

        # 1. Check and fix meaningless title
        if fix_title and not is_meaningful_title(title):
            print(f"  🔧 Meaningless title detected: \"{title}\"", file=sys.stderr)
            new_title = generate_title_with_llm(content)

            if new_title and is_meaningful_title(new_title):
                updates['title'] = new_title
                result['changes'].append(f"Title: \"{title}\" → \"{new_title}\"")
                title = new_title  # Update for next steps
            else:
                result['changes'].append("Title: LLM generation failed, kept original")

        # 2. Add prefix if missing
        if add_prefix and AUTO_ADD_PREFIX:
            new_title_with_prefix = detect_doc_type_and_add_prefix(title, content, series_prefix=series_prefix)
            if new_title_with_prefix != title:
                updates['title'] = new_title_with_prefix
                result['changes'].append(f"Prefix added: \"{new_title_with_prefix}\"")
                title = new_title_with_prefix

        # 3. Suggest tags for documents without tags
        if suggest_tags:
            # Check if document has tags
            tags_result = client.table('document_tags').select('tag_id').eq('document_id', doc_id).execute()

            if not tags_result.data or len(tags_result.data) == 0:
                suggested_tags = suggest_tags_from_similar_docs(content, title, client)

                if suggested_tags and not dry_run:
                    # Get or create tags and link to document
                    for tag_name in suggested_tags[:3]:  # Apply top 3
                        # Get or create tag
                        tag_result = client.table('tags').select('id').eq('name', tag_name).execute()

                        if tag_result.data:
                            tag_id = tag_result.data[0]['id']
                        else:
                            # Create new tag
                            new_tag = client.table('tags').insert({'name': tag_name}).execute()
                            tag_id = new_tag.data[0]['id']

                        # Link tag to document
                        client.table('document_tags').insert({
                            'document_id': doc_id,
                            'tag_id': tag_id
                        }).execute()

                    result['changes'].append(f"Tags added: {', '.join(suggested_tags[:3])}")

        # 4. Regenerate embedding if missing
        if regenerate_embedding and not doc.get('embedding'):
            print(f"  🔄 Regenerating embedding...", file=sys.stderr)
            new_embedding = get_embedding(content)

            if new_embedding:
                updates['embedding'] = new_embedding
                result['changes'].append("Embedding regenerated")
            else:
                result['changes'].append("Embedding: Generation failed")

        # Apply updates to database
        if updates and not dry_run:
            client.table('documents').update(updates).eq('id', doc_id).execute()
            print(f"  ✓ Document updated", file=sys.stderr)
        elif updates and dry_run:
            print(f"  [DRY RUN] Would update: {list(updates.keys())}", file=sys.stderr)

    except Exception as e:
        result['success'] = False
        result['error'] = str(e)
        print(f"  ✗ Error: {e}", file=sys.stderr)

    return result


def upgrade_all_documents(
    client,
    db_name: str = None,
    dry_run: bool = False,
    limit: int = None,
    fix_title: bool = True,
    add_prefix: bool = True,
    suggest_tags: bool = True,
    regenerate_embedding: bool = True,
    output_file: str = None
):
    """
    Upgrade all documents in the database

    Args:
        client: Supabase client
        db_name: Database name
        dry_run: If True, simulate changes without applying
        limit: Limit number of documents to process
        fix_title: Fix meaningless titles
        add_prefix: Add document type prefix
        suggest_tags: Suggest tags for documents without tags
        regenerate_embedding: Regenerate missing embeddings
        output_file: Save results to JSON file
    """
    print(f"\n{'='*80}")
    print(f"UPGRADING EXISTING DOCUMENTS")
    if db_name:
        print(f"Database: {db_name}")
    if dry_run:
        print(f"[DRY RUN MODE - No changes will be made]")
    print(f"{'='*80}\n")

    # Get all documents
    print("📊 Fetching documents...", file=sys.stderr)
    query = client.table('documents').select('id, title, content, embedding, created_at')

    if limit:
        query = query.limit(limit)

    result = query.execute()
    documents = result.data

    total = len(documents)
    print(f"✓ Found {total} documents\n", file=sys.stderr)

    if total == 0:
        print("No documents to upgrade.")
        return

    # Analyze series to determine consistent prefixes
    print("🔍 Analyzing series documents...\n", file=sys.stderr)
    series_prefixes = analyze_series(documents, client) if add_prefix else {}

    # Process each document
    results = []
    success_count = 0
    error_count = 0

    for i, doc in enumerate(documents, 1):
        print(f"\n[{i}/{total}] Processing: \"{doc['title'][:50]}...\"", file=sys.stderr)

        # Check if this document is part of a series
        series_info = extract_series_info(doc['title'])
        doc_series_prefix = None
        if series_info:
            series_base, _, _ = series_info
            doc_series_prefix = series_prefixes.get(series_base)

        upgrade_result = upgrade_document(
            doc=doc,
            client=client,
            series_prefix=doc_series_prefix,
            dry_run=dry_run,
            fix_title=fix_title,
            add_prefix=add_prefix,
            suggest_tags=suggest_tags,
            regenerate_embedding=regenerate_embedding
        )

        results.append(upgrade_result)

        if upgrade_result['success']:
            success_count += 1
            if upgrade_result['changes']:
                print(f"  Changes: {len(upgrade_result['changes'])}", file=sys.stderr)
                for change in upgrade_result['changes']:
                    print(f"    - {change}", file=sys.stderr)
            else:
                print(f"  No changes needed", file=sys.stderr)
        else:
            error_count += 1
            print(f"  ✗ Failed: {upgrade_result['error']}", file=sys.stderr)

        # Rate limiting (avoid hitting API limits)
        if i < total and (fix_title or regenerate_embedding):
            time.sleep(0.5)  # 500ms delay between documents

    # Summary
    print(f"\n{'='*80}")
    print(f"UPGRADE SUMMARY")
    print(f"{'='*80}\n")
    print(f"Total documents: {total}")
    print(f"Successfully processed: {success_count}")
    print(f"Errors: {error_count}")

    # Count changes by type
    changes_summary = {}
    for r in results:
        for change in r['changes']:
            change_type = change.split(':')[0]
            changes_summary[change_type] = changes_summary.get(change_type, 0) + 1

    if changes_summary:
        print(f"\nChanges by type:")
        for change_type, count in sorted(changes_summary.items()):
            print(f"  - {change_type}: {count}")

    # Save results to file if requested
    if output_file:
        report = {
            'timestamp': datetime.now().isoformat(),
            'db_name': db_name or 'default',
            'dry_run': dry_run,
            'total_documents': total,
            'success_count': success_count,
            'error_count': error_count,
            'changes_summary': changes_summary,
            'results': results
        }

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

        print(f"\n[OK] Results saved to: {output_file}")

    print()


# CLI interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Upgrade existing documents")
    parser.add_argument("--db-name", help="Database name (e.g., personal, company)")
    parser.add_argument("--dry-run", action="store_true", help="Simulate changes without applying")
    parser.add_argument("--limit", type=int, help="Limit number of documents to process")
    parser.add_argument("--no-fix-title", action="store_true", help="Skip fixing meaningless titles")
    parser.add_argument("--no-prefix", action="store_true", help="Skip adding document type prefix")
    parser.add_argument("--no-tags", action="store_true", help="Skip suggesting tags")
    parser.add_argument("--no-embedding", action="store_true", help="Skip regenerating embeddings")
    parser.add_argument("--output", help="Save results to JSON file")

    args = parser.parse_args()

    # Get client
    try:
        client = get_client(args.db_name)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Run upgrade
    try:
        upgrade_all_documents(
            client=client,
            db_name=args.db_name,
            dry_run=args.dry_run,
            limit=args.limit,
            fix_title=not args.no_fix_title,
            add_prefix=not args.no_prefix,
            suggest_tags=not args.no_tags,
            regenerate_embedding=not args.no_embedding,
            output_file=args.output
        )
    except KeyboardInterrupt:
        print("\n\n⚠️  Upgrade interrupted by user", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error during upgrade: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
