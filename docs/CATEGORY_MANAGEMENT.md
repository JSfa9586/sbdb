# SBDB 카테고리 관리 가이드

## 카테고리 시스템 개요

SBDB는 문서 제목에 `[카테고리]` prefix를 사용하여 문서를 분류합니다.

```
예시: [계약서] 2024년 용역 계약서
```

## 카테고리 자동 생성

### LLM 기반 카테고리 제안

`llm_classifier.py`의 `suggest_category()` 함수가 문서 내용을 분석하여 카테고리를 제안합니다:

```python
def suggest_category(title: str, content: str) -> Dict[str, Any]:
    """
    GPT-4o-mini를 사용하여 카테고리 제안

    Returns:
        {
            'category': str,          # 제안 카테고리
            'confidence': float,      # 신뢰도 (0.0-1.0)
            'reason': str            # 제안 이유
        }
    """
```

### 신뢰도 기반 검토 플래그

```python
# 낮은 신뢰도 → 검토 필요
if confidence < 0.7:
    needs_review = True
    review_reason = f"낮은 신뢰도 ({confidence:.2f})"
```

## 카테고리 표준

### 표준 카테고리 목록

현재 사용 중인 8개 카테고리:

| 카테고리 | 설명 | 예시 |
|---------|------|------|
| 계약서 | 계약 관련 문서 | 용역 계약서, 협약서 |
| 규정 | 사규, 규정, 지침 | 안전보건관리규정, 인사규정 |
| 발표자료 | 프레젠테이션 자료 | 사업계획 발표, 성과 보고 |
| 보고서 | 각종 보고서 | 분석 보고서, 연구 보고서 |
| 소개서 | 회사/사업 소개 | 회사소개서, 사업소개서 |
| 안내문 | 공지, 안내 | 노사협의회 안내, 행사 안내 |
| 주소록 | 연락처 정보 | 비상연락망, 직원 연락처 |
| 회의록 | 회의 기록 | 부서장 회의, 대표 회의 |

### 카테고리 네이밍 규칙

1. **한글 2-4글자** 사용
2. **명사형** 사용 (동사형 X)
3. **구체적이고 명확한** 이름
4. **일관성** 유지 (유사어 통일)

**좋은 예:**
- 계약서 ✅
- 회의록 ✅
- 주소록 ✅

**나쁜 예:**
- 계약 관련 문서들 ❌ (너무 김)
- 회의 ❌ (명사형이 아님)
- 연락처/주소록 ❌ (유사어 혼용)

## 카테고리 일관성 관리

### 1. 제목 패턴 기반 분류

동일한 제목 패턴을 가진 문서는 동일한 카테고리로 분류:

```python
# 예시: "용역" 키워드가 있는 문서
"S-DBC 조성사업 용역 계약서" → [계약서]
"격포항 정비공사 용역 변경계약서" → [계약서]
"부산항 신항 용역(운영시) 변경계약서" → [계약서]
```

### 2. 시리즈 문서 일관성

Part로 분할된 문서는 모두 동일한 카테고리:

```python
# 좋은 예
[계약서] TAEAN 해상교통안전성평가 - Part 1
[계약서] TAEAN 해상교통안전성평가 - Part 2
[계약서] TAEAN 해상교통안전성평가 - Part 3

# 나쁜 예
[계약서] 사규집 - Part 1
[규정] 사규집 - Part 2    # ❌ 불일치
[회의록] 사규집 - Part 3  # ❌ 불일치
```

### 3. 일관성 검증 도구

```bash
# 전체 일관성 분석
python scripts/utilities/comprehensive_category_analysis.py

# 출력 예시:
⚠️ [사규집] - 11개 파트
   [규정]: 6개
   [회의록]: 5개
   → 통일 필요
```

## 카테고리 변경 방법

### 1. 단일 문서 변경

```python
# update_document.py 사용
python scripts/update_document.py \
    --id <document_id> \
    --title "[새카테고리] 문서제목"
```

### 2. 패턴 기반 일괄 변경

특정 패턴의 문서들을 일괄 변경:

```python
#!/usr/bin/env python3
# batch_apply_category.py

def batch_apply_category(pattern, new_category, db_name='company'):
    """특정 패턴의 문서를 새 카테고리로 일괄 변경"""

    client = get_client(db_name)

    # 패턴 매칭 문서 조회
    result = client.table('documents').select(
        'id, title'
    ).ilike('title', f'%{pattern}%').execute()

    # 일괄 업데이트
    for doc in result.data:
        new_title = f"[{new_category}] {extract_title_without_prefix(doc['title'])}"

        client.table('documents').update({
            'title': new_title,
            'needs_review': False,
            'reviewed_at': datetime.now().isoformat(),
            'reviewed_by': '사용자',
            'classification_method': 'manual'
        }).eq('id', doc['id']).execute()
```

### 3. 검토 중 변경

`smart_review.py` 사용 시 실시간으로 카테고리 선택:

```bash
python scripts/utilities/smart_review.py

# 출력:
제안 카테고리: 주소록
기존 카테고리: [규정]

선택:
1) 제안 카테고리 적용
2) 기존 유지
3) 직접 입력
```

## 카테고리 재분류

### 전체 문서 재분류

기존 문서를 새로운 분류 기준으로 재분류:

```bash
python scripts/reclassify_existing_documents.py
```

**프로세스:**
1. 모든 문서의 제목/내용 분석
2. LLM으로 카테고리 제안
3. 신뢰도 계산
4. 낮은 신뢰도 문서는 `needs_review = true`
5. 검토 대기 상태로 전환

### 재분류 후 검토

```bash
# 1. 검토 필요한 문서 수 확인
python scripts/review_documents.py stats

# 2. 일관성 분석
python scripts/utilities/comprehensive_category_analysis.py

# 3. 패턴별 일괄 처리
python scripts/utilities/batch_apply_*.py

# 4. 최종 검증
python scripts/utilities/comprehensive_category_analysis.py
```

## 카테고리별 검색 최적화

### 카테고리 기반 필터링

```python
# 특정 카테고리 문서만 검색
result = client.table('documents').select('*').ilike(
    'title', '[계약서]%'
).execute()
```

### 하이브리드 검색

카테고리 + 내용 검색:

```python
# 1. 카테고리 필터
category_filter = "[계약서]%"

# 2. 내용 검색
search_results = hybrid_search(
    query="용역",
    category_filter=category_filter
)
```

## 모범 사례

### ✅ 좋은 사례

**일관된 패턴 분류:**
```
[주소록] 세광 주소록 - A팀
[주소록] 세광 주소록 - B팀
[주소록] 세광 주소록 - C팀
```

**시리즈 일관성:**
```
[규정] 사규집(2024.07 개정) - Part 1/11
[규정] 사규집(2024.07 개정) - Part 2/11
...
[규정] 사규집(2024.07 개정) - Part 11/11
```

**명확한 카테고리:**
```
[발표자료] 2023-24 성과와 계획 - Part 1
[발표자료] 2023-24 성과와 계획 - Part 2
```

### ❌ 나쁜 사례

**불일치:**
```
[계약서] 문서 - Part 1
[보고서] 문서 - Part 2   # ❌ 동일 시리즈인데 다른 카테고리
```

**모호한 카테고리:**
```
[문서] 계약서           # ❌ 너무 일반적
[기타] 회의록           # ❌ 의미 없음
```

**유사어 혼용:**
```
[연락처] 비상연락망
[주소록] 직원 연락처    # ❌ 연락처/주소록 통일 필요
```

## 문제 해결

### Q: 어떤 카테고리를 선택해야 할지 모르겠어요

**A**: `smart_review.py` 사용
- LLM이 문서 내용을 분석하여 가장 적절한 카테고리 제안
- 제안 이유도 함께 제공

### Q: 기존 카테고리로 분류하기 애매해요

**A**: 새 카테고리 생성
- 한글 2-4글자로 명확한 이름 선택
- 유사한 문서가 5개 이상이면 새 카테고리 생성 권장

### Q: 카테고리를 잘못 선택했어요

**A**: 언제든지 변경 가능
1. `update_document.py`로 단일 문서 수정
2. 또는 패턴 기반 일괄 수정 스크립트 작성

### Q: 일관성을 유지하는 방법이 있나요?

**A**: 정기적인 검증
1. 주 1회 `comprehensive_category_analysis.py` 실행
2. 불일치 패턴 발견 시 즉시 수정
3. 카테고리 가이드라인 문서화

## 참고 문서

- [REVIEW_SYSTEM_GUIDE.md](./REVIEW_SYSTEM_GUIDE.md) - 검토 시스템 사용 가이드
- [CHANGELOG.md](../CHANGELOG.md) - 카테고리 시스템 변경 이력
