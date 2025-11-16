#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""단일 문서 검토 및 AI 카테고리 제안"""

import sys
import os
from datetime import datetime
from typing import Optional, Dict
import json

sys.path.insert(0, r'C:\Users\hjj_notebook\.claude\skills\sbdb\scripts')
from supabase_client_pool import get_client

try:
    from openai import OpenAI
    openai_client = OpenAI()
    OPENAI_AVAILABLE = True
except:
    OPENAI_AVAILABLE = False

sys.stdout.reconfigure(encoding='utf-8')


def suggest_category_with_llm(title: str, content: str) -> Dict[str, str]:
    """LLM을 사용하여 적절한 카테고리 제안"""

    if not OPENAI_AVAILABLE:
        return {
            "category": "문서",
            "reason": "OpenAI API 미사용"
        }

    content_preview = content[:1500] if len(content) > 1500 else content

    prompt = f"""다음 문서의 내용을 분석하여 적절한 카테고리를 **한 단어**로 제안해주세요.

문서 제목: {title}

문서 내용:
{content_preview}

요구사항:
1. 카테고리는 반드시 **한글 2-4글자**로 제안
2. 문서의 성격을 가장 잘 나타내는 명확한 단어 사용
3. 예시: 계약서, 회의록, 보고서, 규정, 매뉴얼, 계획, 명세, 제안, 연락처, 공문, 통보, 안내문, 지침, 인력, 현황 등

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
        return {
            "category": "문서",
            "reason": f"오류 발생: {str(e)}"
        }


def get_next_review_document(db_name: Optional[str] = None) -> Optional[Dict]:
    """다음 검토 문서 조회"""

    client = get_client(db_name)

    result = client.table('documents').select(
        'id, title, content, review_reason'
    ).eq('needs_review', True).order('created_at', desc=True).limit(1).execute()

    if not result.data:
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

    # AI 카테고리 제안
    suggestion = suggest_category_with_llm(title_without_prefix, doc['content'])

    return {
        'id': doc['id'],
        'title': title,
        'title_without_prefix': title_without_prefix,
        'current_category': current_category,
        'content': doc['content'],
        'review_reason': doc['review_reason'],
        'suggested_category': suggestion['category'],
        'suggestion_reason': suggestion['reason']
    }


def show_review_summary():
    """검토 진행 상황 표시"""
    client = get_client('company')

    total = client.table('documents').select('id', count='exact').execute().count
    pending = client.table('documents').select('id', count='exact').eq('needs_review', True).execute().count

    print(f"\n전체 문서: {total}개")
    print(f"검토 완료: {total - pending}개")
    print(f"검토 대기: {pending}개")


if __name__ == "__main__":
    print("=" * 80)
    print("📄 다음 검토 문서 조회 중...")
    print("=" * 80)

    show_review_summary()

    doc_info = get_next_review_document('company')

    if not doc_info:
        print("\n✅ 모든 문서 검토가 완료되었습니다!")
        sys.exit(0)

    print("\n" + "=" * 80)
    print(f"문서 ID: {doc_info['id']}")
    print(f"제목: {doc_info['title']}")
    if doc_info['current_category']:
        print(f"현재 카테고리: [{doc_info['current_category']}]")
    print(f"검토 이유: {doc_info['review_reason']}")
    print("=" * 80)

    print("\n내용 미리보기:")
    print("-" * 80)
    preview = doc_info['content'][:800]
    print(preview)
    if len(doc_info['content']) > 800:
        print("\n...")
    print("-" * 80)

    print(f"\n🤖 AI 제안 카테고리: [{doc_info['suggested_category']}]")
    print(f"📝 제안 이유: {doc_info['suggestion_reason']}")
    print("=" * 80)

    # JSON 형태로도 출력 (apply_category.py에서 사용하기 쉽게)
    print("\n# 적용 정보:")
    print(f"DOC_ID = '{doc_info['id']}'")
    print(f"CATEGORY = '{doc_info['suggested_category']}'")
    print(f"TITLE_WITHOUT_PREFIX = '{doc_info['title_without_prefix']}'")
