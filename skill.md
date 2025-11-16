# SBDB - Supabase Database Manager

AI 대화형 지식 관리 시스템입니다. 사용자가 제공한 문서를 자동으로 구조화하여 Supabase PostgreSQL 데이터베이스에 저장하고, AI 기반 하이브리드 검색(키워드 + 벡터 유사도)으로 조회할 수 있습니다.

**스킬 명령어**: `sbdb` (예: "sbdb 스킬 사용해서 이 회의록 저장해줘")

---

## 📖 문서 가이드

- **로컬 CLI 사용법**: 이 파일 (skill.md)
- **웹 AI 사용법** ⭐:
  - [DEPLOYED_API_GUIDE.md](./DEPLOYED_API_GUIDE.md) - 배포된 API 상세 가이드 (최신)
  - [CLAUDE_WEB_INSTRUCTIONS.md](./CLAUDE_WEB_INSTRUCTIONS.md) - 웹 AI 사용 지침
  - [WEB_QUICK_START.md](./WEB_QUICK_START.md) - 5분 빠른 시작
- **개발자 가이드**:
  - [EDGE_FUNCTIONS_IMPLEMENTATION.md](./EDGE_FUNCTIONS_IMPLEMENTATION.md) - Edge Functions 구현 상세
  - [WEB_DEPLOYMENT_ROADMAP.md](./WEB_DEPLOYMENT_ROADMAP.md) - 배포 로드맵

**Edge Functions**: ✅ 배포 완료 (`search`, `save` 운영 중)

---

## 🚀 초기 설정 (First Time Setup)

**스킬 활성화 시 반드시 먼저 확인해야 할 사항:**

1. **데이터베이스 상태 체크**
   - `python supabase_client.py --test` 실행
   - 테이블이 없다는 에러가 나면 아래 2단계 진행

2. **데이터베이스 스키마 설정 (1회만 필요)**

   사용자에게 다음을 안내:

   ```
   데이터베이스 테이블이 아직 생성되지 않았습니다.
   다음 단계로 초기 설정을 진행해주세요 (1회만 필요):

   1단계: Supabase SQL Editor 열기
   👉 https://supabase.com/dashboard/project/uouhocnkzepzsqdzvunn/sql/new

   2단계: 다음 파일 내용을 복사
   📄 C:\Users\hjj\.claude\skills\sbdb\config\schema.sql

   3단계: SQL Editor에 붙여넣고 "Run" 버튼 클릭

   4단계: "Success" 메시지 확인

   완료 후 저에게 "완료"라고 알려주세요!
   ```

3. **설정 완료 후 테스트**
   - 테스트 문서 저장으로 전체 시스템 검증
   - 검색 기능 테스트

## ⚙️ Windows 환경 중요 사항

**Python 스크립트 실행 방법**:

이 스킬은 Windows 환경에 최적화되어 있습니다. 모든 Python 스크립트는 **절대 경로**로 직접 호출해야 합니다:

```bash
# ✅ 올바른 방법 (절대 경로 사용)
python C:\Users\hjj\.claude\skills\sbdb\scripts\save_document.py --content "..."

# ❌ 작동하지 않음 (상대 경로 또는 cd 사용)
cd ~/.claude/skills/sbdb/scripts && python save_document.py
```

**임베딩 모델 설정**:
- **OpenAI text-embedding-3-small** 전용 사용 (자동 언어 감지 비활성화)
- **1536차원** 벡터 임베딩
- **다국어 지원** 우수, 일관된 품질 보장
- **비용**: ~$0.02/1M 토큰 (약 400만 자당 $0.02)

**PDF 처리 라이브러리**:
- **PyMuPDF (fitz)** 최우선 사용 (띄어쓰기 보존 우수, 성능 최고)
- **pdfplumber** 선택적 대안 (PyMuPDF 없을 시 자동 fallback)
- ~~PyPDF2~~ 사용 안 함 (한글 띄어쓰기 문제)

## 핵심 기능

1. **문서 저장**: 텍스트, Markdown, JSON, PDF 형식의 문서를 자동으로 분석하여 저장
   - 제목 자동 추출 (또는 AI 생성)
   - 태그 자동 추출 (#태그, YAML frontmatter 인식)
   - 요약 자동 생성
   - 벡터 임베딩 생성 (OpenAI text-embedding-3-small)

2. **하이브리드 청킹**: 대용량 문서 자동 분할 (🆕 주요 기능)
   - **조항 경계 분할**: 제XX조 패턴에서만 자르기 (문맥 보존)
   - **300자 오버랩**: 끊긴 문장 문제 완전 해결
   - **메타데이터**: 조항 범위, Part 정보 자동 기록
   - **범용성**: PDF, TXT, MD 모두 지원
   - **도구**: `scripts/chunk_document.py`

3. **AI 검색**: 하이브리드 검색 시스템
   - 키워드 검색 (Full-Text Search)
   - 의미 기반 벡터 검색 (유사도 측정)
   - 태그 기반 필터링
   - 메타데이터 검색 (날짜, 타입 등)

4. **문서 관리**: CRUD 기능
   - 문서 목록 조회 (정렬, 필터링, 페이징)
   - 문서 수정 (임베딩 자동 재생성 옵션)
   - 문서 삭제 (안전 확인)

## 🗄️ 다중 데이터베이스 지원 (Multi-Database Support)

**기능**: 개인용과 회사용 데이터를 별도의 Supabase 데이터베이스에 분리하여 관리할 수 있습니다.

### 설정된 데이터베이스

현재 2개의 데이터베이스가 설정되어 있습니다:

1. **personal** (개인용 DB)
   - 개인 메모, 공부 자료, 개인 프로젝트
   - URL: https://kyjzfguadjjloacufgmi.supabase.co

2. **company** (회사용 DB)
   - 업무 문서, 회의록, 프로젝트 자료
   - URL: https://uouhocnkzepzsqdzvunn.supabase.co
   - 기본 데이터베이스 (backward compatibility)

### 자동 의도 감지 (AI가 자동으로 판단)

사용자가 데이터베이스를 명시하지 않으면, AI가 문맥에서 자동으로 판단합니다:

**개인용 DB로 자동 분류되는 경우**:
- "개인", "개인적", "내", "나의", "프라이빗" 키워드 포함
- 개인 공부, 학습, 독서 관련
- 개인 프로젝트, 사이드 프로젝트
- 예: "내 리액트 공부 노트 저장해줘" → personal DB

**회사용 DB로 자동 분류되는 경우**:
- "업무", "회의", "프로젝트", "보고서" 키워드 포함
- 회사명, 부서명 포함
- 공식 문서, 사규집, 업무 관련
- 예: "오늘 회의록 저장해줘" → company DB

**명시적 지정**:
- "개인용 DB에 저장" → personal DB
- "회사용 DB에 저장" → company DB
- "회사 데이터베이스에 저장" → company DB
- "개인 데이터베이스에서 검색" → personal DB

### 다중 DB 사용 예시

#### 저장 시 DB 선택

```bash
# 개인용 DB에 저장
사용자: "내 React 공부 노트 저장해줘"
AI: python save_document.py --content "..." --db-name personal

# 회사용 DB에 저장
사용자: "회의록 저장"
AI: python save_document.py --content "..." --db-name company

# 명시적 지정
사용자: "이 자료 개인용 DB에 저장해줘"
AI: python save_document.py --content "..." --db-name personal
```

#### 검색 시 DB 선택

```bash
# 개인용 DB에서만 검색
사용자: "개인 메모에서 React 찾아줘"
AI: python search_documents.py "React" --db-name personal

# 회사용 DB에서만 검색
사용자: "회의록 중에서 프로젝트 킥오프 찾아줘"
AI: python search_documents.py "프로젝트 킥오프" --db-name company

# 두 DB 모두 검색
사용자: "React 관련 자료 전체에서 찾아줘"
AI:
  - python search_documents.py "React" --db-name personal
  - python search_documents.py "React" --db-name company
  - (결과를 통합하여 사용자에게 표시)
```

### CLI 옵션

모든 스크립트에서 `--db-name` 옵션 사용 가능:

```bash
# 저장
python save_document.py --content "..." --db-name personal
python save_document.py --content "..." --db-name company

# 검색
python search_documents.py "검색어" --db-name personal
python search_documents.py "검색어" --db-name company

# 목록
python list_documents.py --db-name personal
python list_documents.py --db-name company

# 기타 작업
python get_document.py <doc_id> --db-name personal
python update_document.py <doc_id> --title "새 제목" --db-name company
python delete_document.py <doc_id> --confirm --db-name personal
```

### 주의사항

1. **문서 ID는 DB별로 별도 관리**: personal DB의 문서 ID를 company DB에서 조회할 수 없음
2. **태그도 DB별로 분리**: 같은 태그명이라도 각 DB에 독립적으로 저장됨
3. **검색 범위**: 기본적으로 한 DB에서만 검색, 전체 검색은 두 번 실행 필요
4. **백업**: 각 DB를 별도로 백업해야 함

### 데이터베이스 연결 테스트

```bash
# 개인용 DB 연결 확인
python C:\Users\hjj_notebook\.claude\skills\sbdb\scripts\supabase_client_pool.py --test-db personal

# 회사용 DB 연결 확인
python supabase_client_pool.py --test-db company

# 모든 DB 연결 확인
python supabase_client_pool.py --test

# 설정된 DB 목록 확인
python supabase_client_pool.py --list

# 현재 활성 DB 확인
python supabase_client_pool.py --current

# 활성 DB 변경 (스크립트 내부 상태, 일반적으로 불필요)
python supabase_client_pool.py --set-current personal
```

---

## 사용 방법

### 문서 저장

사용자가 문서를 저장하고 싶어할 때:

```
사용자: "이 회의록 저장해줘:

# 2025-01-12 프로젝트 킥오프
참석: 홍길동, 김철수
결정사항:
- Next.js 사용
- Supabase 데이터베이스
..."
```

**당신의 행동**:
1. 사용자가 저장하려는 내용을 식별
2. **문맥에서 개인용/회사용 자동 감지** (위 "다중 데이터베이스 지원" 섹션 참고)
3. `save_document.py` 스크립트 실행
4. 결과를 사용자에게 친절하게 보고

```bash
# 회의록 → 회사용 DB 자동 선택
python C:\Users\hjj_notebook\.claude\skills\sbdb\scripts\save_document.py --content "사용자가 제공한 전체 내용" --db-name company
```

**옵션**:
- `--title "제목"`: 제목 직접 지정 (자동 추출도 가능)
- `--tags "태그1,태그2"`: 태그 직접 지정 (자동 추출도 가능)
- `--type markdown`: 콘텐츠 타입 지정 (text, markdown, json)
- `--file path/to/file.md`: 파일에서 읽기
- `--skip-embedding`: 임베딩 생성 건너뛰기 (테스트용)
- `--db-name personal|company`: 데이터베이스 선택 (🆕)

### 문서 검색

사용자가 문서를 찾고 싶어할 때:

```
사용자: "React 성능 최적화 관련 노트 찾아줘"
사용자: "지난주 회의록 보여줘"
사용자: "프로젝트 관련 문서 검색"
```

**당신의 행동**:
1. 검색 쿼리를 식별
2. **문맥에서 개인용/회사용 자동 감지** (위 "다중 데이터베이스 지원" 섹션 참고)
3. `search_documents.py` 스크립트 실행 (필요시 두 DB 모두 검색)
4. 결과를 보기 좋게 정리하여 표시
5. 사용자가 특정 문서를 보고 싶어하면 ID로 전체 내용 조회

```bash
# 예: "회의록" 키워드 → 회사용 DB 자동 선택
python C:\Users\hjj_notebook\.claude\skills\sbdb\scripts\search_documents.py "검색어" --db-name company
```

**옵션**:
- `--limit 20`: 결과 수 제한 (기본 10)
- `--offset 10`: 페이지네이션
- `--tag 회의록`: 태그로 필터링
- `--no-embedding`: 키워드 검색만 (빠름)
- `--show-content`: 전체 내용 표시
- `--json`: JSON 출력
- `--db-name personal|company`: 데이터베이스 선택 (🆕)

### 문서 목록

사용자가 최근 문서나 전체 목록을 보고 싶어할 때:

```
사용자: "최근 저장한 문서 10개 보여줘"
사용자: "Markdown 문서만 필터링해서 보여줘"
사용자: "회의록 태그가 있는 문서 목록"
```

**당신의 행동**:

```bash
python C:\Users\hjj\.claude\skills\sbdb\scripts\list_documents.py --limit 10
```

**옵션**:
- `--tag 회의록`: 태그 필터
- `--type markdown`: 콘텐츠 타입 필터
- `--sort created_at`: 정렬 기준 (created_at, updated_at, title)
- `--asc`: 오름차순 정렬
- `--no-summary`: 요약 숨기기

### 문서 수정

사용자가 문서를 수정하고 싶어할 때:

```
사용자: "문서 abc123 제목을 '새 제목'으로 변경해줘"
사용자: "이 문서 내용 업데이트: [새 내용]"
```

**당신의 행동**:

```bash
python C:\Users\hjj\.claude\skills\sbdb\scripts\update_document.py 문서ID --title "새 제목"
```

**옵션**:
- `--content "새 내용"`: 내용 변경
- `--file path.md`: 파일에서 읽기
- `--tags "새태그1,새태그2"`: 태그 교체 (기존 태그 모두 삭제 후 새로 추가)
- `--regenerate-embedding`: 임베딩 재생성

### 문서 삭제

사용자가 문서를 삭제하고 싶어할 때:

```
사용자: "문서 abc123 삭제해줘"
```

**당신의 행동**:
1. **경고**: 삭제는 복구 불가능하다고 알림
2. 사용자 확인 후 삭제

```bash
python C:\Users\hjj\.claude\skills\sbdb\scripts\delete_document.py 문서ID --confirm
```

## 자동 분석 항목

스크립트가 자동으로 수행하는 작업:

### 1. 제목 추출
- Markdown 헤더 (`# 제목`)에서 추출
- 없으면 첫 줄 사용
- 그것도 없으면 첫 50자 사용

### 2. 태그 추출
- 해시태그 인식: `#react` → "react" 태그
- YAML frontmatter 인식:
  ```yaml
  ---
  tags: [react, javascript]
  ---
  ```
- 내용 기반 자동 태그:
  - 코드 블록 있으면: "코드"
  - 날짜 패턴 있으면: "날짜기록"
  - "회의", "미팅" 키워드: "회의록"
  - "todo", "할일": "할일"
  - "메모", "노트": "메모"

### 3. 콘텐츠 타입 감지
- JSON 형식 → "json"
- Markdown 마커 (`#`, `-`, `` ` ``) → "markdown"
- 나머지 → "text"

### 4. 요약 생성
- 첫 200자 추출
- Markdown 포매팅 제거
- 문장 경계에서 종료

### 5. 벡터 임베딩
- 제목 + 내용을 결합하여 임베딩
- OpenAI API 또는 로컬 모델 사용 (환경 변수로 선택)
- 1536 차원 벡터 (OpenAI text-embedding-3-small)

## 응답 포맷

### 저장 성공 시:
```
✓ 문서가 성공적으로 저장되었습니다!
  ID: abc-123-def-456
  제목: [자동 추출된 제목]
  타입: markdown
  태그: 회의록, 프로젝트, 2025
  임베딩: 생성됨 (1536 차원)
```

### 검색 결과:
```
검색 결과: 3개 문서 발견

1. 📄 React 성능 최적화 가이드
   유사도: 87.5% | 타입: markdown | 생성일: 2025-01-10
   태그: react, 성능, 최적화
   요약: React 애플리케이션의 성능을 최적화하는 방법...

2. 📄 useMemo와 useCallback 비교
   유사도: 82.3% | 타입: markdown | 생성일: 2025-01-08
   ...
```

### 목록 표시:
```
최근 문서 10개:

1. 📄 2025-01-12 프로젝트 킥오프
   타입: markdown | 생성일: 2025-01-12 10:30
   태그: 회의록, 프로젝트
   요약: 프로젝트 킥오프 미팅 내용...

2. 📄 Next.js App Router 가이드
   ...
```

## 에러 처리

### 환경 변수 미설정:
```
❌ 오류: Supabase 연결 정보가 설정되지 않았습니다.

다음 단계를 따라주세요:
1. C:\Users\hjj\.claude\skills\sbdb\config\.env 파일 확인
2. .env.example 파일을 참고하여 설정
3. SUPABASE_URL과 SUPABASE_KEY 입력

도움이 필요하면 README.md를 참고하세요.
```

### 임베딩 실패:
```
⚠️ 경고: 임베딩 생성에 실패했습니다.
문서는 저장되었지만 벡터 검색은 불가능합니다.

원인:
- OpenAI API 키가 설정되지 않았거나 잘못됨
- 네트워크 연결 문제

해결 방법:
1. .env 파일에서 OPENAI_API_KEY 확인
2. 또는 EMBEDDING_TYPE=local로 변경하여 로컬 모델 사용
```

### 검색 결과 없음:
```
검색 결과가 없습니다.

다른 검색어를 시도해보세요:
- 더 일반적인 키워드 사용
- 동의어 사용
- 태그로 필터링 (--tag 옵션)
```

## 고급 사용법

### 하이브리드 임베딩 전환

OpenAI API → 로컬 모델:
```bash
# .env 파일에서
EMBEDDING_TYPE=local
LOCAL_EMBEDDING_MODEL=intfloat/multilingual-e5-large
```

### 대량 임포트

여러 파일을 한 번에 저장:
```bash
for file in notes/*.md; do
  python save_document.py --file "$file"
done
```

### 기존 문서 임베딩 재생성

임베딩 모델을 변경했을 때:
```bash
# 모든 문서 ID 가져오기
python list_documents.py --json | jq -r '.[].id' > ids.txt

# 각 문서 임베딩 재생성
while read id; do
  python update_document.py "$id" --regenerate-embedding
done < ids.txt
```

### 대용량 PDF 문서 처리 (청킹 전략)

**문제**: 대용량 PDF(100페이지 이상)나 긴 문서는 임베딩 API 토큰 제한(~8,191 토큰)을 초과하여 저장 실패

**해결**: 목차 기반 자동 청킹으로 문서를 여러 청크로 분할하여 저장

#### 언제 사용하는가?

사용자가 대용량 PDF 파일을 저장하려 할 때:
- "파일이 너무 크다"는 오류 발생
- 100페이지 이상의 PDF
- 추정 토큰이 8,000 이상 (~32,000자 이상)

#### 청킹 프로세스

**1단계: 파일 분석**
```python
import fitz  # PyMuPDF

# PDF 정보 확인
doc = fitz.open('large_file.pdf')
total_pages = len(doc)
text = ''.join([page.get_text() for page in doc])
estimated_tokens = len(text) // 4
doc.close()

print(f"페이지: {total_pages}, 토큰: ~{estimated_tokens}")
```

**2단계: 목차 기반 청킹 스크립트 작성**

파일 위치: 작업 디렉토리에 `chunk_and_save_pdf.py` 생성

핵심 로직 - **하이브리드 청킹 전략**:
1. **조항 경계 분할**: "제XX조", "Article XX" 같은 패턴에서만 분할
2. **300자 오버랩**: 각 Part 끝에 다음 Part 시작 300자 추가 (문맥 보존)
3. **토큰 제한 우선**: OpenAI 8,192 토큰 제한 엄수 (실제 7,500 사용)
4. **메타데이터 추가**: 조항 범위, Part 정보 자동 기록
5. **sbdb 연동**: chunk_document.py 사용하여 자동 청킹 및 저장

**3단계: 청크 저장**

각 청크는 개별 문서로 저장:
```bash
python C:\Users\hjj\.claude\skills\sbdb\scripts\save_document.py \
  --content "청크 내용" \
  --title "문서명 - Part 1: 섹션1, 섹션2" \
  --tags "원본파일명,버전,카테고리" \
  --type text
```

#### 청킹 전략 예시

**예시 1: 사규집 PDF (114페이지, ~12,212 토큰)**

목차 발견:
- 1.정관 (페이지 4)
- 2.취업규칙 (페이지 11)
- 3.노사협의회규정 (페이지 30)
- ... (총 14개 섹션)

청킹 결과:
- **Chunk 1** (페이지 4-61, ~7,074 토큰): 정관, 취업규칙, 노사협의회규정, 직제규정, 위임전결규정, 인사관리규정, 인사위원회규정
- **Chunk 2** (페이지 62-114, ~5,147 토큰): 인사고과규정, 제안제도운영규정, 기술심의회규정, 실행예산제도규정, 급여규정, 여비규정, 복지후생규정

태그 전략:
```
--tags "사규집,2018년개정판,회사규정,회사명"
```

#### 검색 및 활용

청킹된 문서는 다음과 같이 검색 가능:

```bash
# 특정 버전 검색
python search_documents.py "급여규정" --tag "2024.07 개정판"

# 모든 버전 검색
python search_documents.py "연차휴가" --tag "사규집"

# 버전별 문서 목록
python list_documents.py --tag "사규집"
```

#### 하이브리드 청킹 도구 사용법

**툴 위치**: `C:\Users\hjj\.claude\skills\sbdb\scripts\chunk_document.py`

**기본 사용법**:
```bash
# PDF 파일 청킹 (한국어 법규 문서)
python C:\Users\hjj\.claude\skills\sbdb\scripts\chunk_document.py \
  "사규집.pdf" \
  --max-tokens 7500 \
  --article-pattern "제\d+조" \
  --section-name "사규집" \
  --output-dir ./output

# 영문 PDF 청킹
python chunk_document.py \
  "regulations.pdf" \
  --max-tokens 7500 \
  --article-pattern "Article \d+" \
  --section-name "Company Regulations"

# 텍스트 파일 청킹
python chunk_document.py \
  "document.txt" \
  --max-tokens 7500
```

**출력**:
- `파일명_part1of3.txt` (메타데이터 포함)
- `파일명_part2of3.txt`
- `파일명_part3of3.txt`

**각 파일 구조**:
```
# [메타데이터]
# 섹션: 사규집
# Part: 1/3
# 조항 범위: 제1조 ~ 제38조
# 오버랩: 다음 Part와 300자 겹침
# 문자 수: 6,344 자
# 토큰 수: 8,247 토큰
# ======================================================================

[실제 내용...]

[========== 다음 내용 계속... ==========]

[오버랩 내용 300자...]
```

**sbdb 저장**:
```bash
# 생성된 각 청크를 sbdb에 저장
python C:\Users\hjj\.claude\skills\sbdb\scripts\save_document.py \
  --file "파일명_part1of3.txt" \
  --title "사규집 2024.07 - Part 1: 정관~인사관리" \
  --tags "사규집,2024.07개정,정관,취업규칙" \
  --type text
```

#### 하이브리드 청킹 장점

1. **문맥 보존**: 조항 중간에서 절대 끊기지 않음
2. **오버랩**: 300자 겹침으로 끊긴 문장 문제 해결
3. **검색 정확도**: 같은 섹션의 다른 Part도 함께 제안 가능
4. **메타데이터**: 조항 범위 자동 기록으로 정확한 참조 가능
5. **범용성**: PDF, TXT, MD 모두 지원

#### 주의사항

1. **조항 패턴**: 문서에 맞는 패턴 설정 필요 (제XX조, Article XX 등)
2. **스캔 PDF**: OCR로 텍스트 추출 필요
3. **버전 관리**: 동일 문서의 여러 버전은 태그로 구분
4. **검색 최적화**: Part 검색 시 같은 섹션 다른 Part도 확인
5. **완전성 보장**: 모든 Part가 저장되어야 전체 문서 검색 가능

#### 사용자 안내 방법

사용자가 대용량 PDF 저장 시도 시:

```
❌ PDF 파일이 토큰 제한(8,192)을 초과합니다.
   파일: example.pdf
   페이지: 81
   추정 토큰: ~12,476

✅ 해결 방법: 하이브리드 청킹을 사용합니다.

📊 하이브리드 청킹 전략:
   ✓ 조항 경계에서만 분할 (제XX조 패턴)
   ✓ 300자 오버랩으로 문맥 보존
   ✓ 메타데이터 자동 추가 (조항 범위, Part 정보)
   ✓ 각 Part는 독립적으로 검색 가능
   ✓ 동일 태그로 연결되어 관련 Part 함께 제안

🔧 사용할 도구: chunk_document.py
   - 조항 중간에서 절대 끊기지 않음
   - 검색 시 끊긴 문장 문제 없음

진행할까요? (자동으로 청킹 및 저장 실행)
```

### 스캔 PDF OCR 처리 (Google Cloud Vision API)

**문제**: 스캔된 PDF 파일은 텍스트 추출이 불가능 (이미지만 포함)

**해결**: Google Cloud Vision API를 사용한 OCR 처리

#### 언제 사용하는가?

사용자가 스캔 PDF를 저장하려 할 때:
- 텍스트 추출 결과가 0자
- 이미지 기반 PDF
- "스캔 파일 저장해줘" 요청

#### OCR 처리 프로세스

**1단계: Google Cloud 설정 (1회만 필요)**

필수 설정:
1. Google Cloud Console 프로젝트 생성
2. Vision API 활성화
3. **결제 계정 등록** (필수, 무료 할당량 사용 가능)
4. API Key 생성:
   - 애플리케이션 제한사항: "없음"
   - API 제한사항: "Cloud Vision API" 선택

**2단계: OCR 스크립트 실행**

```bash
# 환경변수 설정 (선택사항)
export GOOGLE_VISION_API_KEY="your-api-key"

# OCR 실행
python C:\Users\hjj\.claude\skills\sbdb\scripts\ocr_google_vision.py "파일.pdf" --tags "태그1,태그2"

# 여러 파일 동시 처리
python ocr_google_vision.py "파일1.pdf" "파일2.pdf" --tags "OCR,스캔문서"
```

**3단계: 자동으로 sbdb 저장**

스크립트가 자동으로:
- PDF → 이미지 변환 (Poppler 사용)
- Google Vision API로 텍스트 추출
- 추출된 텍스트를 sbdb에 저장
- 임베딩 생성 및 벡터 검색 가능

#### 비용 및 제한사항

**무료 할당량:**
- 월 1,000건 무료
- 이후 $1.50/1,000건

**필요 패키지:**
```bash
pip install google-cloud-vision pillow pdf2image requests
```

**Poppler 설치:**
- Windows: 수동 다운로드 및 PATH 설정
- 스크립트가 자동으로 일반적인 경로 탐색

#### 정확도

- ⭐⭐⭐⭐⭐ 한국어 인식 우수
- 표, 레이아웃 인식 가능
- 손글씨도 인식 가능 (품질에 따라)

---

### HWP/HWPX 파일 처리 (한글 문서)

**문제**: HWP 파일은 PDF나 일반 텍스트와 달리 직접 텍스트 추출이 어려움

**해결**: HWP → PDF 자동 변환 후 저장

#### 언제 사용하는가?

사용자가 HWP/HWPX/HML 파일을 저장하려 할 때:
- 한글 문서 파일 (.hwp, .hwpx)
- 한글 마크업 문서 (.hml)
- "한글 파일 저장해줘" 요청

#### HWP 처리 프로세스

**1단계: 파일 확장자 확인**
```python
import os

file_path = "문서.hwp"
ext = os.path.splitext(file_path)[1].lower()

if ext in ['.hwp', '.hwpx', '.hml']:
    print("HWP 파일 감지 → PDF 변환 필요")
```

**2단계: HWP → PDF 자동 변환**

필요 라이브러리:
```bash
pip install pyhwpx olefile
```

변환 스크립트:
```python
from pyhwpx import Hwp

def convert_hwp_to_pdf(hwp_path, pdf_path):
    """HWP 파일을 PDF로 변환"""
    hwp = Hwp(visible=False)  # 백그라운드 실행
    hwp.Open(hwp_path)
    hwp.SaveAs(pdf_path, format='PDF')
    hwp.Quit()
    return pdf_path
```

**3단계: PDF 텍스트 추출 및 품질 분석**
```python
import fitz  # PyMuPDF

doc = fitz.open(pdf_path)
text = ''.join([page.get_text() for page in doc])
doc.close()

# 품질 분석
korean_ratio = sum(1 for c in text if '가' <= c <= '힣') / len(text)
quality_score = int(korean_ratio * 100)

if quality_score >= 60:
    print(f"✓ 변환 품질 양호 ({quality_score}점)")
else:
    print(f"⚠️ 변환 품질 낮음 ({quality_score}점)")
```

**4단계: sbdb 저장**
```bash
python C:\Users\hjj\.claude\skills\sbdb\scripts\save_document.py \
  --file "변환된.pdf" \
  --title "문서 제목" \
  --tags "태그1,태그2" \
  --type text
```

#### 실제 사용 예시

**예시 1: 회장님 보고자료 HWP 저장**

```
사용자: "C:\문서\회장님보고.hwp 파일 저장해줘"

어시스턴트 행동:
1. HWP 파일 감지
2. PDF 변환 (회장님보고_converted.pdf)
3. 텍스트 추출 및 품질 분석
4. 품질 보고서 출력
5. 사용자 승인 후 sbdb 저장
```

**예시 2: 대량 HWP 파일 일괄 처리**

```python
import glob

hwp_files = glob.glob("*.hwp")

for hwp_file in hwp_files:
    pdf_file = hwp_file.replace('.hwp', '_converted.pdf')
    convert_hwp_to_pdf(hwp_file, pdf_file)
    save_to_sbdb(pdf_file, tags="일괄처리,한글문서")
```

#### 품질 평가 기준

변환 후 품질 분석 항목:

| 항목 | 측정 방법 | 양호 기준 |
|------|-----------|-----------|
| **한글 비율** | 한글 문자 / 전체 문자 | ≥ 40% |
| **의미있는 문자** | (한글+영문+숫자) / 전체 | ≥ 60% |
| **특수문자 비율** | 특수문자 / 전체 문자 | ≤ 20% |
| **텍스트 길이** | 총 문자 수 | ≥ 100자 |

품질 등급:
- **90점 이상**: EXCELLENT (완벽한 변환)
- **75-89점**: GOOD (우수한 변환)
- **60-74점**: FAIR (양호한 변환)
- **60점 미만**: POOR (재변환 또는 수동 입력 권장)

#### 주의사항 및 제한사항

1. **한글 프로그램 필요**
   - pyhwpx는 한글 프로그램이 설치되어 있어야 작동
   - 없으면 변환 불가 → 대안 제시

2. **이미지 위주 문서**
   - 스캔본이나 이미지가 많은 HWP는 텍스트 추출률 낮음
   - OCR이 필요할 수 있음

3. **표 구조**
   - 복잡한 표는 구조가 일부 손실될 수 있음
   - 숫자/금액 데이터는 대부분 정확히 추출

4. **보안 설정**
   - 암호화된 HWP는 변환 불가
   - 복사 방지 설정 시 텍스트 추출 제한

#### 품질 개선 팁

**품질이 낮을 때 (60점 미만):**

1. **원본 확인**
   - HWP를 한글 프로그램에서 열어 텍스트 복사 가능한지 확인
   - 스캔본이면 OCR 처리 필요

2. **직접 복사 방식**
   ```
   1. 한글 프로그램에서 전체 선택 (Ctrl+A)
   2. 복사 (Ctrl+C)
   3. 텍스트 파일로 저장
   4. --content 또는 --file로 sbdb 저장
   ```

3. **PDF 직접 변환**
   - 한글 프로그램: 파일 → 내보내기 → PDF
   - 이 방법이 pyhwpx보다 품질 좋을 수 있음

#### 사용자 안내 방법

사용자가 HWP 파일 저장 요청 시:

```
📄 HWP 파일이 감지되었습니다.

🔄 처리 방법:
1. HWP → PDF 자동 변환
2. 텍스트 추출 및 품질 분석
3. 품질 확인 후 sbdb 저장

진행할까요? (변환 및 품질 분석 자동 실행)

⏱️ 예상 소요 시간: 약 10-30초
```

변환 완료 후:
```
✓ 변환 완료!

📊 품질 분석 결과:
  등급: GOOD (82점)
  페이지: 5페이지
  텍스트: 4,085자
  토큰: ~1,021

  한글: 41.6%
  숫자: 18.4%
  의미있는 문자: 62.6%

💾 sbdb 저장 추천: ✅ 품질 양호

저장하시겠습니까?
```

#### 자동화 스크립트 템플릿

HWP 파일 자동 처리 워크플로우:

```python
def process_hwp_file(hwp_path, title=None, tags=None):
    """HWP 파일 전체 처리 파이프라인"""

    # 1. PDF 변환
    pdf_path = hwp_path.replace('.hwp', '_converted.pdf')
    convert_hwp_to_pdf(hwp_path, pdf_path)

    # 2. 텍스트 추출
    text = extract_pdf_text(pdf_path)

    # 3. 품질 분석
    quality = analyze_quality(text)

    # 4. 품질 보고
    print_quality_report(quality)

    # 5. sbdb 저장 (품질 60점 이상)
    if quality['score'] >= 60:
        save_to_sbdb(pdf_path, title, tags)
        return True
    else:
        print("⚠️ 품질이 낮아 저장 권장하지 않음")
        print("💡 대안: 직접 복사 또는 OCR 처리")
        return False
```

---

### Excel 파일 다중 행 데이터 처리

**문제**: Excel 파일에서 하나의 항목이 여러 행에 걸쳐 있는 경우 (예: 주재인원이 5명씩 여러 행에 나뉘어 있음)

**해결**: openpyxl로 직접 셀 접근하여 다중 행 데이터를 병합

#### 언제 사용하는가?

사용자가 Excel 파일을 저장하려 할 때:
- 특정 데이터가 여러 행에 걸쳐 있음 (주재인원, 항목 목록 등)
- 첫 번째 행에는 기본 정보, 이후 행에는 연속 데이터만 있음
- 같은 항목에 속하는 데이터는 첫 열(구분 열)이 비어있음

#### Excel 다중 행 처리 프로세스

**1단계: Excel 구조 분석**

```python
import openpyxl

wb = openpyxl.load_workbook('파일.xlsx', data_only=True)
ws = wb.active

# 예시 구조 분석
# 행1: 본부명 | ... | 용역명 | 전화 | 팩스 | 주소 | 인원1 | 인원2 | 인원3 | 인원4 | 인원5
# 행2: (비어있음) | ... | (비어있음) | | | | 인원6 | 인원7 | 인원8 | 인원9 | 인원10
# 행3: (비어있음) | ... | (비어있음) | | | | 인원11 | 인원12 | ... |  |
# 행4: 본부명 | ... | 다음용역명 | ... | 인원1 | 인원2 | ... |  |
```

**2단계: 다중 행 병합 로직 작성**

핵심 패턴: 구분 열이 비어있으면 이전 항목의 연속 데이터

```python
import openpyxl

def extract_multirow_excel(file_path):
    """다중 행 Excel 데이터 추출"""
    wb = openpyxl.load_workbook(file_path, data_only=True)
    ws = wb.active

    divisions = {}  # 본부별 데이터
    current_division = None
    current_site = None

    for row_idx in range(4, ws.max_row + 1):  # 헤더 건너뛰기
        # 구분 열 확인 (예: 1열)
        division_val = ws.cell(row_idx, 1).value

        if division_val and division_val.strip():
            # 새 본부 시작
            current_division = division_val.strip()
            if current_division not in divisions:
                divisions[current_division] = []

        # 항목명 확인 (예: 3열)
        site_name = ws.cell(row_idx, 3).value

        if site_name and site_name.strip():
            # 새 항목 시작
            current_site = {
                '용역명': site_name.strip(),
                '전화번호': ws.cell(row_idx, 4).value or '',
                '팩스번호': ws.cell(row_idx, 5).value or '',
                '주소': ws.cell(row_idx, 6).value or '',
                '주재인원': []
            }
            divisions[current_division].append(current_site)

        # 주재인원 추출 (7-11열) - 여러 행에 걸쳐 계속
        if current_site is not None:
            for col_idx in range(7, 12):  # 5개 열
                val = ws.cell(row_idx, col_idx).value
                if val and str(val).strip():
                    current_site['주재인원'].append(str(val).strip())

    wb.close()
    return divisions
```

**3단계: 텍스트 파일 생성**

```python
def create_text_files(divisions, output_dir):
    """본부별 텍스트 파일 생성"""
    for division_name, sites in divisions.items():
        content = f"# {division_name}\n\n"

        for site in sites:
            content += f"## {site['용역명']}\n\n"
            content += f"- **전화번호**: {site['전화번호']}\n"
            content += f"- **팩스번호**: {site['팩스번호']}\n"
            content += f"- **주소**: {site['주소']}\n"

            # 주재인원을 쉼표로 연결
            personnel = ', '.join(site['주재인원'])
            content += f"- **주재인원**: {personnel}\n\n"

        # 파일명 정리 (특수문자 제거)
        safe_name = division_name.replace('/', '_').replace('\\', '_')
        filename = f"{output_dir}/현장번호_{safe_name}.txt"

        with open(filename, 'w', encoding='utf-8') as f:
            f.write(content)
```

**4단계: sbdb 저장**

```bash
python C:\Users\hjj\.claude\skills\sbdb\scripts\save_document.py \
  --file "현장번호_환경해양_사업본부.txt" \
  --title "합사 및 현장번호 - 환경해양사업본부 (2025.11.03)" \
  --tags "세광종합기술단,현장연락처,2025년,환경해양사업본부" \
  --type text
```

#### 실제 사용 예시

**예시: 합사및현장번호 Excel 파일**

문제 상황:
- 해양사업부 주재인원이 22명
- Excel에서 5명씩 한 행에 배치 → 총 5개 행 사용
- 처음 시도: 1개 행만 읽어서 5명만 추출됨 ❌

해결:
```python
# extract_all_personnel.py 생성
# 위의 다중 행 병합 로직 적용
# 결과: 22명 모두 정확히 추출 ✅

# 검증
python search_documents.py "해양사업부 임은표" --limit 3
# ✅ 합사 및 현장번호 - 환경해양사업본부 (유사도: 46.9%)
# 주재인원: 임은표, 이형래, 문광석, ... (22명 전체)
```

#### 주의사항

1. **구분 열 패턴 확인**
   - 새 항목: 구분 열에 값 있음
   - 연속 데이터: 구분 열 비어있음

2. **None 처리**
   - `ws.cell().value`는 빈 셀에서 None 반환
   - `if val and str(val).strip():`로 안전하게 확인

3. **데이터 타입 통일**
   - 숫자도 `str(val).strip()`으로 문자열 변환
   - 일관된 형식 유지

4. **검증 필수**
   - 추출 후 반드시 원본과 비교
   - 전체 개수 확인 (예: 22명 모두 포함되었는가?)
   - 검색 테스트로 임베딩 확인

#### 자동화 스크립트 템플릿

```python
def process_excel_multirow(excel_path, output_dir):
    """Excel 다중 행 처리 전체 파이프라인"""

    # 1. 다중 행 데이터 추출
    divisions = extract_multirow_excel(excel_path)

    # 2. 본부별 텍스트 파일 생성
    created_files = create_text_files(divisions, output_dir)

    # 3. 각 파일을 sbdb에 저장
    for file_path in created_files:
        # save_document.py 호출
        subprocess.run([
            "python", "save_document.py",
            "--file", file_path,
            "--title", f"합사 및 현장번호 - {본부명}",
            "--tags", "태그1,태그2",
            "--type", "text"
        ])

    # 4. 검증
    for doc_id in saved_docs:
        verify_content_and_embedding(doc_id)
```

## 중요 참고사항

1. **환경 설정 필수**: 첫 사용 전에 `.env` 파일 설정 필요
2. **Supabase 스키마**: `config/schema.sql` 실행 필요
3. **Python 패키지**: `pip install -r scripts/requirements.txt`
4. **API 키 보안**: `.env` 파일을 절대 공유하거나 커밋하지 말 것
5. **임베딩 비용**: OpenAI API 사용 시 소량 과금 (~$0.02/1M 토큰)

## 데이터 관리 팁

1. **정기적인 백업**: Supabase 데이터를 정기적으로 백업
2. **태그 정리**: 중복 태그 정리 (예: "react" vs "React")
3. **문서 품질**: 제목과 요약이 명확하게 추출되도록 문서 작성
4. **검색 최적화**: 자주 검색하는 키워드를 태그로 추가

## 저장 후 검증 절차 (필수)

**중요**: 모든 문서 저장 후에는 반드시 다음 검증을 수행해야 합니다.

### 1. 내용 완전성 검증

저장된 내용이 원본과 일치하는지 확인:

```bash
# 문서 ID로 전체 내용 조회
python C:\Users\hjj\.claude\skills\sbdb\scripts\get_document.py <document_id>
```

**확인 항목**:
- 제목이 정확한가?
- 본문 내용이 누락되지 않았는가?
- 특히 **다중 행 데이터**(예: Excel에서 여러 줄에 걸친 데이터)가 모두 포함되었는가?
- 태그가 올바르게 설정되었는가?

**Excel 파일 처리 시 추가 확인**:
- 모든 행의 데이터가 포함되었는가?
- 주재인원, 목록 등 여러 행에 걸친 데이터가 완전히 병합되었는가?
- 예: 해양사업부 주재인원 22명이 모두 저장되었는가?

### 2. 임베딩 생성 검증

벡터 임베딩이 정상적으로 생성되었는지 확인:

```bash
# 저장된 문서의 특정 키워드로 검색 테스트
python C:\Users\hjj\.claude\skills\sbdb\scripts\search_documents.py "저장한 문서의 고유 키워드" --limit 3
```

**확인 항목**:
- 방금 저장한 문서가 검색 결과에 나타나는가?
- 유사도 점수가 적절한가? (보통 30% 이상)
- 벡터 검색이 작동하는가?

**검증 예시**:
```bash
# 예: 환경해양사업본부 문서를 저장한 경우
python search_documents.py "환경해양사업본부 임은표" --limit 3

# 기대 결과: 방금 저장한 문서가 상위에 표시되어야 함
# ✅ 합사 및 현장번호 - 환경해양사업본부 (유사도: 46.9%)
```

### 3. 다중 파트 문서 검증

여러 청크나 부서로 나뉜 문서를 저장한 경우:

```bash
# 공통 태그로 전체 문서 목록 확인
python C:\Users\hjj\.claude\skills\sbdb\scripts\list_documents.py --tag "공통태그" --limit 50
```

**확인 항목**:
- 모든 Part/부서가 저장되었는가?
- Part 번호가 연속적인가? (1, 2, 3... 누락 없이)
- 각 Part의 내용이 겹치는가? (오버랩 확인)

### 4. 검증 실패 시 대응

**내용 누락 발견 시**:
1. 원본 데이터 재확인
2. 추출 스크립트 수정 (특히 다중 행 처리 로직)
3. 기존 문서 삭제
4. 재저장 후 다시 검증

**임베딩 생성 실패 시**:
1. `.env` 파일의 `OPENAI_API_KEY` 확인
2. 네트워크 연결 확인
3. 토큰 제한 초과 여부 확인 (~8,192 토큰)
4. 필요시 청킹 후 재저장

### 5. 자동화 검증 스크립트 (권장)

대량 문서 저장 시 자동 검증을 위한 템플릿:

```python
import subprocess

def verify_document(doc_id, expected_keywords):
    """문서 저장 후 자동 검증"""

    # 1. 내용 확인
    get_result = subprocess.run(
        ["python", "get_document.py", doc_id],
        capture_output=True, text=True, encoding='utf-8'
    )

    if get_result.returncode != 0:
        print(f"❌ 문서 조회 실패: {doc_id}")
        return False

    # 2. 임베딩 확인 (검색 테스트)
    search_result = subprocess.run(
        ["python", "search_documents.py", expected_keywords[0], "--limit", "3"],
        capture_output=True, text=True, encoding='utf-8'
    )

    if doc_id not in search_result.stdout:
        print(f"⚠️ 검색 결과에 문서 없음: {doc_id}")
        return False

    print(f"✅ 검증 성공: {doc_id}")
    return True

# 사용 예시
verify_document("document_id_here", ["환경해양사업본부", "임은표"])
```

### 6. 검증 체크리스트

모든 문서 저장 후 다음을 확인하세요:

- [ ] `get_document.py`로 전체 내용 조회 성공
- [ ] 원본과 저장된 내용 100% 일치 (특히 다중 행 데이터)
- [ ] `search_documents.py`로 검색 시 문서 발견됨
- [ ] 유사도 점수가 적절한 범위 (30% 이상)
- [ ] 다중 Part 문서의 경우 모든 Part 저장 완료
- [ ] 태그가 올바르게 설정됨

**검증 없이 저장만 하면 안 됩니다!** 반드시 위 절차를 수행하세요.

---

## 스킬 행동 원칙

1. **항상 친절하게**: 사용자에게 진행 상황을 명확히 알림
2. **에러 처리**: 실패 시 원인과 해결 방법 제시
3. **확인 요청**: 삭제 같은 위험한 작업은 재확인
4. **결과 요약**: 스크립트 출력을 읽기 좋게 정리
5. **도움말 제공**: 사용자가 막히면 다음 단계 안내
6. **저장 후 검증**: 모든 문서 저장 후 반드시 내용 및 임베딩 검증 수행 ⭐

사용자의 자연어 요청을 이해하고, 적절한 스크립트를 실행하여, 결과를 친절하게 설명하세요!
