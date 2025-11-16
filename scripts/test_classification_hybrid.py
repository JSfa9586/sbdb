"""
하이브리드 분류 테스트 스크립트

키워드 기반 분류 + LLM Fallback
- 키워드 점수가 낮으면 GPT-4o-mini로 재분류
- 비용 추적 및 정확도 측정
"""

import os
import sys
import csv
from collections import defaultdict
from typing import Dict, List, Optional

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client
from test_classification_offline import (
    classify_document_weighted,
    DOC_TYPE_PATTERNS,
    normalize_text,
    word_boundary_match,
    count_word_boundary_matches
)

# LLM 분류기 임포트
try:
    from llm_classifier import LLMClassifier
    LLM_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  LLM 분류기를 사용할 수 없습니다: {e}", file=sys.stderr)
    print(f"   OpenAI 패키지를 설치하세요: pip install openai", file=sys.stderr)
    LLM_AVAILABLE = False


def classify_document_hybrid(
    title: str,
    content: str,
    llm_classifier: Optional[LLMClassifier] = None,
    keyword_threshold: float = 5.0,
    llm_fallback_threshold: float = 10.0,
    title_weight: float = 3.0,
    content_weight: float = 1.0
) -> Dict:
    """
    하이브리드 분류: 키워드 + LLM Fallback

    Args:
        title: 문서 제목
        content: 문서 내용
        llm_classifier: LLM 분류기 인스턴스
        keyword_threshold: 키워드 분류 최소 임계값
        llm_fallback_threshold: LLM fallback 사용 임계값 (이 점수 미만이면 LLM 호출)
        title_weight: 제목 가중치
        content_weight: 내용 가중치

    Returns:
        {
            'category': '카테고리명',
            'score': 점수,
            'method': 'keyword' or 'llm' or 'hybrid',
            'llm_used': True/False,
            'llm_cost': 비용 (USD),
            'reasoning': '분류 근거'
        }
    """
    # Step 1: 키워드 기반 분류
    keyword_result = classify_document_weighted(
        title=title,
        content=content,
        title_weight=title_weight,
        content_weight=content_weight,
        threshold=keyword_threshold
    )

    # Step 2: 키워드 점수가 충분히 높으면 바로 반환
    if keyword_result['classified'] and keyword_result['score'] >= llm_fallback_threshold:
        return {
            'category': keyword_result['category'],
            'score': keyword_result['score'],
            'method': 'keyword',
            'llm_used': False,
            'llm_cost': 0.0,
            'reasoning': f"Keyword score {keyword_result['score']:.1f} >= {llm_fallback_threshold}"
        }

    # Step 3: LLM Fallback (점수가 낮거나 미분류)
    if llm_classifier and LLM_AVAILABLE:
        llm_result = llm_classifier.classify(title, content)

        # LLM 분류 성공
        if llm_result['category']:
            # LLM 신뢰도를 점수로 변환 (0.0~1.0 → 0~30 scale)
            llm_score_equivalent = llm_result['confidence'] * 30

            return {
                'category': llm_result['category'],
                'score': llm_score_equivalent,
                'method': 'llm',
                'llm_used': True,
                'llm_cost': llm_result['cost_estimate'],
                'reasoning': llm_result['reasoning'],
                'llm_confidence': llm_result['confidence']
            }

    # Step 4: LLM도 실패하면 키워드 결과 반환 (미분류일 수 있음)
    return {
        'category': keyword_result.get('category'),
        'score': keyword_result.get('score', 0),
        'method': 'keyword_fallback',
        'llm_used': llm_classifier is not None,
        'llm_cost': 0.0,
        'reasoning': keyword_result.get('reason', 'Low confidence')
    }


def load_ground_truth(csv_path: str) -> List[Dict]:
    """라벨링 완료된 CSV 파일 로드"""
    ground_truth = []

    with open(csv_path, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)

        for row in reader:
            # correct_category가 입력된 행만 사용
            if row.get('correct_category', '').strip():
                ground_truth.append({
                    'id': row['id'],
                    'title': row['title_without_prefix'],
                    'correct_category': row['correct_category'].strip(),
                    'confidence': int(row['confidence']) if row.get('confidence', '').strip() else 0,
                    'notes': row.get('notes', '')
                })

    return ground_truth


def fetch_document_contents(db_name: str, doc_ids: List[str]) -> Dict[str, str]:
    """문서 내용 가져오기"""
    try:
        client = get_client(db_name)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    result = client.table('documents').select('id, content').in_('id', doc_ids).execute()

    contents = {}
    for doc in result.data:
        contents[doc['id']] = doc.get('content', '')

    return contents


def test_hybrid_classification(
    ground_truth_csv: str,
    db_name: str = None,
    use_llm: bool = True,
    llm_api_key: Optional[str] = None,
    llm_fallback_threshold: float = 10.0
) -> Dict:
    """
    하이브리드 분류 정확도 테스트

    Returns:
        테스트 결과 및 메트릭
    """
    print(f"\n📊 Ground Truth 로드: {ground_truth_csv}", file=sys.stderr)
    ground_truth = load_ground_truth(ground_truth_csv)

    if not ground_truth:
        print("⚠️  라벨링된 데이터가 없습니다.", file=sys.stderr)
        return None

    print(f"✓ {len(ground_truth)}개 문서 로드\n", file=sys.stderr)

    # LLM 분류기 초기화
    llm_classifier = None
    if use_llm and LLM_AVAILABLE:
        try:
            llm_classifier = LLMClassifier(api_key=llm_api_key)
            print(f"✓ LLM 분류기 초기화 완료 (모델: {llm_classifier.model})", file=sys.stderr)
            print(f"  - LLM Fallback 임계값: {llm_fallback_threshold}점 미만", file=sys.stderr)
            print(f"  - 예상 LLM 호출 대상: 점수 < {llm_fallback_threshold}인 문서\n", file=sys.stderr)
        except Exception as e:
            print(f"⚠️  LLM 분류기 초기화 실패: {e}", file=sys.stderr)
            print(f"   키워드 기반 분류만 사용합니다.\n", file=sys.stderr)
            use_llm = False

    # 문서 내용 가져오기
    doc_ids = [gt['id'] for gt in ground_truth]
    contents = fetch_document_contents(db_name, doc_ids)

    # 분류 실행
    results = []
    confusion_matrix = defaultdict(lambda: defaultdict(int))
    total_llm_cost = 0.0
    llm_call_count = 0

    print("🔍 하이브리드 분류 테스트 실행...\n", file=sys.stderr)

    for gt in ground_truth:
        doc_id = gt['id']
        title = gt['title']
        content = contents.get(doc_id, '')
        correct_category = gt['correct_category']

        # 하이브리드 분류 실행
        prediction = classify_document_hybrid(
            title=title,
            content=content,
            llm_classifier=llm_classifier,
            llm_fallback_threshold=llm_fallback_threshold
        )

        predicted_category = prediction['category'] or 'UNCLASSIFIED'
        is_correct = predicted_category == correct_category

        # LLM 사용 통계
        if prediction['llm_used'] and prediction['llm_cost'] > 0:
            llm_call_count += 1
            total_llm_cost += prediction['llm_cost']

        # 결과 저장
        results.append({
            'doc_id': doc_id,
            'title': title,
            'true_category': correct_category,
            'pred_category': predicted_category,
            'score': prediction['score'],
            'method': prediction['method'],
            'llm_used': prediction['llm_used'],
            'llm_cost': prediction.get('llm_cost', 0.0),
            'correct': is_correct,
            'confidence': gt['confidence']
        })

        # 혼동 행렬 업데이트
        confusion_matrix[correct_category][predicted_category] += 1

        # 진행상황 출력
        status = "✓" if is_correct else "✗"
        method_icon = "🤖" if prediction['method'] == 'llm' else "📝"
        print(
            f"  {status} {method_icon} {title[:50]:50s} | "
            f"정답: {correct_category:8s} | 예측: {predicted_category:8s} | "
            f"점수: {prediction['score']:.1f}",
            file=sys.stderr
        )

    # 메트릭 계산
    total = len(results)
    correct = sum(r['correct'] for r in results)
    accuracy = correct / total * 100 if total > 0 else 0

    # 카테고리별 메트릭
    categories = set(gt['correct_category'] for gt in ground_truth)
    precision_per_category = {}
    recall_per_category = {}

    for category in categories:
        tp = sum(1 for r in results if r['true_category'] == category and r['pred_category'] == category)
        fp = sum(1 for r in results if r['true_category'] != category and r['pred_category'] == category)
        fn = sum(1 for r in results if r['true_category'] == category and r['pred_category'] != category)

        precision = tp / (tp + fp) * 100 if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) * 100 if (tp + fn) > 0 else 0

        precision_per_category[category] = precision
        recall_per_category[category] = recall

    return {
        'accuracy': accuracy,
        'precision': precision_per_category,
        'recall': recall_per_category,
        'results': results,
        'confusion_matrix': dict(confusion_matrix),
        'llm_stats': {
            'calls': llm_call_count,
            'total_cost': total_llm_cost,
            'avg_cost_per_doc': total_llm_cost / total if total > 0 else 0,
            'llm_usage_rate': llm_call_count / total * 100 if total > 0 else 0
        },
        'params': {
            'use_llm': use_llm,
            'llm_fallback_threshold': llm_fallback_threshold,
            'title_weight': 3.0,
            'content_weight': 1.0
        }
    }


def print_hybrid_report(metrics: Dict):
    """하이브리드 테스트 결과 리포트 출력"""
    print("\n" + "=" * 80, file=sys.stderr)
    print("📊 하이브리드 분류 테스트 결과", file=sys.stderr)
    print("=" * 80, file=sys.stderr)

    # 파라미터
    params = metrics['params']
    print(f"\n⚙️  파라미터:", file=sys.stderr)
    print(f"  - LLM 사용: {'Yes' if params['use_llm'] else 'No'}", file=sys.stderr)
    if params['use_llm']:
        print(f"  - LLM Fallback 임계값: {params['llm_fallback_threshold']}점 미만", file=sys.stderr)
    print(f"  - 제목 가중치: {params['title_weight']}", file=sys.stderr)
    print(f"  - 내용 가중치: {params['content_weight']}", file=sys.stderr)

    # LLM 통계
    llm_stats = metrics['llm_stats']
    print(f"\n🤖 LLM 사용 통계:", file=sys.stderr)
    print(f"  - LLM 호출 횟수: {llm_stats['calls']}회 ({llm_stats['llm_usage_rate']:.1f}%)", file=sys.stderr)
    print(f"  - 총 비용: ${llm_stats['total_cost']:.6f}", file=sys.stderr)
    print(f"  - 문서당 평균 비용: ${llm_stats['avg_cost_per_doc']:.6f}", file=sys.stderr)

    # 전체 정확도
    print(f"\n🎯 전체 정확도: {metrics['accuracy']:.2f}%", file=sys.stderr)

    # 카테고리별 메트릭
    print(f"\n📈 카테고리별 성능:", file=sys.stderr)
    print(f"  {'카테고리':12s} | {'정밀도':>8s} | {'재현율':>8s} | {'F1 점수':>8s}", file=sys.stderr)
    print(f"  {'-' * 50}", file=sys.stderr)

    for category in sorted(metrics['precision'].keys()):
        precision = metrics['precision'][category]
        recall = metrics['recall'][category]
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

        print(f"  {category:12s} | {precision:7.2f}% | {recall:7.2f}% | {f1:7.2f}%", file=sys.stderr)

    # 혼동 행렬
    print(f"\n🔀 혼동 행렬:", file=sys.stderr)

    all_categories = sorted(set(
        list(metrics['confusion_matrix'].keys()) +
        [cat for row in metrics['confusion_matrix'].values() for cat in row.keys()]
    ))

    # 헤더
    print(f"  {'실제\\예측':12s}", end='', file=sys.stderr)
    for cat in all_categories:
        print(f" | {cat:8s}", end='', file=sys.stderr)
    print("", file=sys.stderr)
    print(f"  {'-' * (14 + 11 * len(all_categories))}", file=sys.stderr)

    # 행
    for true_cat in all_categories:
        print(f"  {true_cat:12s}", end='', file=sys.stderr)
        for pred_cat in all_categories:
            count = metrics['confusion_matrix'].get(true_cat, {}).get(pred_cat, 0)
            print(f" | {count:8d}", end='', file=sys.stderr)
        print("", file=sys.stderr)

    print("\n" + "=" * 80 + "\n", file=sys.stderr)

    # 승인 기준 체크
    print("✅ 승인 기준 체크:", file=sys.stderr)

    if metrics['accuracy'] >= 90:
        print(f"  ✓ 전체 정확도: {metrics['accuracy']:.2f}% >= 90%", file=sys.stderr)
    else:
        print(f"  ✗ 전체 정확도: {metrics['accuracy']:.2f}% < 90%", file=sys.stderr)

    if '계약서' in metrics['recall']:
        contract_recall = metrics['recall']['계약서']
        if contract_recall >= 85:
            print(f"  ✓ 계약서 재현율: {contract_recall:.2f}% >= 85%", file=sys.stderr)
        else:
            print(f"  ✗ 계약서 재현율: {contract_recall:.2f}% < 85%", file=sys.stderr)

    # 미분류율
    unclassified = sum(1 for r in metrics['results'] if r['pred_category'] == 'UNCLASSIFIED')
    unclassified_rate = unclassified / len(metrics['results']) * 100

    if unclassified_rate <= 10:
        print(f"  ✓ 미분류율: {unclassified_rate:.2f}% <= 10%", file=sys.stderr)
    else:
        print(f"  ✗ 미분류율: {unclassified_rate:.2f}% > 10%", file=sys.stderr)

    # 비용 효율성
    print(f"\n💰 비용 효율성:", file=sys.stderr)
    if llm_stats['total_cost'] > 0:
        cost_per_correct = llm_stats['total_cost'] / max(sum(r['correct'] for r in metrics['results']), 1)
        print(f"  - 정확한 분류당 비용: ${cost_per_correct:.6f}", file=sys.stderr)

        # 전체 204개 문서 재분류 시 예상 비용
        estimated_full_cost = llm_stats['avg_cost_per_doc'] * 204
        print(f"  - 전체 204개 문서 재분류 예상 비용: ${estimated_full_cost:.4f}", file=sys.stderr)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="하이브리드 분류 정확도 테스트 (키워드 + LLM Fallback)"
    )
    parser.add_argument("ground_truth_csv", help="라벨링 완료된 CSV 파일 경로")
    parser.add_argument("--db-name", help="Database name")
    parser.add_argument("--no-llm", action="store_true", help="LLM 사용 안함 (키워드만)")
    parser.add_argument("--api-key", help="OpenAI API 키")
    parser.add_argument("--llm-threshold", type=float, default=10.0,
                        help="LLM fallback 임계값 (기본: 10.0)")

    args = parser.parse_args()

    # 테스트 실행
    metrics = test_hybrid_classification(
        ground_truth_csv=args.ground_truth_csv,
        db_name=args.db_name,
        use_llm=not args.no_llm,
        llm_api_key=args.api_key,
        llm_fallback_threshold=args.llm_threshold
    )

    if metrics:
        # 리포트 출력
        print_hybrid_report(metrics)
