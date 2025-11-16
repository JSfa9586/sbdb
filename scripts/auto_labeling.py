"""
자동 라벨링 스크립트

CSV 파일의 각 문서를 분석하여 올바른 카테고리를 자동으로 판단
"""

import os
import sys
import csv
import re

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client


# 카테고리 판별 규칙
CATEGORY_RULES = {
    '계약서': {
        'title_keywords': ['계약서', '계약', '협약서', '협약', 'contract', 'agreement'],
        'content_keywords': ['용역계약', '갑', '을', '계약금', '계약기간', '발주처', '계약상대자', '사업자등록번호'],
        'priority': 1  # 최우선
    },
    '회의록': {
        'title_keywords': ['회의록', '회의', 'meeting'],
        'content_keywords': ['회의', '참석자', '안건', '논의사항', '결정사항'],
        'priority': 2
    },
    '규정': {
        'title_keywords': ['규정', '사규', '지침', '제도'],
        'content_keywords': ['제1조', '제2조', '제정', '개정', '시행일', '부칙'],
        'priority': 2
    },
    '보고서': {
        'title_keywords': ['보고서', '보고', 'report', '성과', '실적', '회사소개서', '현황'],
        'content_keywords': ['보고내용', '결과', '분석', '현황'],
        'priority': 3
    },
    '계획': {
        'title_keywords': ['계획서', '계획', 'plan', '기획', '전략'],
        'content_keywords': ['사업계획', '추진계획', '목표', '일정'],
        'priority': 3
    },
    '명세': {
        'title_keywords': ['명세서', 'specification', 'spec', '사양서'],
        'content_keywords': ['요구사항', '기술사양', '명세'],
        'priority': 3
    },
}


def auto_label_document(title: str, content_preview: str) -> tuple:
    """
    문서 자동 라벨링

    Returns:
        (category, confidence, notes)
    """
    title_lower = title.lower()
    content_lower = content_preview.lower()

    # 점수 계산
    scores = {}

    for category, rules in CATEGORY_RULES.items():
        score = 0
        matched_keywords = []

        # 제목 매칭 (가중치 높음)
        for keyword in rules['title_keywords']:
            if keyword.lower() in title_lower:
                score += 10
                matched_keywords.append(f"제목:{keyword}")

        # 내용 매칭
        for keyword in rules['content_keywords']:
            if keyword.lower() in content_lower:
                score += 1
                if len(matched_keywords) < 5:  # 최대 5개만 기록
                    matched_keywords.append(f"내용:{keyword}")

        if score > 0:
            scores[category] = {
                'score': score,
                'keywords': matched_keywords,
                'priority': rules['priority']
            }

    if not scores:
        return (None, 0, "키워드 매칭 없음")

    # 최고 점수 카테고리 선택
    best_category = max(scores.items(), key=lambda x: (x[1]['score'], -x[1]['priority']))
    category_name = best_category[0]
    category_info = best_category[1]

    # Confidence 계산 (1-5)
    # 10점 이상: 5 (매우 확실)
    # 5-9점: 4
    # 3-4점: 3
    # 1-2점: 2 (애매함)
    score = category_info['score']
    if score >= 10:
        confidence = 5
    elif score >= 5:
        confidence = 4
    elif score >= 3:
        confidence = 3
    else:
        confidence = 2

    notes = f"매칭: {', '.join(category_info['keywords'][:3])}"

    return (category_name, confidence, notes)


def auto_label_all_documents(input_csv: str, output_csv: str, db_name: str = None):
    """모든 문서 자동 라벨링"""

    print(f"\n📋 자동 라벨링 시작: {input_csv}", file=sys.stderr)

    # CSV 읽기
    documents = []
    with open(input_csv, 'r', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            documents.append(row)

    print(f"✓ {len(documents)}개 문서 로드\n", file=sys.stderr)

    # DB에서 전체 내용 가져오기 (content_preview가 부족한 경우)
    try:
        client = get_client(db_name)
        doc_ids = [doc['id'] for doc in documents]
        result = client.table('documents').select('id, content').in_('id', doc_ids).execute()

        full_contents = {}
        for doc in result.data:
            full_contents[doc['id']] = doc.get('content', '')[:500]  # 처음 500자만 사용

        print(f"✓ {len(full_contents)}개 문서 전체 내용 로드\n", file=sys.stderr)
    except Exception as e:
        print(f"⚠️  DB 접근 실패: {e}", file=sys.stderr)
        full_contents = {}

    # 자동 라벨링
    labeled_count = 0
    category_counts = {}

    print("🤖 자동 라벨링 실행...\n", file=sys.stderr)

    for doc in documents:
        doc_id = doc['id']
        title = doc['title_without_prefix']

        # 전체 내용 사용 (있으면)
        content = full_contents.get(doc_id, doc['content_preview'])

        # 자동 라벨링
        category, confidence, notes = auto_label_document(title, content)

        if category:
            doc['correct_category'] = category
            doc['confidence'] = str(confidence)
            doc['notes'] = notes
            labeled_count += 1
            category_counts[category] = category_counts.get(category, 0) + 1

            # 진행상황 출력
            conf_stars = "⭐" * confidence
            print(f"  {conf_stars:10s} [{category:8s}] {title[:60]}", file=sys.stderr)
        else:
            doc['correct_category'] = ''
            doc['confidence'] = ''
            doc['notes'] = notes
            print(f"  ❓         [UNKNOWN ] {title[:60]}", file=sys.stderr)

    # 결과 저장
    with open(output_csv, 'w', newline='', encoding='utf-8-sig') as f:
        fieldnames = ['id', 'title_without_prefix', 'current_category', 'content_preview',
                      'correct_category', 'confidence', 'notes']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(documents)

    print(f"\n✅ 자동 라벨링 완료!", file=sys.stderr)
    print(f"  - 총 문서: {len(documents)}개", file=sys.stderr)
    print(f"  - 라벨링 완료: {labeled_count}개 ({labeled_count/len(documents)*100:.1f}%)", file=sys.stderr)
    print(f"  - 미라벨: {len(documents) - labeled_count}개\n", file=sys.stderr)

    print(f"📊 카테고리별 분포:", file=sys.stderr)
    for category, count in sorted(category_counts.items(), key=lambda x: -x[1]):
        print(f"  - {category:8s}: {count:2d}개", file=sys.stderr)

    print(f"\n💾 출력 파일: {output_csv}", file=sys.stderr)
    print(f"📍 전체 경로: {os.path.abspath(output_csv)}", file=sys.stderr)

    print(f"\n💡 다음 단계:", file=sys.stderr)
    print(f"  1. {os.path.basename(output_csv)} 파일을 Excel/Sheets에서 열기", file=sys.stderr)
    print(f"  2. confidence가 낮은 문서(⭐⭐ 이하) 수동 검토", file=sys.stderr)
    print(f"  3. notes 열을 참고하여 라벨 수정", file=sys.stderr)
    print(f"  4. 완료 후 오프라인 테스트 실행:", file=sys.stderr)
    print(f"     python test_classification_offline.py {os.path.basename(output_csv)}", file=sys.stderr)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="문서 자동 라벨링")
    parser.add_argument("input_csv", help="입력 CSV 파일 (labeling_template_*.csv)")
    parser.add_argument("--output", help="출력 CSV 파일명 (기본: labeling_complete_TIMESTAMP.csv)")
    parser.add_argument("--db-name", help="Database name")

    args = parser.parse_args()

    # 출력 파일명 생성
    if args.output:
        output_csv = args.output
    else:
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_csv = f"labeling_complete_{timestamp}.csv"

    auto_label_all_documents(args.input_csv, output_csv, args.db_name)
