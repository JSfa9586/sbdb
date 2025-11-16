"""
기존 문서 재분류 스크립트

모든 기존 문서에 대해 하이브리드 분류를 실행하고
needs_review 플래그 및 classification metadata를 업데이트
"""

import os
import sys
from datetime import datetime
from typing import Optional, Dict

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client
from test_classification_offline import classify_document_weighted
from llm_classifier import LLMClassifier


def extract_current_category(title: str) -> tuple:
    """제목에서 현재 카테고리와 순수 제목 추출"""

    if title.startswith('[') and ']' in title:
        end_idx = title.index(']')
        category = title[1:end_idx]
        title_without_prefix = title[end_idx+1:].strip()
        return category, title_without_prefix

    return None, title


def reclassify_document(doc: dict, llm_classifier: Optional[LLMClassifier] = None) -> Dict:
    """
    단일 문서 재분류

    Returns:
        {
            'new_category': str,
            'needs_review': bool,
            'review_reason': str,
            'classification_confidence': float,
            'classification_method': str,
            'new_title': str
        }
    """

    title = doc['title']
    content = doc.get('content', '')

    # 현재 카테고리 추출
    current_category, title_without_prefix = extract_current_category(title)

    # 키워드 분류
    keyword_result = classify_document_weighted(
        title, content,
        title_weight=3.0,
        content_weight=1.0,
        threshold=5.0
    )

    keyword_category = keyword_result.get('category')
    keyword_score = keyword_result.get('score', 0)

    # 메타데이터 초기화
    metadata = {
        'new_category': keyword_category,
        'needs_review': False,
        'review_reason': None,
        'classification_confidence': None,
        'classification_method': 'keyword',
        'new_title': f"[{keyword_category}] {title_without_prefix}" if keyword_category else title_without_prefix
    }

    # LLM Fallback 조건 확인
    use_llm = False

    # Condition 1: 키워드 score 낮음
    if keyword_score < 10:
        use_llm = True
        metadata['review_reason'] = f"키워드 매칭 약함 (score={keyword_score:.1f})"

    # LLM 분류 실행
    if use_llm and llm_classifier:
        try:
            llm_result = llm_classifier.classify(title, content[:2000])

            llm_category = llm_result.get('category')
            llm_confidence = llm_result.get('confidence', 0.0)

            # Condition 2: LLM confidence 낮음
            if llm_confidence < 0.9:
                metadata['needs_review'] = True
                if metadata['review_reason']:
                    metadata['review_reason'] += f" + LLM 신뢰도 낮음 ({llm_confidence:.2f})"
                else:
                    metadata['review_reason'] = f"LLM 신뢰도 낮음 ({llm_confidence:.2f})"

            # Condition 3: 키워드 ≠ LLM
            if keyword_category and llm_category and keyword_category != llm_category:
                metadata['needs_review'] = True
                if metadata['review_reason']:
                    metadata['review_reason'] += f" + 키워드({keyword_category})와 LLM({llm_category}) 불일치"
                else:
                    metadata['review_reason'] = f"키워드({keyword_category})와 LLM({llm_category}) 불일치"

            # Condition 4: 애매한 카테고리 조합
            ambiguous_pairs = [
                ('계약서', '보고서'), ('계약서', '계획'), ('계획', '보고서'),
                ('보고서', '계약서'), ('계획', '계약서'), ('보고서', '계획')
            ]
            if (keyword_category, llm_category) in ambiguous_pairs:
                metadata['needs_review'] = True
                if f"키워드({keyword_category})와 LLM({llm_category}) 불일치" not in (metadata['review_reason'] or ''):
                    if metadata['review_reason']:
                        metadata['review_reason'] += f" + {keyword_category} vs {llm_category} 구분 필요"
                    else:
                        metadata['review_reason'] = f"{keyword_category} vs {llm_category} 구분 필요"

            # LLM 결과 사용
            if llm_category:
                metadata['new_category'] = llm_category
                metadata['classification_confidence'] = llm_confidence
                metadata['classification_method'] = 'llm'
                metadata['new_title'] = f"[{llm_category}] {title_without_prefix}"

        except Exception as e:
            print(f"      ⚠️  LLM 분류 실패: {e}", file=sys.stderr)

    return metadata


def reclassify_all_documents(
    db_name: Optional[str] = None,
    dry_run: bool = False,
    limit: Optional[int] = None,
    yes: bool = False
):
    """모든 기존 문서 재분류"""

    print("\n" + "=" * 80, file=sys.stderr)
    print("기존 문서 재분류 시작", file=sys.stderr)
    print("=" * 80, file=sys.stderr)

    if dry_run:
        print("\nDRY-RUN 모드: 실제 DB 업데이트 없이 테스트만 수행", file=sys.stderr)

    # DB 클라이언트
    client = get_client(db_name)

    # LLM 분류기 초기화
    try:
        llm_classifier = LLMClassifier()
        print("LLM 분류기 초기화 완료", file=sys.stderr)
    except Exception as e:
        print(f"LLM 분류기 초기화 실패: {e}", file=sys.stderr)
        print("   키워드 분류만 사용합니다.", file=sys.stderr)
        llm_classifier = None

    # 모든 문서 조회
    print("\n문서 조회 중...", file=sys.stderr)

    query = client.table('documents').select('id, title, content, created_at').order('created_at', desc=True)

    if limit:
        query = query.limit(limit)

    result = query.execute()

    if not result.data:
        print("문서를 찾을 수 없습니다.", file=sys.stderr)
        return

    documents = result.data
    total_docs = len(documents)

    print(f"{total_docs}개 문서 로드 완료\n", file=sys.stderr)

    # 비용 추정
    if llm_classifier:
        estimated_llm_calls = int(total_docs * 0.35)  # 약 35% LLM 호출 예상
        estimated_cost = estimated_llm_calls * 0.00017  # 문서당 평균 비용

        print("예상 비용:", file=sys.stderr)
        print(f"   - 예상 LLM 호출: ~{estimated_llm_calls}회 ({estimated_llm_calls/total_docs*100:.1f}%)", file=sys.stderr)
        print(f"   - 예상 비용: ~${estimated_cost:.4f}\n", file=sys.stderr)

        if not dry_run and not yes:
            try:
                confirm = input("계속하시겠습니까? (y/n): ").strip().lower()
                if confirm != 'y':
                    print("\n취소되었습니다.", file=sys.stderr)
                    return
            except (UnicodeEncodeError, UnicodeDecodeError):
                print("자동으로 진행합니다...", file=sys.stderr)

    print("\n🚀 재분류 시작...\n", file=sys.stderr)

    # 통계
    stats = {
        'processed': 0,
        'needs_review': 0,
        'auto_confirmed': 0,
        'llm_used': 0,
        'keyword_only': 0,
        'errors': 0,
        'category_changed': 0,
        'total_cost': 0.0
    }

    # 문서별 처리
    for idx, doc in enumerate(documents, 1):
        doc_id = doc['id']
        title = doc['title']

        try:
            # 진행 상황 출력
            print(f"[{idx}/{total_docs}] {title[:60]}", file=sys.stderr)

            # 재분류
            metadata = reclassify_document(doc, llm_classifier)

            # 통계 업데이트
            stats['processed'] += 1

            if metadata['needs_review']:
                stats['needs_review'] += 1
                print(f"    ⚠️  검토 필요: {metadata['review_reason']}", file=sys.stderr)
            else:
                stats['auto_confirmed'] += 1

            if metadata['classification_method'] == 'llm':
                stats['llm_used'] += 1
            else:
                stats['keyword_only'] += 1

            # 카테고리 변경 확인
            current_category, _ = extract_current_category(title)
            if current_category != metadata['new_category']:
                stats['category_changed'] += 1
                print(f"    🔄 [{current_category}] → [{metadata['new_category']}]", file=sys.stderr)

            # DB 업데이트 (dry-run이 아닐 때만)
            if not dry_run:
                update_data = {
                    'title': metadata['new_title'],
                    'needs_review': metadata['needs_review'],
                    'review_reason': metadata['review_reason'],
                    'classification_confidence': metadata['classification_confidence'],
                    'classification_method': metadata['classification_method']
                }

                client.table('documents').update(update_data).eq('id', doc_id).execute()

        except Exception as e:
            stats['errors'] += 1
            print(f"    ❌ 오류: {e}", file=sys.stderr)
            continue

    # 최종 통계
    print("\n" + "=" * 80, file=sys.stderr)
    print("✅ 재분류 완료!", file=sys.stderr)
    print("=" * 80, file=sys.stderr)

    print(f"\n📊 처리 결과:", file=sys.stderr)
    print(f"   - 전체 문서: {total_docs}개", file=sys.stderr)
    print(f"   - 처리 완료: {stats['processed']}개", file=sys.stderr)
    print(f"   - 검토 필요: {stats['needs_review']}개 ({stats['needs_review']/total_docs*100:.1f}%)", file=sys.stderr)
    print(f"   - 자동 확정: {stats['auto_confirmed']}개 ({stats['auto_confirmed']/total_docs*100:.1f}%)", file=sys.stderr)
    print(f"   - 카테고리 변경: {stats['category_changed']}개", file=sys.stderr)
    print(f"   - 오류: {stats['errors']}개", file=sys.stderr)

    print(f"\n🤖 분류 방법:", file=sys.stderr)
    print(f"   - LLM 사용: {stats['llm_used']}개 ({stats['llm_used']/total_docs*100:.1f}%)", file=sys.stderr)
    print(f"   - 키워드만: {stats['keyword_only']}개 ({stats['keyword_only']/total_docs*100:.1f}%)", file=sys.stderr)

    if dry_run:
        print(f"\n⚠️  DRY-RUN 모드: 실제 DB는 변경되지 않았습니다.", file=sys.stderr)
    else:
        print(f"\n✅ DB 업데이트 완료", file=sys.stderr)

    print("\n💡 다음 단계:", file=sys.stderr)
    print(f"   1. 검토 필요 문서 확인:", file=sys.stderr)
    print(f"      python review_documents.py review", file=sys.stderr)
    print(f"   2. 검토 통계:", file=sys.stderr)
    print(f"      python review_documents.py stats", file=sys.stderr)

    print("\n" + "=" * 80, file=sys.stderr)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="기존 문서 재분류")
    parser.add_argument("--db-name", help="Database name")
    parser.add_argument("--dry-run", action="store_true", help="테스트 모드 (DB 업데이트 안 함)")
    parser.add_argument("--limit", type=int, help="처리할 문서 수 제한 (테스트용)")
    parser.add_argument("--yes", "-y", action="store_true", help="확인 없이 자동 실행")

    args = parser.parse_args()

    reclassify_all_documents(
        db_name=args.db_name,
        dry_run=args.dry_run,
        limit=args.limit,
        yes=args.yes
    )
