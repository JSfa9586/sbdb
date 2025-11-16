# SBDB 시스템 고도화 업그레이드 가이드

이 가이드는 SBDB 시스템을 최신 고도화 버전으로 업그레이드하는 방법을 안내합니다.

## 📋 업그레이드 내용

### 신규 기능

1. **검색 로그 및 분석 시스템** ⭐ NEW
2. **Meaningless Title 감지 및 LLM 자동 생성** ⭐ NEW
3. **Threshold 분석 도구** ⭐ NEW
4. **검색 결과 품질 지표** 🟢🟡🔴 NEW
5. **스마트 태그 제안** 💡 NEW
6. **동의어 사전 및 쿼리 확장** 📚 NEW
7. **다단계 중복 감지** 🔍 IMPROVED
8. **제목 Prefix 자동화** [태그] NEW
9. **문서 버전 관리 시스템** 📦 NEW
10. **태그 계층 구조** 🌳 NEW
11. **데이터 품질 리포트** 📊 NEW

---

## 🚀 업그레이드 단계

### 1단계: 데이터베이스 스키마 업데이트

**중요**: 각 SQL 파일을 **순서대로** Supabase SQL Editor에서 실행하세요.

#### 1.1 검색 로그 시스템

```sql
-- Supabase SQL Editor에서 실행
-- 파일: C:\Users\hjj_notebook\.claude\skills\sbdb\supabase\search_analytics.sql
```

**주요 테이블/뷰:**
- `search_logs` - 검색 로그
- `search_no_results` - 결과 없는 검색어
- `search_popular_queries` - 인기 검색어
- `search_daily_stats` - 일간 통계

**주요 함수:**
- `log_search()` - 검색 로그 기록
- `get_search_analytics()` - 검색 분석
- `get_search_performance()` - 성능 모니터링
- `cleanup_old_search_logs()` - 로그 정리

#### 1.2 문서 버전 관리 시스템

```sql
-- Supabase SQL Editor에서 실행
-- 파일: C:\Users\hjj_notebook\.claude\skills\sbdb\supabase\version_management.sql
```

**주요 컬럼 추가:**
- `parent_id` - 부모 문서 ID
- `version_number` - 버전 번호
- `is_latest` - 최신 버전 여부
- `version_notes` - 버전 노트
- `superseded_at` - 대체된 시각

**주요 함수:**
- `create_new_version()` - 새 버전 생성
- `get_version_history()` - 버전 히스토리 조회
- `rollback_to_version()` - 버전 롤백
- `compare_versions()` - 버전 비교
- `cleanup_old_versions()` - 오래된 버전 정리

#### 1.3 태그 계층 구조

```sql
-- Supabase SQL Editor에서 실행
-- 파일: C:\Users\hjj_notebook\.claude\skills\sbdb\supabase\tag_hierarchy.sql
```

**새 테이블:**
- `tag_hierarchy` - 태그 부모-자식 관계

**주요 함수:**
- `create_tag_hierarchy()` - 계층 관계 생성
- `get_tag_descendants()` - 하위 태그 조회
- `get_tag_ancestors()` - 상위 태그 조회
- `search_documents_by_tag_hierarchy()` - 계층 검색
- `initialize_default_tag_hierarchy()` - 기본 계층 초기화

#### 1.4 기본 태그 계층 초기화 (선택사항)

```sql
-- 기본 태그 계층 구조 생성
SELECT initialize_default_tag_hierarchy();
```

이 명령은 다음 계층을 생성합니다:
- 회사문서 → 사규집, 회의록, 보고서, 공지사항
- 기술문서 → 코드, 매뉴얼, API
- 코드 → JavaScript, Python, React
- 인사 → 채용, 퇴사, 평가, 급여

---

### 2단계: 환경 변수 업데이트

`.env` 파일에 새 설정 추가:

```env
# 기존 설정 유지...

# 제목 자동 생성 (기본: true)
AUTO_GENERATE_TITLE=true

# Prefix 자동 추가 (기본: true)
AUTO_ADD_PREFIX=true

# 검색 로깅 (기본: true)
ENABLE_SEARCH_LOGGING=true

# OpenAI API Key (LLM 제목 생성용)
OPENAI_API_KEY=your-api-key-here
```

---

### 3단계: Python 스크립트 업데이트 확인

업데이트된 스크립트들:

1. **save_document.py** - 제목 생성, Prefix, 스마트 태그
2. **search_documents.py** - 검색 로그, 품질 지표, 동의어
3. **analyze_threshold.py** ⭐ NEW
4. **data_quality_report.py** ⭐ NEW

---

## 🧪 업그레이드 검증

### 테스트 1: 검색 로그 확인

```bash
# 검색 수행
python search_documents.py "테스트" --db-name company

# 로그 확인 (Supabase Dashboard)
SELECT * FROM search_logs ORDER BY timestamp DESC LIMIT 10;
```

### 테스트 2: Meaningless Title 감지

```bash
# 의미 없는 제목으로 문서 저장 시도
echo "-----" > test.txt
python save_document.py --file test.txt

# LLM이 자동으로 의미있는 제목 생성하는지 확인
```

### 테스트 3: 스마트 태그 제안

```bash
# 기존 문서와 유사한 문서 저장
python save_document.py --content "React 성능 최적화 가이드..." --title "React 최적화"

# 유사 문서의 태그가 자동 제안되는지 확인
```

### 테스트 4: 버전 관리

```sql
-- 문서 ID를 알고 있을 때
-- 새 버전 생성
SELECT create_new_version(
    '기존문서ID',
    '새 제목',
    '새 내용',
    'markdown',
    '요약',
    NULL,
    '2025년 개정판'
);

-- 버전 히스토리 조회
SELECT * FROM get_version_history('문서ID');
```

### 테스트 5: 태그 계층 검색

```sql
-- 부모 태그로 검색하면 자식 태그 문서도 포함
SELECT * FROM search_documents_by_tag_hierarchy('회사문서', TRUE, 100);

-- "회사문서"로 검색 시 "사규집", "회의록", "보고서" 태그 문서도 함께 검색됨
```

### 테스트 6: 데이터 품질 리포트

```bash
# 품질 리포트 생성
python data_quality_report.py --db-name company

# 간단한 요약만
python data_quality_report.py --brief

# JSON으로 저장
python data_quality_report.py --json-output report.json
```

---

## 📊 새로운 기능 사용법

### 검색 로그 분석

```bash
# 최근 30일 검색 분석
python analyze_threshold.py --log-analysis --days 30

# Threshold 최적화 분석
python analyze_threshold.py

# JSON 저장
python analyze_threshold.py --json-output threshold_analysis.json
```

**예상 출력:**
```
검색 로그 분석 (최근 30일)
Total searches: 145
Unique queries: 87
Avg results per search: 12.4
No result rate: 5.2%
Avg similarity: 0.65

Top queries with no results:
  • "특정 키워드" (3 times)
  → 동의어 사전에 추가 권장
```

### 월간 데이터 품질 리포트

```bash
# 전체 리포트
python data_quality_report.py --db-name company

# 중복 체크 제외 (빠름)
python data_quality_report.py --no-duplicates

# 오래된 문서 기준 변경 (기본 365일)
python data_quality_report.py --old-days 180
```

**예상 출력:**
```
DATA QUALITY REPORT
===================

SUMMARY
-------
Total Issues: 23
  • Meaningless Titles: 5
  • Documents without Tags: 12
  • Documents without Embeddings: 2
  • Potential Duplicates: 3
  • Old Unused Documents: 1

RECOMMENDATIONS
--------------
  • Review and regenerate 5 meaningless titles
  • Add tags to 12 documents
  • Regenerate embeddings for 2 documents
  • Review and merge 3 duplicate pairs
  • Archive or delete 1 old unused documents
```

### 동의어 사전 커스터마이징

`config/synonyms.json` 파일 수정:

```json
{
  "급여": ["월급", "연봉", "임금", "보수", "급료"],
  "새키워드": ["동의어1", "동의어2", "동의어3"]
}
```

### 기존 문서 일괄 업그레이드 ⭐ NEW

**중요**: 업그레이드 전 반드시 데이터베이스 백업 필수!

#### 1단계: 드라이런 테스트 (변경 사항 미리보기)

```bash
# 전체 문서 드라이런 (실제 변경 없음)
python upgrade_existing_documents.py --db-name company --dry-run

# 처음 10개만 테스트
python upgrade_existing_documents.py --db-name company --dry-run --limit 10
```

#### 2단계: 실제 업그레이드 실행

```bash
# 전체 문서 업그레이드
python upgrade_existing_documents.py --db-name company

# 결과를 JSON 파일로 저장
python upgrade_existing_documents.py --db-name company --output upgrade_report.json

# 특정 기능만 선택적으로 실행
python upgrade_existing_documents.py --db-name company --no-embedding  # 임베딩 재생성 제외
python upgrade_existing_documents.py --db-name company --no-fix-title  # 제목 수정 제외
python upgrade_existing_documents.py --db-name company --no-prefix     # Prefix 추가 제외
python upgrade_existing_documents.py --db-name company --no-tags       # 태그 제안 제외
```

**예상 출력:**
```
================================================================================
UPGRADING EXISTING DOCUMENTS
Database: company
================================================================================

📊 Fetching documents...
✓ Found 237 documents

[1/237] Processing: "2024-01-15 회의..."
  🔧 Meaningless title detected: "2024-01-15"
  ✓ LLM generated title: "2024년 1월 15일 주간 운영 회의록"
  ✓ Added prefix: 회의록
  💡 Suggested tags: 회의, 운영, 주간보고
  Changes: 4
    - Title: "2024-01-15" → "[회의록] 2024년 1월 15일 주간 운영 회의록"
    - Prefix added: "[회의록] 2024년 1월 15일 주간 운영 회의록"
    - Tags added: 회의, 운영, 주간보고
    - Embedding regenerated

[2/237] Processing: "인사규정..."
  No changes needed

================================================================================
UPGRADE SUMMARY
================================================================================
Total documents: 237
Successfully processed: 235
Errors: 2

Changes by type:
  • Embedding regenerated: 12
  • Prefix added: 45
  • Tags added: 78
  • Title: 18
```

#### 예상 비용 및 시간

**문서 1000개 기준:**
- 임베딩 재생성 (20% 적용): ~$0.004
- LLM 제목 생성 (10% 적용): ~$0.01
- **총 예상 비용: ~$0.014**
- **소요 시간: 약 8-12분**

#### 주의사항

1. **백업 필수**: Supabase Dashboard에서 백업 후 실행
2. **API 비용**: OpenAI API 호출로 소액 비용 발생
3. **Rate Limiting**: 자동으로 0.5초 간격 조절 (API 제한 방지)
4. **중단 후 재실행**: Ctrl+C로 중단 후 다시 실행해도 안전 (이미 처리된 문서는 "No changes needed"로 스킵)

---

## 🔧 트러블슈팅

### 문제 1: SQL 실행 오류

**증상**: "column does not exist" 오류

**해결**:
```sql
-- 기존 스키마 확인
\d documents

-- 누락된 컬럼 수동 추가
ALTER TABLE documents ADD COLUMN parent_id UUID;
```

### 문제 2: 검색 로그가 기록되지 않음

**원인**: `log_search()` 함수가 없음

**해결**: `search_analytics.sql` 재실행

### 문제 3: LLM 제목 생성 실패

**원인**: `OPENAI_API_KEY` 미설정

**해결**:
```env
# .env 파일에 추가
OPENAI_API_KEY=sk-...
```

---

## 📈 성능 최적화

### 인덱스 확인

```sql
-- 필수 인덱스 확인
SELECT indexname, tablename
FROM pg_indexes
WHERE tablename IN ('documents', 'search_logs', 'tag_hierarchy');
```

### 검색 로그 정리 (월 1회 권장)

```sql
-- 90일 이상 된 로그 삭제
SELECT cleanup_old_search_logs(90);
```

### 오래된 버전 정리 (분기 1회 권장)

```sql
-- 최신 5개 버전만 유지
SELECT cleanup_old_versions(5);
```

---

## ⚠️ 주의사항

1. **백업 필수**: SQL 실행 전 데이터베이스 백업
2. **순차 실행**: SQL 파일을 순서대로 실행
3. **API 비용**: LLM 제목 생성은 OpenAI API 비용 발생 (~$0.0001/요청)
4. **검색 로그**: 로그가 쌓이면 정기적으로 정리 필요

---

## 🎉 업그레이드 완료!

모든 단계를 완료하셨나요? 다음을 확인하세요:

- [ ] 3개 SQL 파일 모두 실행 완료
- [ ] 환경 변수 `.env` 업데이트
- [ ] 검색 로그 테스트 성공
- [ ] 데이터 품질 리포트 실행 성공
- [ ] 태그 계층 검색 테스트 성공

문제가 있나요? [GitHub Issues](https://github.com/yourusername/sbdb/issues)에 문의하세요!
