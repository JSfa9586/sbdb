#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""특정 카테고리 문서 상세 조회"""

import sys
import os

sys.path.insert(0, r'C:\Users\hjj_notebook\.claude\skills\sbdb\scripts')
from supabase_client_pool import get_client

sys.stdout.reconfigure(encoding='utf-8')


def check_specific_categories(categories, db_name='company'):
    """특정 카테고리 문서 상세 조회"""

    client = get_client(db_name)

    for category in categories:
        print("=" * 80)
        print(f"📂 [{category}] 카테고리 문서 상세")
        print("=" * 80)

        # 해당 카테고리 문서 조회
        result = client.table('documents').select(
            'id, title, content, created_at'
        ).ilike('title', f'[{category}]%').order('created_at', desc=True).execute()

        if not result.data:
            print(f"\n❌ [{category}] 카테고리 문서가 없습니다.\n")
            continue

        docs = result.data

        print(f"\n총 {len(docs)}개 문서\n")

        for idx, doc in enumerate(docs, 1):
            title = doc['title']

            # 제목에서 prefix 제거
            title_without_prefix = title
            if title.startswith('[') and ']' in title:
                end_idx = title.index(']')
                title_without_prefix = title[end_idx+1:].strip()

            print(f"{idx}. {title_without_prefix}")
            print(f"   ID: {doc['id']}")
            print(f"   생성일: {doc['created_at'][:10]}")

            # 내용 미리보기
            content = doc['content']
            preview_length = 500
            preview = content[:preview_length].replace('\n', ' ')
            print(f"   내용 미리보기: {preview}...")
            print()

        print("=" * 80)
        print()


if __name__ == "__main__":
    # 계획, 제안 카테고리 확인
    check_specific_categories(['계획', '제안'], 'company')
