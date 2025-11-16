#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LLM 기반 스마트 문서 검토 도우미"""

import sys
import os
from datetime import datetime
from typing import Optional, Dict, List
import json

# sbdb scripts 경로 추가
sys.path.insert(0, r'C:\Users\hjj_notebook\.claude\skills\sbdb\scripts')

from supabase_client_pool import get_client

# OpenAI API 사용 (카테고리 제안용)
try:
    from openai import OpenAI
    openai_client = OpenAI()
    OPENAI_AVAILABLE = True
except:
    OPENAI_AVAILABLE = False
    print("⚠️ OpenAI API를 사용할 수 없습니다. LLM 카테고리 제안 기능이 비활성화됩니다.")

# UTF-8 출력 설정
sys.stdout.reconfigure(encoding='utf-8')


def suggest_category_with_llm(title: str, content: str) -> Dict[str, str]:
    """LLM을 사용하여 적절한 카테고리 제안"""

    if not OPENAI_AVAILABLE:
        return {
            "category": "문서",
            "reason": "OpenAI API 미사용"
        }

    # 내용이 너무 길면 앞부분만 사용
    content_preview = content[:1500] if len(content) > 1500 else content

    prompt = f"""다음 문서의 내용을 분석하여 적절한 카테고리를 **한 단어**로 제안해주세요.

문서 제목: {title}

문서 내용:
{content_preview}

요구사항:
1. 카테고리는 반드시 **한글 2-4글자**로 제안
2. 문서의 성격을 가장 잘 나타내는 명확한 단어 사용
3. 예시: 계약서, 회의록, 보고서, 규정, 매뉴얼, 계획, 명세, 제안, 연락처, 공문, 통보, 안내문, 지침 등

JSON 형식으로 응답:
{{
  "category": "제안된 카테고리",
  "reason": "이 카테고리를 선택한 이유 (1-2문장)"
}}
"""

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "당신은 문서 분류 전문가입니다. 문서의 내용을 분석하여 적절한 카테고리를 제안합니다."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=200,
            response_format={"type": "json_object"}
        )

        result = json.loads(response.choices[0].message.content)
        return result

    except Exception as e:
        print(f"⚠️ LLM 카테고리 제안 실패: {e}")
        return {
            "category": "문서",
            "reason": f"오류 발생: {str(e)}"
        }


def get_existing_categories(db_name: Optional[str] = None) -> List[str]:
    """데이터베이스에서 기존 카테고리 목록 추출"""

    client = get_client(db_name)

    # 모든 문서의 제목에서 [카테고리] 패턴 추출
    result = client.table('documents').select('title').execute()

    categories = set()
    for doc in result.data:
        title = doc['title']
        if title.startswith('[') and ']' in title:
            end_idx = title.index(']')
            category = title[1:end_idx]
            categories.add(category)

    return sorted(list(categories))


def show_document_for_review(db_name: Optional[str] = None) -> Optional[Dict]:
    """검토할 문서 조회 및 카테고리 제안"""

    client = get_client(db_name)

    # 검토 필요 문서 조회
    result = client.table('documents').select(
        'id, title, content, review_reason, classification_confidence'
    ).eq('needs_review', True).order('created_at', desc=True).limit(1).execute()

    if not result.data:
        print("✅ 검토할 문서가 없습니다!")
        return None

    doc = result.data[0]

    # 현재 카테고리 추출
    title = doc['title']
    current_category = None
    title_without_prefix = title

    if title.startswith('[') and ']' in title:
        end_idx = title.index(']')
        current_category = title[1:end_idx]
        title_without_prefix = title[end_idx+1:].strip()

    print("\n" + "=" * 80)
    print("📄 검토 문서")
    print("=" * 80)
    print(f"ID: {doc['id']}")
    print(f"제목: {title}")
    if current_category:
        print(f"현재 카테고리: [{current_category}]")
    print(f"검토 이유: {doc['review_reason']}")
    print()
    print("내용 미리보기:")
    print("-" * 80)
    content_preview = doc['content'][:600]
    print(content_preview)
    if len(doc['content']) > 600:
        print("...")
    print("-" * 80)

    # LLM 카테고리 제안
    print("\n🤖 AI 카테고리 제안 중...")
    suggestion = suggest_category_with_llm(title_without_prefix, doc['content'])

    print(f"\n💡 제안된 카테고리: [{suggestion['category']}]")
    print(f"   이유: {suggestion['reason']}")

    # 기존 카테고리 목록 표시
    existing_categories = get_existing_categories(db_name)
    if existing_categories:
        print(f"\n📂 기존 카테고리 목록 ({len(existing_categories)}개):")
        # 5개씩 출력
        for i in range(0, len(existing_categories), 5):
            cats = existing_categories[i:i+5]
            print("   " + ", ".join(cats))

    print("\n" + "=" * 80)

    return {
        'id': doc['id'],
        'title': title,
        'title_without_prefix': title_without_prefix,
        'current_category': current_category,
        'suggested_category': suggestion['category'],
        'suggestion_reason': suggestion['reason']
    }


def update_document_category(
    doc_id: str,
    new_category: str,
    title_without_prefix: str,
    db_name: Optional[str] = None
) -> bool:
    """문서 카테고리 업데이트"""

    client = get_client(db_name)

    # 새 제목 생성
    new_title = f"[{new_category}] {title_without_prefix}"

    try:
        client.table('documents').update({
            'title': new_title,
            'needs_review': False,
            'reviewed_at': datetime.now().isoformat(),
            'reviewed_by': '사용자',
            'classification_method': 'manual'
        }).eq('id', doc_id).execute()

        print(f"\n✅ 문서가 업데이트되었습니다!")
        print(f"   새 제목: {new_title}")
        return True

    except Exception as e:
        print(f"\n❌ 업데이트 실패: {e}")
        return False


def skip_document(doc_id: str, db_name: Optional[str] = None) -> bool:
    """현재 분류 유지하고 검토 완료"""

    client = get_client(db_name)

    try:
        client.table('documents').update({
            'needs_review': False,
            'reviewed_at': datetime.now().isoformat(),
            'reviewed_by': '사용자',
            'review_reason': '검토 생략 (현재 분류 유지)'
        }).eq('id', doc_id).execute()

        print("\n✅ 현재 분류를 유지하고 검토를 완료했습니다.")
        return True

    except Exception as e:
        print(f"\n❌ 업데이트 실패: {e}")
        return False


def review_next_document(db_name: Optional[str] = None):
    """다음 문서 검토"""

    doc_info = show_document_for_review(db_name)

    if not doc_info:
        return False

    while True:
        print("\n🔹 선택하세요:")
        print(f"  1. AI 제안 수락 [{doc_info['suggested_category']}]")
        print(f"  2. 직접 카테고리 입력")
        print(f"  3. 현재 분류 유지 (검토 완료)")
        print(f"  q. 종료")

        choice = input("\n선택 (1/2/3/q): ").strip().lower()

        if choice == 'q':
            print("\n👋 검토 종료")
            return False

        elif choice == '1':
            # AI 제안 수락
            if update_document_category(
                doc_info['id'],
                doc_info['suggested_category'],
                doc_info['title_without_prefix'],
                db_name
            ):
                return True

        elif choice == '2':
            # 직접 입력
            custom_category = input("\n카테고리를 입력하세요 (2-10글자): ").strip()

            if not custom_category:
                print("❌ 카테고리를 입력해주세요.")
                continue

            if len(custom_category) < 2 or len(custom_category) > 10:
                print("❌ 카테고리는 2-10글자여야 합니다.")
                continue

            # 확인
            print(f"\n🔄 카테고리를 [{custom_category}]로 설정하시겠습니까? (y/n): ", end='')
            confirm = input().strip().lower()

            if confirm == 'y':
                if update_document_category(
                    doc_info['id'],
                    custom_category,
                    doc_info['title_without_prefix'],
                    db_name
                ):
                    return True

        elif choice == '3':
            # 현재 분류 유지
            if skip_document(doc_info['id'], db_name):
                return True

        else:
            print("❌ 잘못된 선택입니다.")


def main():
    """메인 함수"""

    db_name = 'company'

    print("\n" + "=" * 80)
    print("🔍 LLM 기반 스마트 문서 검토")
    print("=" * 80)

    # 검토 대기 문서 수 확인
    client = get_client(db_name)
    result = client.table('documents').select('id', count='exact').eq('needs_review', True).execute()
    pending_count = result.count

    print(f"\n📋 검토 대기 문서: {pending_count}개")

    if pending_count == 0:
        print("\n✅ 모든 문서 검토가 완료되었습니다!")
        return

    # 순차 검토
    reviewed = 0
    while True:
        print(f"\n{'='*80}")
        print(f"진행 상황: {reviewed}/{pending_count} 완료")
        print(f"{'='*80}")

        if not review_next_document(db_name):
            break

        reviewed += 1

        if reviewed >= pending_count:
            print("\n🎉 모든 문서 검토가 완료되었습니다!")
            break

        # 계속 진행 여부 확인
        print("\n다음 문서를 검토하시겠습니까? (y/n): ", end='')
        continue_review = input().strip().lower()

        if continue_review != 'y':
            print(f"\n📊 {reviewed}개 문서 검토 완료, {pending_count - reviewed}개 남음")
            break


if __name__ == "__main__":
    main()
