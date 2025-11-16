"""
오프라인 분류 테스트 스크립트

Phase 2.5: Ground Truth 데이터로 가중치 시스템 정확도 검증
- 실제 DB 변경 없이 로컬에서 테스트
- 다양한 가중치 조합 실험
- 정확도, 정밀도, 재현율 계산
"""

import os
import sys
import csv
import re
from collections import defaultdict
from typing import Dict, List, Tuple, Optional

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client


# Phase 2 Plan에서 제안된 확장된 DOC_TYPE_PATTERNS
DOC_TYPE_PATTERNS = {
    '계약서': {
        'core_keywords': [
            '계약서', '계약', '협약서', '협약', '약정서',
            'contract', 'agreement', 'mou',
            '용역계약', '물품계약', '공사계약', '임대차계약',
            '고용계약', '근로계약', '비밀유지계약', 'nda'
        ],
        'support_keywords': [
            '갑', '을', '계약금', '계약기간', '계약조건',
            '서명', '날인', '당사자', '쌍방',
            '제1조', '본 계약', '계약체결'
        ],
        'core_weight': 5,
        'support_weight': 2
    },
    '회의록': {
        'core_keywords': [
            '회의록', '미팅록', 'meeting minutes',
            '회의결과', '회의내용'
        ],
        'support_keywords': [
            '회의', '미팅', 'meeting', '참석자', '안건',
            '논의사항', '결정사항', '토의', '회의일시'
        ],
        'core_weight': 5,
        'support_weight': 1
    },
    '보고서': {
        'core_keywords': [
            '보고서', 'report', '결과보고서', '진행보고서',
            '실적보고서', '분석보고서', '평가보고서'
        ],
        'support_keywords': [
            '보고내용', '보고일자', '결과분석', '향후계획',
            '추진실적', '성과', '분석결과'
        ],
        'core_weight': 5,
        'support_weight': 2
    },
    '규정': {
        'core_keywords': [
            '규정', '규칙', '사규', '제도', '지침서',
            'regulation', 'rule', '운영규정', '관리규정',
            '시행규칙', '세칙'
        ],
        'support_keywords': [
            '제정', '개정', '시행일', '부칙',
            '제1장', '제1절', '준수사항'
        ],
        'core_weight': 5,
        'support_weight': 2
    },
    '매뉴얼': {
        'core_keywords': [
            '매뉴얼', '가이드', 'guide', 'manual', '설명서',
            '사용자매뉴얼', '운영매뉴얼', '업무매뉴얼',
            '절차서', '작업지침서'
        ],
        'support_keywords': [
            '사용방법', '작동방법', '절차', '단계',
            'step', '따라하기', '실행방법'
        ],
        'core_weight': 5,
        'support_weight': 2
    },
    '계획': {
        'core_keywords': [
            '계획서', 'plan', '기획서', '전략서',
            '사업계획서', '추진계획', '실행계획서'
        ],
        'support_keywords': [
            '계획', '기획', '전략', '목표', '추진방향',
            '일정', '로드맵', 'roadmap', '마일스톤'
        ],
        'core_weight': 5,
        'support_weight': 1
    },
    '명세': {
        'core_keywords': [
            '명세서', 'specification', 'spec',
            '기술명세서', '요구사항명세서', '사양서',
            '상세명세'
        ],
        'support_keywords': [
            '사양', '스펙', '요구사항', 'requirements',
            '기술사양', '제품사양'
        ],
        'core_weight': 5,
        'support_weight': 2
    },
    '제안': {
        'core_keywords': [
            '제안서', 'proposal', '제안요청서', 'rfp',
            '사업제안서', '기술제안서'
        ],
        'support_keywords': [
            '제안', '제안내용', '제안배경', '제안목적',
            '제안사항'
        ],
        'core_weight': 5,
        'support_weight': 1
    }
}


def normalize_text(text: str) -> str:
    """텍스트 정규화: 소문자 변환, 다중 공백 제거"""
    return re.sub(r'\s+', ' ', text.lower().strip())


def word_boundary_match(keyword: str, text: str) -> bool:
    """단어 경계 인식 매칭"""
    pattern = r'(?:^|[^가-힣a-z0-9])' + re.escape(keyword) + r'(?:$|[^가-힣a-z0-9])'
    return bool(re.search(pattern, text))


def count_word_boundary_matches(keyword: str, text: str) -> int:
    """단어 경계 인식 매칭 횟수 계산"""
    pattern = r'(?:^|[^가-힣a-z0-9])' + re.escape(keyword) + r'(?:$|[^가-힣a-z0-9])'
    return len(re.findall(pattern, text))


def classify_document_weighted(
    title: str,
    content: str,
    patterns: Dict = DOC_TYPE_PATTERNS,
    title_weight: float = 2.0,
    content_weight: float = 1.0,
    threshold: float = 5.0
) -> Dict:
    """
    가중치 기반 문서 분류

    Args:
        title: 문서 제목
        content: 문서 내용
        patterns: 카테고리별 키워드 패턴
        title_weight: 제목 가중치 배수
        content_weight: 내용 가중치 배수
        threshold: 최소 점수 임계값

    Returns:
        {
            'category': '카테고리명',
            'score': 점수,
            'all_scores': {카테고리: 점수},
            'classified': True/False
        }
    """
    # 텍스트 정규화
    title_normalized = normalize_text(title)
    content_normalized = normalize_text(content)

    # 카테고리별 점수 계산
    scores = {}

    for doc_type, pattern_dict in patterns.items():
        score = 0

        # 핵심 키워드 매칭
        for keyword in pattern_dict['core_keywords']:
            keyword_normalized = normalize_text(keyword)

            # 제목에서 발견
            if word_boundary_match(keyword_normalized, title_normalized):
                score += pattern_dict['core_weight'] * title_weight

            # 내용에서 발견 (빈도 고려, 최대 3회)
            content_count = count_word_boundary_matches(keyword_normalized, content_normalized)
            if content_count > 0:
                score += pattern_dict['core_weight'] * min(content_count, 3) * content_weight

        # 보조 키워드 매칭
        for keyword in pattern_dict['support_keywords']:
            keyword_normalized = normalize_text(keyword)

            # 제목에서 발견
            if word_boundary_match(keyword_normalized, title_normalized):
                score += pattern_dict['support_weight'] * title_weight

            # 내용에서 발견 (빈도 고려, 최대 2회)
            content_count = count_word_boundary_matches(keyword_normalized, content_normalized)
            if content_count > 0:
                score += pattern_dict['support_weight'] * min(content_count, 2) * content_weight

        scores[doc_type] = score

    # 최고 점수 카테고리 선택
    if not scores:
        return {
            'category': None,
            'score': 0,
            'all_scores': {},
            'classified': False,
            'reason': 'No patterns available'
        }

    max_score = max(scores.values())

    # 최소 임계값 체크
    if max_score < threshold:
        return {
            'category': None,
            'score': max_score,
            'all_scores': scores,
            'classified': False,
            'reason': f'Score {max_score:.2f} below threshold {threshold}'
        }

    # 동점 처리 (우선순위)
    PRIORITY_ORDER = ['계약서', '규정', '보고서', '명세', '계획', '매뉴얼', '제안', '회의록']

    top_categories = [cat for cat, score in scores.items() if score == max_score]

    if len(top_categories) > 1:
        # 우선순위 순서대로 선택
        for priority_cat in PRIORITY_ORDER:
            if priority_cat in top_categories:
                selected_category = priority_cat
                break
        else:
            selected_category = top_categories[0]
    else:
        selected_category = top_categories[0]

    return {
        'category': selected_category,
        'score': max_score,
        'all_scores': scores,
        'classified': True,
        'reason': 'Success'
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


def test_classification(
    ground_truth_csv: str,
    db_name: str = None,
    title_weight: float = 2.0,
    content_weight: float = 1.0,
    threshold: float = 5.0
) -> Dict:
    """
    분류 정확도 테스트

    Returns:
        {
            'accuracy': 전체 정확도,
            'precision': 카테고리별 정밀도,
            'recall': 카테고리별 재현율,
            'results': 상세 결과 리스트,
            'confusion_matrix': 혼동 행렬
        }
    """
    print(f"\n📊 Ground Truth 로드: {ground_truth_csv}", file=sys.stderr)
    ground_truth = load_ground_truth(ground_truth_csv)

    if not ground_truth:
        print("⚠️  라벨링된 데이터가 없습니다.", file=sys.stderr)
        return None

    print(f"✓ {len(ground_truth)}개 문서 로드\n", file=sys.stderr)

    # 문서 내용 가져오기
    doc_ids = [gt['id'] for gt in ground_truth]
    contents = fetch_document_contents(db_name, doc_ids)

    # 분류 실행
    results = []
    confusion_matrix = defaultdict(lambda: defaultdict(int))

    print("🔍 분류 테스트 실행...\n", file=sys.stderr)

    for gt in ground_truth:
        doc_id = gt['id']
        title = gt['title']
        content = contents.get(doc_id, '')
        correct_category = gt['correct_category']

        # 분류 실행
        prediction = classify_document_weighted(
            title=title,
            content=content,
            title_weight=title_weight,
            content_weight=content_weight,
            threshold=threshold
        )

        predicted_category = prediction['category'] or 'UNCLASSIFIED'

        # 결과 저장
        is_correct = predicted_category == correct_category

        results.append({
            'doc_id': doc_id,
            'title': title,
            'true_category': correct_category,
            'pred_category': predicted_category,
            'score': prediction['score'],
            'correct': is_correct,
            'confidence': gt['confidence']
        })

        # 혼동 행렬 업데이트
        confusion_matrix[correct_category][predicted_category] += 1

        # 진행상황 출력
        status = "✓" if is_correct else "✗"
        print(f"  {status} {title[:50]:50s} | 정답: {correct_category:8s} | 예측: {predicted_category:8s} | 점수: {prediction['score']:.1f}", file=sys.stderr)

    # 메트릭 계산
    total = len(results)
    correct = sum(r['correct'] for r in results)
    accuracy = correct / total * 100 if total > 0 else 0

    # 카테고리별 메트릭
    categories = set(gt['correct_category'] for gt in ground_truth)
    precision_per_category = {}
    recall_per_category = {}

    for category in categories:
        # True Positives
        tp = sum(1 for r in results if r['true_category'] == category and r['pred_category'] == category)

        # False Positives
        fp = sum(1 for r in results if r['true_category'] != category and r['pred_category'] == category)

        # False Negatives
        fn = sum(1 for r in results if r['true_category'] == category and r['pred_category'] != category)

        # Precision & Recall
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
        'params': {
            'title_weight': title_weight,
            'content_weight': content_weight,
            'threshold': threshold
        }
    }


def print_report(metrics: Dict):
    """테스트 결과 리포트 출력"""
    print("\n" + "=" * 80, file=sys.stderr)
    print("📊 분류 테스트 결과", file=sys.stderr)
    print("=" * 80, file=sys.stderr)

    # 파라미터
    params = metrics['params']
    print(f"\n⚙️  파라미터:", file=sys.stderr)
    print(f"  - 제목 가중치: {params['title_weight']}", file=sys.stderr)
    print(f"  - 내용 가중치: {params['content_weight']}", file=sys.stderr)
    print(f"  - 최소 임계값: {params['threshold']}", file=sys.stderr)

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


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="오프라인 분류 정확도 테스트"
    )
    parser.add_argument("ground_truth_csv", help="라벨링 완료된 CSV 파일 경로")
    parser.add_argument("--db-name", help="Database name")
    parser.add_argument("--title-weight", type=float, default=2.0, help="제목 가중치 (기본: 2.0)")
    parser.add_argument("--content-weight", type=float, default=1.0, help="내용 가중치 (기본: 1.0)")
    parser.add_argument("--threshold", type=float, default=5.0, help="최소 임계값 (기본: 5.0)")

    args = parser.parse_args()

    # 테스트 실행
    metrics = test_classification(
        ground_truth_csv=args.ground_truth_csv,
        db_name=args.db_name,
        title_weight=args.title_weight,
        content_weight=args.content_weight,
        threshold=args.threshold
    )

    if metrics:
        # 리포트 출력
        print_report(metrics)

        # 목표 달성 여부 체크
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

        print("\n💡 가중치 조정 제안:", file=sys.stderr)
        print("  - 정확도가 낮으면: --threshold 값을 낮춰보세요 (예: 3.0)", file=sys.stderr)
        print("  - 미분류가 많으면: --threshold 값을 낮춰보세요", file=sys.stderr)
        print("  - 제목 기반 분류를 강화하려면: --title-weight 값을 높이세요 (예: 3.0)", file=sys.stderr)
