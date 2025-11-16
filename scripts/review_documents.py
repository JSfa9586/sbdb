"""
문서 분류 검토 도구

Human-in-the-loop 검토 시스템을 위한 CLI 도구
검토가 필요한 문서를 조회하고 올바른 카테고리로 수정
"""

import os
import sys
from datetime import datetime
from typing import Optional, List

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client


# 유효한 카테고리 목록
VALID_CATEGORIES = [
    '계약서',
    '회의록',
    '보고서',
    '규정',
    '매뉴얼',
    '계획',
    '명세',
    '제안'
]


def list_pending_reviews(db_name: Optional[str] = None, limit: int = 100):
    """검토 필요 문서 목록 조회"""

    client = get_client(db_name)

    print("\n" + "=" * 80, file=sys.stderr)
    print("🔍 검토 필요 문서 목록", file=sys.stderr)
    print("=" * 80, file=sys.stderr)

    # 검토 필요 문서 조회
    result = client.table('documents').select(
        'id, title, content, needs_review, review_reason, classification_confidence, classification_method, created_at'
    ).eq('needs_review', True).order('created_at', desc=True).limit(limit).execute()

    if not result.data:
        print("\n✅ 검토가 필요한 문서가 없습니다!", file=sys.stderr)
        return []

    docs = result.data
    print(f"\n📋 총 {len(docs)}개 문서가 검토 대기 중입니다.\n", file=sys.stderr)

    # 테이블 형식 출력
    print(f"{'번호':<4} {'제목':<50} {'검토 이유':<40} {'생성일':<20}", file=sys.stderr)
    print("-" * 115, file=sys.stderr)

    for idx, doc in enumerate(docs, 1):
        # 제목에서 prefix 추출
        title = doc['title']
        if len(title) > 47:
            title = title[:44] + "..."

        reason = doc.get('review_reason', '알 수 없음')
        if len(reason) > 37:
            reason = reason[:34] + "..."

        created = doc['created_at'][:19] if doc.get('created_at') else ''

        print(f"{idx:<4} {title:<50} {reason:<40} {created:<20}", file=sys.stderr)

    print("\n" + "=" * 80, file=sys.stderr)

    return docs


def show_document_details(doc: dict):
    """문서 상세 정보 출력"""

    print("\n" + "=" * 80, file=sys.stderr)
    print("📄 문서 상세 정보", file=sys.stderr)
    print("=" * 80, file=sys.stderr)

    # 제목에서 prefix 추출
    title = doc['title']
    current_category = None
    title_without_prefix = title

    if title.startswith('[') and ']' in title:
        end_idx = title.index(']')
        current_category = title[1:end_idx]
        title_without_prefix = title[end_idx+1:].strip()

    print(f"\n🔖 제목: {title}", file=sys.stderr)
    if current_category:
        print(f"📂 현재 카테고리: [{current_category}]", file=sys.stderr)

    print(f"🆔 ID: {doc['id']}", file=sys.stderr)
    print(f"⚠️  검토 이유: {doc.get('review_reason', '알 수 없음')}", file=sys.stderr)
    print(f"🤖 분류 방법: {doc.get('classification_method', '알 수 없음')}", file=sys.stderr)

    confidence = doc.get('classification_confidence')
    if confidence:
        print(f"📊 분류 신뢰도: {confidence:.2f}", file=sys.stderr)

    print(f"📅 생성일: {doc.get('created_at', '알 수 없음')}", file=sys.stderr)

    # 내용 미리보기
    content = doc.get('content', '')
    preview_length = 300
    if len(content) > preview_length:
        content_preview = content[:preview_length] + "..."
    else:
        content_preview = content

    print(f"\n📝 내용 미리보기:\n{'-' * 80}", file=sys.stderr)
    print(content_preview, file=sys.stderr)
    print("-" * 80, file=sys.stderr)

    print("\n" + "=" * 80, file=sys.stderr)

    return current_category, title_without_prefix


def update_document_category(
    doc_id: str,
    new_category: str,
    reviewed_by: str = "사용자",
    db_name: Optional[str] = None
) -> bool:
    """문서 카테고리 업데이트"""

    client = get_client(db_name)

    # 먼저 현재 문서 조회
    result = client.table('documents').select('title').eq('id', doc_id).execute()

    if not result.data:
        print(f"❌ 문서를 찾을 수 없습니다: {doc_id}", file=sys.stderr)
        return False

    current_title = result.data[0]['title']

    # 제목에서 prefix 제거
    title_without_prefix = current_title
    if current_title.startswith('[') and ']' in current_title:
        end_idx = current_title.index(']')
        title_without_prefix = current_title[end_idx+1:].strip()

    # 새 제목 생성
    new_title = f"[{new_category}] {title_without_prefix}"

    # 업데이트
    try:
        client.table('documents').update({
            'title': new_title,
            'needs_review': False,
            'reviewed_at': datetime.now().isoformat(),
            'reviewed_by': reviewed_by,
            'classification_method': 'manual'
        }).eq('id', doc_id).execute()

        print(f"\n✅ 문서가 업데이트되었습니다!", file=sys.stderr)
        print(f"   새 제목: {new_title}", file=sys.stderr)
        return True

    except Exception as e:
        print(f"\n❌ 업데이트 실패: {e}", file=sys.stderr)
        return False


def skip_review(doc_id: str, db_name: Optional[str] = None) -> bool:
    """검토 건너뛰기 (현재 분류 유지)"""

    client = get_client(db_name)

    try:
        client.table('documents').update({
            'needs_review': False,
            'reviewed_at': datetime.now().isoformat(),
            'reviewed_by': '사용자',
            'review_reason': '검토 생략 (현재 분류 유지)'
        }).eq('id', doc_id).execute()

        print("\n✅ 현재 분류를 유지하고 검토를 완료했습니다.", file=sys.stderr)
        return True

    except Exception as e:
        print(f"\n❌ 업데이트 실패: {e}", file=sys.stderr)
        return False


def interactive_review(db_name: Optional[str] = None):
    """대화형 검토 모드"""

    print("\n" + "=" * 80, file=sys.stderr)
    print("🔍 대화형 문서 검토 모드", file=sys.stderr)
    print("=" * 80, file=sys.stderr)

    # 검토 필요 문서 조회
    docs = list_pending_reviews(db_name, limit=100)

    if not docs:
        return

    print("\n💡 검토 진행 방법:", file=sys.stderr)
    print("   - 문서 번호 입력: 해당 문서 상세 보기", file=sys.stderr)
    print("   - 'q' 또는 'quit': 종료", file=sys.stderr)
    print("   - 'r' 또는 'refresh': 목록 새로고침\n", file=sys.stderr)

    while True:
        try:
            choice = input("\n📌 문서 번호를 선택하세요 (또는 q/r): ").strip().lower()

            if choice in ['q', 'quit']:
                print("\n👋 검토 종료", file=sys.stderr)
                break

            if choice in ['r', 'refresh']:
                docs = list_pending_reviews(db_name, limit=100)
                if not docs:
                    break
                continue

            # 문서 번호 선택
            try:
                idx = int(choice) - 1
                if idx < 0 or idx >= len(docs):
                    print("❌ 잘못된 번호입니다.", file=sys.stderr)
                    continue
            except ValueError:
                print("❌ 숫자를 입력하세요.", file=sys.stderr)
                continue

            selected_doc = docs[idx]

            # 문서 상세 정보 출력
            current_category, title_without_prefix = show_document_details(selected_doc)

            # 카테고리 선택
            print("\n📂 올바른 카테고리를 선택하세요:", file=sys.stderr)
            for i, cat in enumerate(VALID_CATEGORIES, 1):
                marker = "✓" if cat == current_category else " "
                print(f"  {i}. {marker} {cat}", file=sys.stderr)
            print(f"  s. 현재 분류 유지 (검토 완료)", file=sys.stderr)
            print(f"  b. 뒤로가기", file=sys.stderr)

            category_choice = input("\n선택: ").strip().lower()

            if category_choice == 'b':
                continue

            if category_choice == 's':
                # 현재 분류 유지
                if skip_review(selected_doc['id'], db_name):
                    # 목록에서 제거
                    docs.pop(idx)
                    if not docs:
                        print("\n🎉 모든 문서 검토가 완료되었습니다!", file=sys.stderr)
                        break
                continue

            # 카테고리 번호 선택
            try:
                cat_idx = int(category_choice) - 1
                if cat_idx < 0 or cat_idx >= len(VALID_CATEGORIES):
                    print("❌ 잘못된 번호입니다.", file=sys.stderr)
                    continue
            except ValueError:
                print("❌ 숫자를 입력하세요.", file=sys.stderr)
                continue

            new_category = VALID_CATEGORIES[cat_idx]

            # 확인
            print(f"\n🔄 [{current_category}] → [{new_category}]로 변경하시겠습니까? (y/n): ", end='', file=sys.stderr)
            confirm = input().strip().lower()

            if confirm == 'y':
                if update_document_category(selected_doc['id'], new_category, db_name=db_name):
                    # 목록에서 제거
                    docs.pop(idx)
                    if not docs:
                        print("\n🎉 모든 문서 검토가 완료되었습니다!", file=sys.stderr)
                        break
            else:
                print("❌ 취소되었습니다.", file=sys.stderr)

        except KeyboardInterrupt:
            print("\n\n👋 검토 중단", file=sys.stderr)
            break
        except Exception as e:
            print(f"\n❌ 오류 발생: {e}", file=sys.stderr)
            continue


def show_statistics(db_name: Optional[str] = None):
    """검토 통계 표시"""

    client = get_client(db_name)

    print("\n" + "=" * 80, file=sys.stderr)
    print("📊 검토 통계", file=sys.stderr)
    print("=" * 80, file=sys.stderr)

    # 전체 문서 수
    result = client.table('documents').select('id', count='exact').execute()
    total_docs = result.count

    # 검토 필요 문서 수
    result = client.table('documents').select('id', count='exact').eq('needs_review', True).execute()
    pending_reviews = result.count

    # 검토 완료 문서 수
    result = client.table('documents').select('id', count='exact').is_not('reviewed_at', 'null').execute()
    completed_reviews = result.count

    # 분류 방법별 통계
    result = client.table('documents').select('classification_method').execute()

    method_counts = {}
    for doc in result.data:
        method = doc.get('classification_method', 'unknown')
        method_counts[method] = method_counts.get(method, 0) + 1

    print(f"\n📈 전체 문서: {total_docs}개", file=sys.stderr)
    print(f"⏳ 검토 대기: {pending_reviews}개 ({pending_reviews/total_docs*100:.1f}%)", file=sys.stderr)
    print(f"✅ 검토 완료: {completed_reviews}개", file=sys.stderr)

    print(f"\n📂 분류 방법별:", file=sys.stderr)
    for method, count in sorted(method_counts.items(), key=lambda x: -x[1]):
        percentage = count / total_docs * 100 if total_docs > 0 else 0
        print(f"  - {method:20s}: {count:4d}개 ({percentage:5.1f}%)", file=sys.stderr)

    print("\n" + "=" * 80, file=sys.stderr)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="문서 분류 검토 도구")
    parser.add_argument("--db-name", help="Database name")

    subparsers = parser.add_subparsers(dest='command', help='명령어')

    # list 명령
    list_parser = subparsers.add_parser('list', help='검토 필요 문서 목록')
    list_parser.add_argument('--limit', type=int, default=100, help='최대 문서 수')

    # review 명령 (대화형)
    review_parser = subparsers.add_parser('review', help='대화형 검토 시작')

    # update 명령
    update_parser = subparsers.add_parser('update', help='특정 문서 카테고리 업데이트')
    update_parser.add_argument('--doc-id', required=True, help='문서 ID')
    update_parser.add_argument('--category', required=True, choices=VALID_CATEGORIES, help='새 카테고리')

    # stats 명령
    stats_parser = subparsers.add_parser('stats', help='검토 통계 표시')

    args = parser.parse_args()

    if args.command == 'list':
        list_pending_reviews(args.db_name, args.limit)

    elif args.command == 'review':
        interactive_review(args.db_name)

    elif args.command == 'update':
        update_document_category(args.doc_id, args.category, db_name=args.db_name)

    elif args.command == 'stats':
        show_statistics(args.db_name)

    else:
        # 기본: 대화형 검토
        interactive_review(args.db_name)
