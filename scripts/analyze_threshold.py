"""
Threshold Analysis Script
Analyze search quality at different threshold values
"""

import os
import sys
import json
import argparse
from typing import List, Dict, Tuple

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from search_documents import search_documents
from supabase_client_pool import get_client


def analyze_threshold_quality(
    test_queries: List[Tuple[str, List[str]]],
    thresholds: List[float] = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7],
    db_name: str = None
) -> Dict:
    """
    Analyze search quality at different threshold values

    Args:
        test_queries: List of (query, expected_keywords) tuples
        thresholds: List of threshold values to test
        db_name: Database name

    Returns:
        Analysis results
    """
    results = {}

    print(f"\n{'='*80}")
    print(f"THRESHOLD ANALYSIS")
    print(f"{'='*80}\n")
    print(f"Test queries: {len(test_queries)}")
    print(f"Thresholds to test: {thresholds}")
    print(f"Database: {db_name or 'default'}\n")

    for threshold in thresholds:
        print(f"\n{'─'*80}")
        print(f"Testing threshold: {threshold}")
        print(f"{'─'*80}\n")

        total_results = 0
        relevant_results = 0
        total_expected = 0

        threshold_data = {
            'threshold': threshold,
            'queries': []
        }

        for query, expected_keywords in test_queries:
            print(f"  Query: \"{query}\"", file=sys.stderr)
            print(f"  Expected keywords: {expected_keywords}", file=sys.stderr)

            # Search with current threshold
            docs = search_documents(
                query=query,
                threshold=threshold,
                db_name=db_name
            )

            # Count relevant results
            found_count = len(docs)
            relevant_count = 0

            for doc in docs:
                # Check if any expected keyword is in title or content
                title_lower = doc.get('title', '').lower()
                content_lower = doc.get('content', '').lower()

                is_relevant = any(
                    keyword.lower() in title_lower or keyword.lower() in content_lower
                    for keyword in expected_keywords
                )

                if is_relevant:
                    relevant_count += 1

            total_results += found_count
            relevant_results += relevant_count
            total_expected += len(expected_keywords)

            # Calculate metrics for this query
            precision = relevant_count / found_count if found_count > 0 else 0
            recall = relevant_count / len(expected_keywords) if expected_keywords else 0
            f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0

            query_data = {
                'query': query,
                'found': found_count,
                'relevant': relevant_count,
                'precision': precision,
                'recall': recall,
                'f1': f1
            }

            threshold_data['queries'].append(query_data)

            print(f"    Found: {found_count}, Relevant: {relevant_count}", file=sys.stderr)
            print(f"    Precision: {precision:.2f}, Recall: {recall:.2f}, F1: {f1:.2f}", file=sys.stderr)

        # Calculate overall metrics
        overall_precision = relevant_results / total_results if total_results > 0 else 0
        overall_recall = relevant_results / total_expected if total_expected > 0 else 0
        overall_f1 = 2 * (overall_precision * overall_recall) / (overall_precision + overall_recall) \
            if (overall_precision + overall_recall) > 0 else 0

        threshold_data['overall'] = {
            'total_results': total_results,
            'relevant_results': relevant_results,
            'total_expected': total_expected,
            'precision': overall_precision,
            'recall': overall_recall,
            'f1': overall_f1
        }

        results[threshold] = threshold_data

        print(f"\n  Overall:")
        print(f"    Precision: {overall_precision:.2f}")
        print(f"    Recall: {overall_recall:.2f}")
        print(f"    F1 Score: {overall_f1:.2f}")

    return results


def print_summary(results: Dict):
    """
    Print analysis summary

    Args:
        results: Analysis results
    """
    print(f"\n\n{'='*80}")
    print(f"SUMMARY")
    print(f"{'='*80}\n")

    print(f"{'Threshold':<12} {'Precision':<12} {'Recall':<12} {'F1 Score':<12} {'Results':<12}")
    print(f"{'-'*80}")

    best_threshold = None
    best_f1 = 0

    for threshold, data in sorted(results.items()):
        overall = data['overall']
        precision = overall['precision']
        recall = overall['recall']
        f1 = overall['f1']
        total_results = overall['total_results']

        print(f"{threshold:<12.1f} {precision:<12.2f} {recall:<12.2f} {f1:<12.2f} {total_results:<12}")

        if f1 > best_f1:
            best_f1 = f1
            best_threshold = threshold

    print(f"\n✅ Best threshold: {best_threshold} (F1: {best_f1:.2f})")

    # Recommendations
    print(f"\n{'─'*80}")
    print(f"RECOMMENDATIONS")
    print(f"{'─'*80}\n")

    if best_threshold <= 0.2:
        print("  • Very low threshold → High recall but low precision")
        print("  • Use case: Exploratory search, broad coverage")
    elif best_threshold <= 0.3:
        print("  • Low-Medium threshold → Balanced recall/precision")
        print("  • Use case: General purpose search (CURRENT DEFAULT)")
        print("  • ✅ Current setting is appropriate")
    elif best_threshold <= 0.5:
        print("  • Medium threshold → Precision-focused")
        print("  • Use case: Finding highly relevant documents")
    else:
        print("  • High threshold → Very high precision, low recall")
        print("  • Use case: Exact match search, duplicates detection")

    print()


def get_search_log_analysis(db_name: str = None, days: int = 30) -> Dict:
    """
    Analyze search logs to understand real user behavior

    Args:
        db_name: Database name
        days: Days to analyze

    Returns:
        Analysis results
    """
    try:
        client = get_client(db_name)

        # Get search analytics
        result = client.rpc('get_search_analytics', {
            'p_days': days,
            'p_db_name': db_name
        }).execute()

        if result.data:
            analytics = result.data
            print(f"\n{'='*80}")
            print(f"SEARCH LOG ANALYSIS (Last {days} days)")
            print(f"{'='*80}\n")

            if analytics.get('summary'):
                summary = analytics['summary']
                print(f"Total searches: {summary.get('total_searches', 0)}")
                print(f"Unique queries: {summary.get('unique_queries', 0)}")
                print(f"Avg results per search: {summary.get('avg_results', 0):.2f}")
                print(f"No result rate: {summary.get('no_result_rate', 0):.2f}%")
                print(f"Avg similarity: {summary.get('avg_similarity', 0):.3f}")

            if analytics.get('no_result_queries'):
                print(f"\nTop queries with no results:")
                for q in analytics['no_result_queries'][:5]:
                    print(f"  • \"{q['query']}\" ({q['count']} times)")

            if analytics.get('low_quality_searches'):
                print(f"\nLow quality searches (similarity < 0.3):")
                for q in analytics['low_quality_searches'][:5]:
                    print(f"  • \"{q['query']}\" (avg similarity: {q['avg_similarity']:.3f})")

            return analytics
        else:
            print("No search log data available yet.")
            return {}

    except Exception as e:
        print(f"Error analyzing search logs: {e}", file=sys.stderr)
        return {}


# CLI interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze search threshold quality")
    parser.add_argument("--db-name", help="Database name (e.g., personal, company)")
    parser.add_argument("--test-file", help="JSON file with test queries")
    parser.add_argument("--log-analysis", action="store_true", help="Analyze search logs")
    parser.add_argument("--days", type=int, default=30, help="Days to analyze for search logs")
    parser.add_argument("--json-output", help="Save results to JSON file")

    args = parser.parse_args()

    # Default test queries if none provided
    default_test_queries = [
        ("사규집", ["사규집", "규정", "취업규칙"]),
        ("React 성능", ["React", "성능", "최적화"]),
        ("회의록", ["회의", "미팅", "회의록"]),
        ("프로젝트", ["프로젝트", "project"]),
        ("급여", ["급여", "연봉", "월급", "보수"]),
    ]

    test_queries = default_test_queries

    # Load test queries from file if provided
    if args.test_file:
        try:
            with open(args.test_file, 'r', encoding='utf-8') as f:
                test_data = json.load(f)
                test_queries = [(q['query'], q['expected']) for q in test_data]
        except Exception as e:
            print(f"Error loading test file: {e}", file=sys.stderr)
            sys.exit(1)

    # Run threshold analysis
    if not args.log_analysis:
        results = analyze_threshold_quality(
            test_queries=test_queries,
            db_name=args.db_name
        )

        print_summary(results)

        # Save to JSON if requested
        if args.json_output:
            with open(args.json_output, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            print(f"\n✓ Results saved to: {args.json_output}")

    # Run log analysis
    if args.log_analysis:
        get_search_log_analysis(db_name=args.db_name, days=args.days)
