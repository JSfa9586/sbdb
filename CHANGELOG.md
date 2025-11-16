# SBDB Changelog

모든 주요 변경사항은 이 파일에 기록됩니다.

## [Unreleased]

### 2025-11-16 - 문서 검토 시스템 및 카테고리 관리 개선

#### 추가됨 (Added)
- **Human-in-the-loop 문서 검토 시스템**
  - `migrations/add_review_columns.sql`: 검토 관련 컬럼 추가
    - `needs_review`: 검토 필요 여부 플래그
    - `review_reason`: 검토가 필요한 이유
    - `classification_confidence`: 분류 신뢰도 점수 (0.0-1.0)
    - `reviewed_at`: 검토 완료 시간
    - `reviewed_by`: 검토자
    - `classification_method`: 분류 방법 (llm/manual/auto)

- **Multi-DB 지원**
  - `scripts/supabase_client_pool.py`: 다중 데이터베이스 연결 관리
  - Personal, Company, Default DB 지원
  - 동적 DB 전환 기능

- **검토 도구 (scripts/utilities/)**
  - `review_one.py`: 단일 문서 검토 도구
  - `smart_review.py`: LLM 기반 스마트 검토 시스템
    - GPT-4o-mini로 문서 내용 분석
    - 카테고리 자동 제안 및 이유 설명
    - 신뢰도 점수 제공
  - `comprehensive_category_analysis.py`: 전체 카테고리 일관성 분석
    - 제목 패턴별 카테고리 검증
    - 분할 문서 시리즈 일관성 체크
    - 불일치 패턴 자동 발견
  - `check_specific_categories.py`: 특정 카테고리 문서 상세 확인

- **문서 재분류 시스템**
  - `scripts/reclassify_existing_documents.py`: 기존 문서 자동 재분류
    - LLM 기반 카테고리 재평가
    - 신뢰도 기반 검토 플래그 설정
  - `scripts/migrate_add_review_columns.py`: 마이그레이션 스크립트

- **문서화**
  - `docs/REVIEW_SYSTEM_GUIDE.md`: 검토 시스템 사용 가이드
  - `docs/CATEGORY_MANAGEMENT.md`: 카테고리 관리 상세 가이드

#### 개선됨 (Improved)
- **LLM 분류 시스템 강화**
  - `scripts/llm_classifier.py`
    - 신뢰도 계산 로직 추가
    - 제목/내용 기반 종합 분석
    - 저품질 문서 자동 감지 (짧은 제목/내용)

- **검토 워크플로우 최적화**
  - 신뢰도 0.7 미만 → 자동 검토 플래그
  - 제목 10자 미만 → 검토 필요
  - 내용 100자 미만 → 검토 필요

- **카테고리 일관성 강화**
  - 패턴 기반 일괄 분류 지원
  - 시리즈 문서 일관성 검증
  - 유사어 통일 (예: 연락처 → 주소록)

#### 제거됨 (Removed)
- `edge-functions/` 폴더 (중복, supabase/functions/ 사용)
- 인코딩 깨진 한글 파일들

### 카테고리 표준화 (2025-11-16)

#### 표준 카테고리 목록
- **계약서** (59개, 28.9%): 계약 관련 모든 문서
- **회의록** (73개, 35.8%): 회의 기록
- **주소록** (31개, 15.2%): 연락처, 비상연락망
- **규정** (12개, 5.9%): 사규, 규정, 지침
- **보고서** (11개, 5.4%): 각종 보고서
- **소개서** (10개, 4.9%): 회사소개서, 사업소개서
- **발표자료** (6개, 2.9%): 사업계획 발표, 프레젠테이션
- **안내문** (2개, 1.0%): 공지, 안내

#### 일관성 개선 사례
1. **용역 계약서 통일**: 27개 문서 모두 [계약서]로 통일
2. **사규집 시리즈**: 11개 파트 모두 [규정]으로 통일
3. **발표자료 통일**: 사업계획 발표 6개 문서 [발표자료]로 통일
4. **주소록 통일**: 비상연락망, 합사 및 현장번호, 세광 주소록 등 31개 통일

### 기술 스택 (2025-11-16)

#### AI/ML
- OpenAI GPT-4o-mini: 문서 분류 및 카테고리 제안
- OpenAI text-embedding-3-small: 벡터 임베딩 (1536 차원)

#### 데이터베이스
- Supabase PostgreSQL: 문서 저장
- pgvector: 벡터 유사도 검색

#### 프로그래밍
- Python 3.13+
- TypeScript (Edge Functions)

## 이전 버전 (Before 2025-11-16)

### 초기 릴리스
- 기본 문서 저장 기능
- 하이브리드 검색 (키워드 + 벡터)
- 자동 제목/태그 추출
- 요약 생성
- OCR 지원 (Google Vision API)

---

## 버전 관리 규칙

이 프로젝트는 [Semantic Versioning](https://semver.org/)을 따릅니다.

- **추가됨 (Added)**: 새로운 기능
- **변경됨 (Changed)**: 기존 기능의 변경
- **폐기됨 (Deprecated)**: 곧 제거될 기능
- **제거됨 (Removed)**: 제거된 기능
- **수정됨 (Fixed)**: 버그 수정
- **보안 (Security)**: 보안 관련 변경
