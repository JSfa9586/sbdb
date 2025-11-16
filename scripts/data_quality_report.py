"""
Data Quality Report Script
월간 데이터 품질 리포트 생성
"""

import os
import sys
import json
import argparse
from typing import List, Dict
from datetime import datetime, timedelta
import re

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client


def find_meaningless_titles(client, db_name: str = None) -> List[Dict]:
    """
    Find documents with potentially meaningless titles

    Args:
        client: Supabase client
        db_name: Database name

    Returns:
        List of documents with issues
    """
    print("🔍 Checking for meaningless titles...", file=sys.stderr)

    result = client.table('documents').select('id, title, created_at').execute()
    docs = result.data

    issues = []

    for doc in docs:
        title = doc.get('title', '')

        # Check criteria
        is_too_short = len(title.strip()) < 5
        is_mostly_special = sum(1 for c in title if not c.isalnum() and c not in ' \u3131-\u3163\uac00-\ud7a3') / max(len(title), 1) > 0.5
        is_repetitive = len(set(title)) < 3
        is_just_date = bool(re.match(r'^\d{4}-\d{2}-\d{2}', title))
        is_untitled = bool(re.search(r'untitled|제목\s*없음', title, re.IGNORECASE))

        if any([is_too_short, is_mostly_special, is_repetitive, is_just_date, is_untitled]):
            issues.append({
                'id': doc['id'],
                'title': title,
                'created_at': doc['created_at'],
                'reason': []
            })

            if is_too_short:
                issues[-1]['reason'].append('too_short')
            if is_mostly_special:
                issues[-1]['reason'].append('mostly_special_chars')
            if is_repetitive:
                issues[-1]['reason'].append('repetitive')
            if is_just_date:
                issues[-1]['reason'].append('just_date')
            if is_untitled:
                issues[-1]['reason'].append('untitled')

    print(f"  Found {len(issues)} documents with meaningless titles", file=sys.stderr)
    return issues


def find_docs_without_tags(client, db_name: str = None) -> List[Dict]:
    """
    Find documents without any tags

    Args:
        client: Supabase client
        db_name: Database name

    Returns:
        List of documents without tags
    """
    print("🔍 Checking for documents without tags...", file=sys.stderr)

    # Get all documents
    result = client.table('documents').select('id, title, created_at').execute()
    all_docs = {doc['id']: doc for doc in result.data}

    # Get documents with tags
    result = client.table('document_tags').select('document_id').execute()
    docs_with_tags = set(dt['document_id'] for dt in result.data)

    # Find documents without tags
    issues = []
    for doc_id, doc in all_docs.items():
        if doc_id not in docs_with_tags:
            issues.append({
                'id': doc_id,
                'title': doc['title'],
                'created_at': doc['created_at']
            })

    print(f"  Found {len(issues)} documents without tags", file=sys.stderr)
    return issues


def find_docs_without_embedding(client, db_name: str = None) -> List[Dict]:
    """
    Find documents without embeddings

    Args:
        client: Supabase client
        db_name: Database name

    Returns:
        List of documents without embeddings
    """
    print("🔍 Checking for documents without embeddings...", file=sys.stderr)

    result = client.table('documents').select('id, title, created_at, embedding').execute()
    docs = result.data

    issues = [
        {
            'id': doc['id'],
            'title': doc['title'],
            'created_at': doc['created_at']
        }
        for doc in docs
        if not doc.get('embedding')
    ]

    print(f"  Found {len(issues)} documents without embeddings", file=sys.stderr)
    return issues


def find_potential_duplicates(client, threshold: float = 0.9, db_name: str = None) -> List[Dict]:
    """
    Find potential duplicate documents

    Args:
        client: Supabase client
        threshold: Similarity threshold for duplicates
        db_name: Database name

    Returns:
        List of potential duplicate pairs
    """
    print(f"🔍 Checking for potential duplicates (threshold: {threshold})...", file=sys.stderr)

    result = client.table('documents').select('id, title, embedding, created_at').order('created_at', desc=True).limit(200).execute()
    docs = result.data

    issues = []

    # Simple duplicate check by title first
    titles = {}
    for doc in docs:
        title = doc['title'].strip().lower()
        if title in titles:
            issues.append({
                'type': 'exact_title',
                'doc1_id': titles[title]['id'],
                'doc1_title': titles[title]['title'],
                'doc1_created_at': titles[title]['created_at'],
                'doc2_id': doc['id'],
                'doc2_title': doc['title'],
                'doc2_created_at': doc['created_at'],
                'similarity': 1.0
            })
        else:
            titles[title] = doc

    print(f"  Found {len(issues)} potential duplicates", file=sys.stderr)
    return issues


def find_old_unused_docs(client, days: int = 365, db_name: str = None) -> List[Dict]:
    """
    Find old documents that haven't been accessed

    Args:
        client: Supabase client
        days: Days threshold
        db_name: Database name

    Returns:
        List of old unused documents
    """
    print(f"🔍 Checking for old unused documents (>{days} days)...", file=sys.stderr)

    cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()

    result = client.table('documents').select('id, title, created_at, updated_at').lt('updated_at', cutoff_date).execute()
    docs = result.data

    print(f"  Found {len(docs)} old documents", file=sys.stderr)
    return docs


def generate_quality_report(
    client,
    db_name: str = None,
    include_duplicates: bool = True,
    duplicate_threshold: float = 0.9,
    old_days: int = 365
) -> Dict:
    """
    Generate comprehensive data quality report

    Args:
        client: Supabase client
        db_name: Database name
        include_duplicates: Include duplicate check
        duplicate_threshold: Threshold for duplicates
        old_days: Days for old documents

    Returns:
        Quality report
    """
    print(f"\n{'='*80}")
    print(f"DATA QUALITY REPORT")
    if db_name:
        print(f"Database: {db_name}")
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*80}\n")

    # Collect all issues
    report = {
        'generated_at': datetime.now().isoformat(),
        'db_name': db_name or 'default',
        'issues': {}
    }

    # 1. Meaningless titles
    meaningless_titles = find_meaningless_titles(client, db_name)
    report['issues']['meaningless_titles'] = meaningless_titles

    # 2. Documents without tags
    no_tags = find_docs_without_tags(client, db_name)
    report['issues']['no_tags'] = no_tags

    # 3. Documents without embeddings
    no_embedding = find_docs_without_embedding(client, db_name)
    report['issues']['no_embedding'] = no_embedding

    # 4. Potential duplicates (optional, can be slow)
    if include_duplicates:
        duplicates = find_potential_duplicates(client, duplicate_threshold, db_name)
        report['issues']['potential_duplicates'] = duplicates
    else:
        report['issues']['potential_duplicates'] = []

    # 5. Old unused documents
    old_docs = find_old_unused_docs(client, old_days, db_name)
    report['issues']['old_unused'] = old_docs

    # Summary
    report['summary'] = {
        'total_issues': (
            len(meaningless_titles) +
            len(no_tags) +
            len(no_embedding) +
            len(report['issues']['potential_duplicates']) +
            len(old_docs)
        ),
        'meaningless_titles_count': len(meaningless_titles),
        'no_tags_count': len(no_tags),
        'no_embedding_count': len(no_embedding),
        'duplicates_count': len(report['issues']['potential_duplicates']),
        'old_unused_count': len(old_docs)
    }

    return report


def print_report(report: Dict, show_details: bool = True):
    """
    Print quality report to console

    Args:
        report: Quality report
        show_details: Show detailed issues
    """
    summary = report['summary']

    print(f"\n{'─'*80}")
    print(f"SUMMARY")
    print(f"{'─'*80}\n")

    print(f"Total Issues: {summary['total_issues']}")
    print(f"  • Meaningless Titles: {summary['meaningless_titles_count']}")
    print(f"  • Documents without Tags: {summary['no_tags_count']}")
    print(f"  • Documents without Embeddings: {summary['no_embedding_count']}")
    print(f"  • Potential Duplicates: {summary['duplicates_count']}")
    print(f"  • Old Unused Documents: {summary['old_unused_count']}")

    if show_details:
        # Meaningless titles
        if report['issues']['meaningless_titles']:
            print(f"\n{'─'*80}")
            print(f"MEANINGLESS TITLES ({len(report['issues']['meaningless_titles'])} issues)")
            print(f"{'─'*80}\n")

            for issue in report['issues']['meaningless_titles'][:10]:
                print(f"  • \"{issue['title']}\"")
                print(f"    ID: {issue['id']}")
                print(f"    Reasons: {', '.join(issue['reason'])}")
                print()

        # No tags
        if report['issues']['no_tags']:
            print(f"\n{'─'*80}")
            print(f"DOCUMENTS WITHOUT TAGS ({len(report['issues']['no_tags'])} issues)")
            print(f"{'─'*80}\n")

            for issue in report['issues']['no_tags'][:10]:
                print(f"  • \"{issue['title']}\"")
                print(f"    ID: {issue['id']}")
                print()

        # No embedding
        if report['issues']['no_embedding']:
            print(f"\n{'─'*80}")
            print(f"DOCUMENTS WITHOUT EMBEDDINGS ({len(report['issues']['no_embedding'])} issues)")
            print(f"{'─'*80}\n")

            for issue in report['issues']['no_embedding'][:10]:
                print(f"  • \"{issue['title']}\"")
                print(f"    ID: {issue['id']}")
                print()

        # Duplicates
        if report['issues']['potential_duplicates']:
            print(f"\n{'─'*80}")
            print(f"POTENTIAL DUPLICATES ({len(report['issues']['potential_duplicates'])} pairs)")
            print(f"{'─'*80}\n")

            for issue in report['issues']['potential_duplicates'][:10]:
                print(f"  • \"{issue['doc1_title']}\" ({issue['doc1_id']})")
                print(f"    vs")
                print(f"    \"{issue['doc2_title']}\" ({issue['doc2_id']})")
                print(f"    Similarity: {issue['similarity']*100:.1f}%")
                print()

    print(f"\n{'='*80}")
    print(f"RECOMMENDATIONS")
    print(f"{'='*80}\n")

    if summary['meaningless_titles_count'] > 0:
        print(f"  • Review and regenerate {summary['meaningless_titles_count']} meaningless titles")
    if summary['no_tags_count'] > 0:
        print(f"  • Add tags to {summary['no_tags_count']} documents")
    if summary['no_embedding_count'] > 0:
        print(f"  • Regenerate embeddings for {summary['no_embedding_count']} documents")
    if summary['duplicates_count'] > 0:
        print(f"  • Review and merge {summary['duplicates_count']} duplicate pairs")
    if summary['old_unused_count'] > 0:
        print(f"  • Archive or delete {summary['old_unused_count']} old unused documents")

    print()


# CLI interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate data quality report")
    parser.add_argument("--db-name", help="Database name (e.g., personal, company)")
    parser.add_argument("--no-duplicates", action="store_true", help="Skip duplicate check (faster)")
    parser.add_argument("--duplicate-threshold", type=float, default=0.9, help="Duplicate similarity threshold")
    parser.add_argument("--old-days", type=int, default=365, help="Days threshold for old documents")
    parser.add_argument("--json-output", help="Save report to JSON file")
    parser.add_argument("--brief", action="store_true", help="Show summary only")

    args = parser.parse_args()

    # Get client
    try:
        client = get_client(args.db_name)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Generate report
    try:
        report = generate_quality_report(
            client=client,
            db_name=args.db_name,
            include_duplicates=not args.no_duplicates,
            duplicate_threshold=args.duplicate_threshold,
            old_days=args.old_days
        )

        # Print report
        print_report(report, show_details=not args.brief)

        # Save to JSON if requested
        if args.json_output:
            with open(args.json_output, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            print(f"\n✓ Report saved to: {args.json_output}")

    except Exception as e:
        print(f"Error generating report: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
