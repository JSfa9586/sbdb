# SBDB 문서 검토 시스템 가이드

## 개요

SBDB의 문서 검토 시스템은 AI 자동 분류 후 사람이 검토하는 Human-in-the-loop 방식을 채택합니다.

## 검토 시스템 구성 요소

### 1. 데이터베이스 컬럼

```sql
-- documents 테이블에 추가된 검토 관련 컬럼
needs_review BOOLEAN DEFAULT true,              -- 검토 필요 여부
review_reason TEXT,                              -- 검토가 필요한 이유
classification_confidence FLOAT,                 -- 분류 신뢰도 (0.0-1.0)
reviewed_at TIMESTAMP,                           -- 검토 완료 시간
reviewed_by TEXT,                                -- 검토자
classification_method TEXT                       -- 분류 방법 (llm/manual/auto)
```

### 2. 검토 트리거 조건

다음 조건 중 하나라도 해당하면 `needs_review = true`:

- LLM 분류 신뢰도가 0.7 미만
- 제목이 너무 짧음 (10자 미만)
- 제목이 너무 일반적 (예: "문서", "파일")
- 내용이 너무 짧음 (100자 미만)

## 검토 도구

### 1. review_documents.py (대화형 검토 - CLI)

기본 대화형 검토 도구 (Windows 터미널 인코딩 이슈로 비추천)

```bash
python scripts/review_documents.py
```

### 2. review_one.py (단일 문서 검토)

**권장 방법**: 검토가 필요한 문서를 하나씩 출력

```bash
python scripts/utilities/review_one.py
```

**출력 내용:**
- 문서 ID, 제목, 생성일
- 카테고리 분류 (현재/제안)
- 분류 신뢰도 및 이유
- 내용 미리보기 (500자)
- 기존 카테고리 목록

**사용 후 조치:**
- `apply_category.py`로 카테고리 적용
- 또는 `skip_review.py`로 현재 카테고리 유지

### 3. smart_review.py (LLM 기반 스마트 검토)

**가장 강력한 도구**: GPT-4o-mini가 문서 내용을 분석하여 카테고리 제안

```bash
python scripts/utilities/smart_review.py
```

**특징:**
- 문서 내용 기반 카테고리 제안
- 기존 카테고리에 국한되지 않음
- 새로운 카테고리 생성 가능
- 제안 이유 설명

**예시 출력:**
```
제안 카테고리: 주소록
제안 이유: 문서에 직원 연락처 정보가 포함되어 있음
신뢰도: 0.95
```

### 4. comprehensive_category_analysis.py (전체 일관성 분석)

**문제 발견 도구**: 전체 문서의 카테고리 일관성 검사

```bash
python scripts/utilities/comprehensive_category_analysis.py
```

**분석 항목:**
- 제목 패턴별 카테고리 일관성
- Part로 분할된 문서 시리즈 일관성
- 카테고리 분포 통계
- 불일치 패턴 상세 보고

**출력 예시:**
```
⚠️ [용역] - 27개 문서
   [계약서]: 26개
   [보고서]: 1개
   → 통일 필요
```

### 5. check_specific_categories.py (특정 카테고리 확인)

특정 카테고리의 문서들을 상세히 확인

```bash
python scripts/utilities/check_specific_categories.py
```

**용도:**
- 특정 카테고리 문서 검증
- 잘못 분류된 문서 발견

## 검토 워크플로우

### 기본 워크플로우

```
1. 문서 저장 (save_document.py)
   ↓
2. LLM 자동 분류 (신뢰도 계산)
   ↓
3. needs_review 플래그 설정
   ↓
4. 검토 대기 상태
   ↓
5. 검토자가 review_one.py로 확인
   ↓
6. 카테고리 승인 또는 수정
   ↓
7. needs_review = false 설정
   ↓
8. 검토 완료
```

### 일괄 재분류 워크플로우

```
1. 기존 문서 재분류 (reclassify_existing_documents.py)
   ↓
2. 일관성 분석 (comprehensive_category_analysis.py)
   ↓
3. 불일치 패턴 발견
   ↓
4. 패턴별 일괄 수정 (batch_apply_*.py)
   ↓
5. 최종 검증 (comprehensive_category_analysis.py)
```

## 베스트 프랙티스

### 1. 정기적인 일관성 검사

주기적으로 전체 일관성 분석 실행:

```bash
python scripts/utilities/comprehensive_category_analysis.py
```

### 2. 패턴 기반 분류

유사한 제목 패턴의 문서들은 동일한 카테고리로 통일:

- "용역 계약서" → [계약서]
- "회사소개서" → [소개서]
- "비상연락망" → [주소록]

### 3. 시리즈 문서 일관성

Part로 분할된 문서는 모두 동일한 카테고리:

```
[계약서] 문서 - Part 1
[계약서] 문서 - Part 2
[계약서] 문서 - Part 3
```

### 4. 카테고리 네이밍

- **한글 2-4글자** 사용
- **명확하고 구체적인** 이름
- **일관성 있는** 네이밍 (예: "연락처" vs "주소록" 중 하나로 통일)

## 카테고리 가이드라인

### 추천 카테고리

- **계약서**: 계약 관련 모든 문서
- **규정**: 사규, 규정, 지침
- **발표자료**: 사업계획 발표, 프레젠테이션
- **보고서**: 각종 보고서, 분석 자료
- **소개서**: 회사소개서, 제안서
- **안내문**: 공지, 안내, 통보
- **주소록**: 연락처, 비상연락망
- **회의록**: 회의 기록

### 카테고리 선택 기준

1. **문서의 주요 목적**이 무엇인가?
2. **문서의 형식**이 무엇인가?
3. **비슷한 문서들**과 일관성이 있는가?

## 문제 해결

### Q: 검토가 필요한 문서가 너무 많아요

**A**: 패턴 분석 후 일괄 처리
1. `comprehensive_category_analysis.py`로 패턴 파악
2. 패턴별로 batch script 작성하여 일괄 처리

### Q: LLM이 잘못된 카테고리를 제안해요

**A**: 수동으로 수정 후 다른 유사 문서도 확인
1. 올바른 카테고리로 수정
2. `check_specific_categories.py`로 유사 문서 확인
3. 필요시 일괄 수정

### Q: 새로운 카테고리가 필요해요

**A**: `smart_review.py` 사용
- LLM이 문서 내용 기반으로 적절한 카테고리 제안
- 기존 카테고리에 없어도 새로 생성 가능

## 참고 문서

- [CATEGORY_MANAGEMENT.md](./CATEGORY_MANAGEMENT.md) - 카테고리 관리 상세 가이드
- [CHANGELOG.md](../CHANGELOG.md) - 검토 시스템 개선 이력
