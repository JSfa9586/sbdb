"""
31개 계약서 문서 추출 및 라벨링 템플릿 생성

Phase 2.5: Ground Truth 구축을 위한 스크립트
- 31개 계약서 문서를 Supabase에서 추출
- 수동 라벨링을 위한 CSV 템플릿 생성
- 문서 내용 미리보기 포함
"""

import os
import sys
import csv
from datetime import datetime

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client

# Phase 1에서 식별된 31개 계약서 문서 ID
CONTRACT_DOCUMENT_IDS = [
    # 미분류 문서 (12개)
    "여기에 Phase 1 분석 결과의 ID를 입력",

    # 오분류 문서 (19개)
    # [보고서]로 분류된 계약서 (6개)
    # [명세]로 분류된 계약서 (6개)
    # [계획]으로 분류된 계약서 (3개)
    # [규정]으로 분류된 계약서 (3개)
    # [회의록]으로 분류된 계약서 (1개)
]


def extract_documents_for_labeling(db_name: str = None):
    """31개 문서를 추출하여 라벨링 CSV 생성"""

    # Get client
    try:
        client = get_client(db_name)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print("📊 31개 계약서 문서 추출 중...\n", file=sys.stderr)

    # 모든 문서 조회 (ID 리스트가 없으므로 패턴으로 검색)
    # 제목 또는 내용에 "계약" 키워드가 있는 문서
    result = client.table('documents').select(
        'id, title, content, created_at'
    ).or_(
        'title.ilike.%계약%,content.ilike.%계약%'
    ).execute()

    documents = result.data

    if not documents:
        print("⚠️  계약서 관련 문서를 찾을 수 없습니다.", file=sys.stderr)
        return

    print(f"✓ {len(documents)}개 문서 발견\n", file=sys.stderr)

    # 현재 분류 상태 확인을 위해 제목의 prefix 추출
    for doc in documents:
        title = doc['title']
        if title.startswith('[') and ']' in title:
            prefix_end = title.index(']')
            doc['current_category'] = title[1:prefix_end]
            doc['title_without_prefix'] = title[prefix_end+2:].strip()
        else:
            doc['current_category'] = 'UNCLASSIFIED'
            doc['title_without_prefix'] = title

        # 내용 미리보기 (처음 200자)
        content = doc.get('content', '')
        doc['content_preview'] = content[:200] + ('...' if len(content) > 200 else '')

    # CSV 파일 생성
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = f"labeling_template_{timestamp}.csv"

    with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'id',
            'title_without_prefix',
            'current_category',
            'content_preview',
            'correct_category',  # 수동 입력란
            'confidence',  # 수동 입력란 (1-5)
            'notes'  # 수동 입력란
        ])

        writer.writeheader()

        for doc in documents:
            writer.writerow({
                'id': doc['id'],
                'title_without_prefix': doc['title_without_prefix'],
                'current_category': doc['current_category'],
                'content_preview': doc['content_preview'],
                'correct_category': '',  # 수동으로 입력
                'confidence': '',  # 1(낮음) ~ 5(높음)
                'notes': ''  # 특이사항
            })

    print(f"✓ 라벨링 템플릿 생성 완료: {output_file}\n", file=sys.stderr)
    print(f"📋 라벨링 방법:", file=sys.stderr)
    print(f"  1. Excel이나 Google Sheets에서 {output_file} 열기", file=sys.stderr)
    print(f"  2. 각 문서의 'correct_category' 열에 올바른 카테고리 입력", file=sys.stderr)
    print(f"     - 계약서, 회의록, 보고서, 규정, 매뉴얼, 계획, 명세, 제안", file=sys.stderr)
    print(f"  3. 'confidence' 열에 확신도 입력 (1-5)", file=sys.stderr)
    print(f"  4. 'notes' 열에 특이사항 기록 (선택사항)", file=sys.stderr)
    print(f"  5. 완료 후 'labeling_complete_{timestamp}.csv'로 저장\n", file=sys.stderr)

    # 통계 출력
    from collections import Counter
    category_counts = Counter(doc['current_category'] for doc in documents)

    print("📊 현재 분류 상태:", file=sys.stderr)
    for category, count in sorted(category_counts.items(), key=lambda x: -x[1]):
        print(f"  - {category}: {count}개", file=sys.stderr)

    print(f"\n💾 출력 파일: {output_file}", file=sys.stderr)
    print(f"📍 전체 경로: {os.path.abspath(output_file)}", file=sys.stderr)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="31개 계약서 문서 추출 및 라벨링 템플릿 생성"
    )
    parser.add_argument("--db-name", help="Database name (e.g., personal, company)")

    args = parser.parse_args()

    extract_documents_for_labeling(args.db_name)
