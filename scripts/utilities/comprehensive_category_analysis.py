#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""전체 문서 카테고리 종합 분석"""

import sys
import os
from collections import defaultdict
import re

sys.path.insert(0, r'C:\Users\hjj_notebook\.claude\skills\sbdb\scripts')
from supabase_client_pool import get_client

sys.stdout.reconfigure(encoding='utf-8')


def comprehensive_analysis(db_name='company'):
    """전체 문서의 카테고리 일관성 종합 분석"""

    client = get_client(db_name)

    print("=" * 80)
    print("📊 전체 문서 카테고리 종합 분석")
    print("=" * 80)

    # 모든 문서 조회
    result = client.table('documents').select('id, title, created_at').execute()
    docs = result.data

    print(f"\n총 문서 수: {len(docs)}개\n")

    # 1. 카테고리 분포 확인
    print("=" * 80)
    print("📈 카테고리 분포")
    print("=" * 80)

    category_dist = defaultdict(int)
    category_docs = defaultdict(list)

    for doc in docs:
        title = doc['title']
        category = '없음'

        if title.startswith('[') and ']' in title:
            end_idx = title.index(']')
            category = title[1:end_idx]

        category_dist[category] += 1
        category_docs[category].append(doc)

    print()
    for category in sorted(category_dist.keys()):
        count = category_dist[category]
        percentage = (count / len(docs)) * 100
        print(f"  [{category:12s}]: {count:3d}개 ({percentage:5.1f}%)")

    # 2. 제목 패턴별 그룹화 및 일관성 검사
    print("\n" + "=" * 80)
    print("🔍 제목 패턴별 카테고리 일관성 검사")
    print("=" * 80)

    # 패턴 추출 함수
    def extract_pattern(title_without_prefix):
        """제목에서 주요 패턴 추출"""

        # Part/페이지 정보 제거
        base = title_without_prefix
        if ' - Part' in base:
            base = base.split(' - Part')[0]
        elif '(페이지' in base:
            base = base.split(' (페이지')[0]
        elif ' - ' in base and any(x in base for x in ['Part', '파트', '차']):
            parts = base.split(' - ')
            base = parts[0]

        # 특정 키워드 패턴
        patterns = [
            ('주소록', r'주소록'),
            ('비상연락망', r'비상연락망'),
            ('합사 및 현장번호', r'합사\s*및\s*현장번호'),
            ('인력연락처', r'인력연락처'),
            ('회사소개서', r'회사소개서'),
            ('TAEAN', r'TAEAN'),
            ('성과.*계획', r'성과.*계획'),
            ('사업계획.*발표', r'사업계획.*발표'),
            ('안전보건관리규정', r'안전보건관리규정'),
            ('취업규칙', r'취업규칙'),
            ('인사규정', r'인사규정'),
            ('보고서', r'보고서'),
            ('평가서', r'평가서'),
            ('검토서', r'검토서'),
            ('계획서', r'계획서'),
            ('제안서', r'제안서'),
            ('협약서', r'협약서'),
            ('용역', r'용역'),
            ('계약', r'계약'),
        ]

        for name, regex in patterns:
            if re.search(regex, base):
                return name

        # 연도 + 키워드 패턴
        year_match = re.match(r'(\d{4})년?\s*(.+)', base)
        if year_match:
            year, rest = year_match.groups()
            # 연도 제거한 나머지가 유사한지 확인
            rest_clean = re.sub(r'\s+', '', rest)
            if len(rest_clean) > 5:
                return f"{rest[:20]}"  # 연도 제외한 앞부분

        return None

    patterns = defaultdict(lambda: defaultdict(list))

    for doc in docs:
        title = doc['title']
        category = '없음'
        title_without_prefix = title

        if title.startswith('[') and ']' in title:
            end_idx = title.index(']')
            category = title[1:end_idx]
            title_without_prefix = title[end_idx+1:].strip()

        pattern = extract_pattern(title_without_prefix)

        if pattern:
            patterns[pattern][category].append({
                'title': title,
                'title_without_prefix': title_without_prefix,
                'id': doc['id']
            })

    # 일관성 검사 및 출력
    inconsistent_patterns = []

    print()
    for pattern in sorted(patterns.keys()):
        category_groups = patterns[pattern]
        total_docs = sum(len(docs_list) for docs_list in category_groups.values())

        # 카테고리가 2개 이상이면 불일치
        unique_categories = list(category_groups.keys())
        is_consistent = len(unique_categories) == 1

        status = "✅" if is_consistent else "⚠️"

        print(f"{status} [{pattern}] - {total_docs}개 문서")

        # 카테고리 분포 표시
        for cat in sorted(unique_categories):
            count = len(category_groups[cat])
            print(f"   [{cat}]: {count}개")

        if not is_consistent:
            inconsistent_patterns.append({
                'pattern': pattern,
                'categories': category_groups,
                'total': total_docs
            })

            # 샘플 문서 표시
            print("   샘플 문서:")
            for cat in sorted(unique_categories):
                sample = category_groups[cat][0]
                print(f"     [{cat}] {sample['title_without_prefix'][:50]}...")

        print()

    # 3. 불일치 패턴 상세 보고
    if inconsistent_patterns:
        print("=" * 80)
        print("⚠️ 카테고리 불일치 패턴 상세")
        print("=" * 80)
        print(f"\n총 {len(inconsistent_patterns)}개 패턴에서 불일치 발견\n")

        for item in inconsistent_patterns:
            print(f"\n📌 [{item['pattern']}] - {item['total']}개 문서")
            print("-" * 80)

            for cat, docs_list in sorted(item['categories'].items()):
                print(f"\n  [{cat}] - {len(docs_list)}개:")
                for doc in docs_list[:3]:  # 최대 3개만 표시
                    print(f"    - {doc['title_without_prefix']}")
                if len(docs_list) > 3:
                    print(f"    ... 외 {len(docs_list)-3}개")

        print("\n" + "=" * 80)
        print("💡 권장 조치")
        print("=" * 80)
        print("\n각 패턴별로 가장 적절한 카테고리를 선택하여 통일하세요:")
        for item in inconsistent_patterns:
            cats = list(item['categories'].keys())
            print(f"\n  [{item['pattern']}]")
            print(f"    현재: {', '.join(f'[{c}]({len(item['categories'][c])}개)' for c in cats)}")
            print(f"    → 통일 필요")

    else:
        print("=" * 80)
        print("✅ 모든 패턴이 일관성 있게 분류되어 있습니다!")
        print("=" * 80)

    # 4. Part로 분할된 문서 시리즈 검사
    print("\n" + "=" * 80)
    print("📑 분할 문서 시리즈 일관성 검사")
    print("=" * 80)

    series = defaultdict(list)

    for doc in docs:
        title = doc['title']

        if 'Part' in title or '페이지' in title or '파트' in title:
            # 카테고리 추출
            category = '없음'
            base_title = title

            if title.startswith('[') and ']' in title:
                end_idx = title.index(']')
                category = title[1:end_idx]
                base_title = title[end_idx+1:].strip()

            # 시리즈명 추출
            series_name = base_title
            if ' - Part' in series_name:
                series_name = series_name.split(' - Part')[0]
            elif '(페이지' in series_name:
                series_name = series_name.split(' (페이지')[0]
            elif ' - ' in series_name:
                parts = series_name.split(' - ')
                if any(x in parts[-1] for x in ['Part', '파트', '차']):
                    series_name = ' - '.join(parts[:-1])

            series[series_name].append({
                'title': title,
                'category': category
            })

    series_inconsistent = []

    print()
    for series_name, parts in sorted(series.items()):
        if len(parts) <= 1:
            continue

        categories = set(p['category'] for p in parts)
        is_consistent = len(categories) == 1

        status = "✅" if is_consistent else "⚠️"

        print(f"{status} [{series_name}] - {len(parts)}개 파트")

        if not is_consistent:
            series_inconsistent.append({
                'series': series_name,
                'parts': parts
            })

            for part in parts:
                print(f"   [{part['category']}] {part['title']}")
        else:
            print(f"   모두 [{parts[0]['category']}]")

        print()

    if series_inconsistent:
        print("=" * 80)
        print("⚠️ 시리즈 불일치 발견")
        print("=" * 80)
        print(f"\n{len(series_inconsistent)}개 시리즈에서 카테고리 불일치\n")

        for item in series_inconsistent:
            print(f"\n📌 {item['series']}")
            for part in item['parts']:
                print(f"  [{part['category']}] {part['title']}")

    print("\n" + "=" * 80)
    print("📊 분석 완료")
    print("=" * 80)


if __name__ == "__main__":
    comprehensive_analysis('company')
