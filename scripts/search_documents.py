"""
Search Documents Script for Knowledge Manager
Hybrid search using keywords and vector embeddings
"""

import os
import sys
import json
import argparse
import time
from typing import List, Optional, Dict
from datetime import datetime

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from embeddings import get_embedding
from supabase_client import get_supabase_client  # Legacy import (backward compatibility)
from supabase_client_pool import get_client, list_databases  # New multi-DB support

# Search logging configuration
ENABLE_SEARCH_LOGGING = os.getenv("ENABLE_SEARCH_LOGGING", "true").lower() == "true"

# Load synonyms dictionary
SYNONYMS = {}
try:
    synonyms_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'synonyms.json')
    with open(synonyms_path, 'r', encoding='utf-8') as f:
        SYNONYMS = json.load(f)
        # Remove comments
        SYNONYMS = {k: v for k, v in SYNONYMS.items() if not k.startswith('_')}
except Exception as e:
    print(f"Warning: Could not load synonyms dictionary: {e}", file=sys.stderr)


def normalize_query(query: str) -> str:
    """
    Normalize search query by removing extra whitespace

    Examples:
        "사 우 회" -> "사우회"
        "사  우  회" -> "사우회"
        "사 우회 규정" -> "사우회 규정"
    """
    import re
    # Remove all spaces first
    no_spaces = re.sub(r'\s+', '', query)
    return no_spaces


def expand_query_with_synonyms(query: str) -> List[str]:
    """
    Expand query with synonyms

    Args:
        query: Original search query

    Returns:
        List of expanded queries (original + synonyms)
    """
    if not SYNONYMS:
        return [query]

    expanded = [query]
    query_lower = query.lower()

    # Check if query contains any synonym keywords
    for keyword, synonyms in SYNONYMS.items():
        if keyword.lower() in query_lower:
            # Add queries with synonym replacements
            for synonym in synonyms:
                expanded_query = query_lower.replace(keyword.lower(), synonym.lower())
                if expanded_query not in expanded:
                    expanded.append(expanded_query)

    # Limit to top 3 to avoid too many queries
    return expanded[:3]


def search_documents(
    query: str,
    limit: int = 9999,
    offset: int = 0,
    use_embedding: bool = True,
    tag_filter: Optional[str] = None,
    db_name: Optional[str] = None,
    threshold: float = 0.3
) -> List[Dict]:
    """
    Search documents using hybrid search (keyword + vector)

    Args:
        query: Search query
        limit: Maximum number of results
        offset: Result offset for pagination
        use_embedding: Use vector embedding search
        tag_filter: Filter by tag name (optional)
        db_name: Database name (e.g., "personal", "company", None=default)
        threshold: Similarity threshold for filtering results (default: 0.3)

    Returns:
        List of matching documents
    """
    # Start timer for performance tracking
    start_time = time.time()

    # Get Supabase client for specified database
    try:
        client = get_client(db_name)  # New multi-DB support
        if db_name:
            print(f"[DB: {db_name}] Searching documents...", file=sys.stderr)
    except:
        # Fallback to legacy single-DB client
        client = get_supabase_client()
        print(f"[DB: default] Searching documents (legacy mode)...", file=sys.stderr)

    # Normalize query to handle spacing issues
    original_query = query
    normalized_query = normalize_query(query)
    if original_query != normalized_query:
        print(f"Query normalized: '{original_query}' -> '{normalized_query}'", file=sys.stderr)
        query = normalized_query

    results = []
    search_method = "unknown"

    # If tag filter is provided, search by tag
    if tag_filter:
        search_method = "tag"
        print(f"Searching by tag: {tag_filter}...", file=sys.stderr)
        result = client.rpc('get_documents_by_tag', {'tag_name': tag_filter}).execute()
        results = result.data

    # Vector search
    elif use_embedding:
        search_method = "vector"
        print("Generating query embedding with OpenAI (for accuracy)...", file=sys.stderr)
        try:
            # Always use OpenAI for search queries to ensure accuracy
            # This matches most documents which are stored with OpenAI embeddings
            query_embedding = get_embedding(query, embedding_type="openai", auto_detect=False)
            print("Performing vector similarity search...", file=sys.stderr)

            # Use the stored procedure for hybrid search
            result = client.rpc('search_documents', {
                'search_query': query,
                'query_embedding': query_embedding,
                'limit_count': limit,
                'offset_count': offset
            }).execute()

            results = result.data
            print(f"✓ Found {len(results)} results using vector search", file=sys.stderr)

        except Exception as e:
            print(f"Warning: Vector search failed: {e}", file=sys.stderr)
            print("Falling back to keyword search...", file=sys.stderr)
            use_embedding = False

    # Keyword-only search (fallback)
    if not use_embedding and not tag_filter:
        search_method = "keyword"
        print("Performing keyword search...", file=sys.stderr)

        result = client.rpc('search_documents', {
            'search_query': query,
            'query_embedding': None,
            'limit_count': limit,
            'offset_count': offset
        }).execute()

        results = result.data
        print(f"✓ Found {len(results)} results using keyword search", file=sys.stderr)

    # Apply threshold filtering if using vector search
    if use_embedding and results:
        before_filter = len(results)
        results = [doc for doc in results if doc.get('similarity_score', 0) >= threshold]
        if len(results) < before_filter:
            print(f"Filtered by threshold {threshold}: {before_filter} -> {len(results)} results", file=sys.stderr)

    # Load tags for each document
    for doc in results:
        try:
            tags_result = client.table('document_tags').select('tags(name)').eq('document_id', doc['id']).execute()
            doc['tags'] = [t['tags']['name'] for t in tags_result.data if t.get('tags')]
        except:
            doc['tags'] = []

    # Calculate search duration
    search_duration_ms = int((time.time() - start_time) * 1000)

    # Log search for analytics (if enabled)
    if ENABLE_SEARCH_LOGGING:
        log_search_query(
            client=client,
            query=original_query,
            normalized_query=normalized_query,
            db_name=db_name or "default",
            results=results,
            threshold=threshold,
            search_duration_ms=search_duration_ms,
            use_embedding=use_embedding,
            tag_filter=tag_filter
        )

    return results


def log_search_query(
    client,
    query: str,
    normalized_query: str,
    db_name: str,
    results: List[Dict],
    threshold: float,
    search_duration_ms: int,
    use_embedding: bool,
    tag_filter: Optional[str]
):
    """
    Log search query for analytics

    Args:
        client: Supabase client
        query: Original search query
        normalized_query: Normalized query
        db_name: Database name
        results: Search results
        threshold: Threshold used
        search_duration_ms: Search duration in milliseconds
        use_embedding: Whether embedding search was used
        tag_filter: Tag filter used (if any)
    """
    try:
        # Calculate statistics
        results_count = len(results)
        top_result_id = results[0]['id'] if results else None
        top_similarity = results[0].get('similarity_score', 0.0) if results else None

        # Calculate average similarity
        avg_similarity = None
        if results and use_embedding:
            similarities = [doc.get('similarity_score', 0) for doc in results if doc.get('similarity_score')]
            if similarities:
                avg_similarity = sum(similarities) / len(similarities)

        # Call log_search RPC function
        client.rpc('log_search', {
            'p_query': query,
            'p_normalized_query': normalized_query,
            'p_db_name': db_name,
            'p_results_count': results_count,
            'p_top_result_id': top_result_id,
            'p_top_similarity': top_similarity,
            'p_avg_similarity': avg_similarity,
            'p_threshold_used': threshold,
            'p_search_duration_ms': search_duration_ms,
            'p_use_embedding': use_embedding,
            'p_tag_filter': tag_filter,
            'p_user_agent': 'CLI'
        }).execute()

        print(f"✓ Search logged (duration: {search_duration_ms}ms)", file=sys.stderr)
    except Exception as e:
        # Don't fail the search if logging fails
        print(f"Warning: Search logging failed: {e}", file=sys.stderr)


def get_quality_indicator(similarity_score: float) -> tuple:
    """
    Get quality indicator based on similarity score

    Args:
        similarity_score: Similarity score (0.0-1.0)

    Returns:
        Tuple of (emoji, label, color_code)
    """
    if similarity_score >= 0.7:
        return ("🟢", "높음", "HIGH")
    elif similarity_score >= 0.4:
        return ("🟡", "보통", "MEDIUM")
    else:
        return ("🔴", "낮음", "LOW")


def format_result(doc: Dict, show_content: bool = False, show_score: bool = True) -> str:
    """
    Format search result for display with quality indicator

    Args:
        doc: Document dict
        show_content: Show full content
        show_score: Show similarity score

    Returns:
        Formatted string
    """
    lines = []

    # Header with quality indicator
    title_line = f"📄 {doc['title']}"
    if show_score and doc.get('similarity_score') is not None:
        emoji, label, _ = get_quality_indicator(doc['similarity_score'])
        title_line += f" {emoji}"
    lines.append(title_line)
    lines.append(f"   ID: {doc['id']}")

    # Metadata
    metadata = []
    if doc.get('content_type'):
        metadata.append(f"Type: {doc['content_type']}")
    if doc.get('created_at'):
        created = datetime.fromisoformat(doc['created_at'].replace('Z', '+00:00'))
        metadata.append(f"Created: {created.strftime('%Y-%m-%d %H:%M')}")
    if show_score and doc.get('similarity_score') is not None:
        score = doc['similarity_score'] * 100
        emoji, label, _ = get_quality_indicator(doc['similarity_score'])
        metadata.append(f"Score: {score:.1f}% (품질: {label})")

    if metadata:
        lines.append(f"   {' | '.join(metadata)}")

    # Tags
    if doc.get('tags'):
        tags_str = ', '.join(doc['tags'])
        lines.append(f"   Tags: {tags_str}")

    # Summary or content
    if show_content and doc.get('content'):
        lines.append(f"\n   Content:")
        for line in doc['content'].split('\n')[:10]:  # Show first 10 lines
            lines.append(f"   {line}")
        if doc['content'].count('\n') > 10:
            lines.append("   ...")
    elif doc.get('summary'):
        lines.append(f"   {doc['summary']}")

    lines.append("")  # Blank line

    return '\n'.join(lines)


# CLI interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Search documents in Knowledge Manager")
    parser.add_argument("query", nargs="?", help="Search query")
    parser.add_argument("--limit", type=int, default=9999, help="Maximum number of results (default: unlimited)")
    parser.add_argument("--offset", type=int, default=0, help="Result offset for pagination")
    parser.add_argument("--no-embedding", action="store_true", help="Use keyword search only (faster)")
    parser.add_argument("--tag", help="Filter by tag")
    parser.add_argument("--db-name", dest="db_name", help="Database name (e.g., personal, company)")
    parser.add_argument("--show-content", action="store_true", help="Show full content")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    parser.add_argument("--threshold", type=float, default=0.3, help="Similarity threshold (0.0-1.0, default: 0.3)")

    args = parser.parse_args()

    # Validate input
    if not args.query and not args.tag:
        print("Error: Either query or --tag must be provided", file=sys.stderr)
        sys.exit(1)

    # Search
    try:
        results = search_documents(
            query=args.query or "",
            limit=args.limit,
            offset=args.offset,
            use_embedding=not args.no_embedding,
            tag_filter=args.tag,
            db_name=args.db_name,
            threshold=args.threshold
        )

        if args.json:
            print(json.dumps(results, indent=2, ensure_ascii=False))
        else:
            print(f"\n{'='*60}")
            print(f"Search Results: {len(results)} document(s) found")
            print(f"{'='*60}\n")

            if results:
                for i, doc in enumerate(results, 1):
                    print(f"{i}. {format_result(doc, show_content=args.show_content)}")
            else:
                print("No documents found matching your query.\n")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
