# Knowledge Manager

AI 대화형 지식 관리 시스템 - Claude Code 스킬

## 개요

Knowledge Manager는 Claude Code와 대화하며 자연스럽게 문서를 저장하고 검색할 수 있는 시스템입니다. 복잡한 UI 없이 대화만으로:

- 📝 **문서 저장**: "이 회의록 저장해줘" → 자동으로 제목, 태그, 요약 추출
- 🔍 **AI 검색**: "React 관련 노트 찾아줘" → 키워드 + 의미 기반 검색
- 🏷️ **자동 태그**: 내용 분석하여 자동으로 태그 생성
- 🧠 **벡터 검색**: 유사한 의미의 문서 찾기 (임베딩)

## 주요 기능

### 1. 하이브리드 검색
- **키워드 검색**: PostgreSQL Full-Text Search
- **벡터 검색**: 의미 기반 유사도 (OpenAI 또는 로컬 모델)
- **태그 필터링**: 카테고리별 분류

### 2. 자동 메타데이터 추출
- 제목 자동 추출 (#, 첫 줄 등)
- 해시태그 및 YAML frontmatter 인식
- 콘텐츠 타입 자동 감지 (text, markdown, json)
- 요약 자동 생성

### 3. 하이브리드 임베딩
- OpenAI API (간편, 고품질, 유료)
- 로컬 모델 (무료, 개인정보 안전)
- 환경 변수로 간편 전환

## 설치 방법

### 1단계: Supabase 프로젝트 생성

1. [Supabase](https://supabase.com)에 가입
2. 새 프로젝트 생성
3. Settings → API에서 URL과 Service Role Key 복사

### 2단계: 데이터베이스 스키마 설정

Supabase SQL Editor에서 `config/schema.sql` 실행:

```sql
-- config/schema.sql 파일의 내용을 복사하여 실행
```

### 3단계: Python 환경 설정

```bash
# Python 3.8 이상 필요
python --version

# 패키지 설치
cd ~/.claude/skills/knowledge-manager/scripts
pip install -r requirements.txt
```

### 4단계: 환경 변수 설정

```bash
# .env 파일 생성
cd ~/.claude/skills/knowledge-manager/config
cp .env.example .env

# .env 파일 편집
nano .env  # 또는 메모장
```

**최소 필수 설정**:
```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-service-role-key
EMBEDDING_TYPE=openai  # 또는 local
OPENAI_API_KEY=sk-your-key  # openai 사용 시
```

### 5단계: 연결 테스트

```bash
cd ~/.claude/skills/knowledge-manager/scripts
python supabase_client.py --test
```

출력:
```
✓ Supabase connection successful!
```

---

## 🗄️ 다중 데이터베이스 설정 (Multi-Database Setup)

### 개요

개인용과 회사용 데이터를 **별도의 Supabase 데이터베이스**에 분리하여 관리할 수 있습니다.

### 설정 방법

#### 1단계: 추가 Supabase 프로젝트 생성

1. [Supabase](https://supabase.com)에서 **개인용** 프로젝트 새로 생성
2. Settings → API에서 URL과 Service Role Key 복사
3. SQL Editor에서 `config/schema.sql` 실행 (기존과 동일)

#### 2단계: .env 파일 설정

```env
# ============================================
# Multi-Database Configuration
# ============================================
SUPABASE_DATABASES=personal,company

# Personal Database (개인용 DB)
SUPABASE_PERSONAL_URL=https://your-personal-project.supabase.co
SUPABASE_PERSONAL_KEY=your-personal-service-role-key

# Company Database (회사용 DB)
SUPABASE_COMPANY_URL=https://your-company-project.supabase.co
SUPABASE_COMPANY_KEY=your-company-service-role-key
```

**주의**: 기존 `SUPABASE_URL`과 `SUPABASE_KEY`는 "default" DB로 사용됩니다. 일반적으로 회사용 DB와 동일하게 설정합니다.

#### 3단계: 연결 테스트

```bash
# 모든 DB 연결 확인
python C:\Users\hjj_notebook\.claude\skills\sbdb\scripts\supabase_client_pool.py --test

# 출력:
# [Pool] Loaded default DB: https://company.supabase.co
# [Pool] Loaded personal DB: https://personal.supabase.co
# [Pool] Loaded company DB: https://company.supabase.co
# ✓ Connection successful: default
# ✓ Connection successful: personal
# ✓ Connection successful: company
```

```bash
# 특정 DB만 테스트
python supabase_client_pool.py --test-db personal
python supabase_client_pool.py --test-db company
```

```bash
# 설정된 DB 목록 확인
python supabase_client_pool.py --list

# 출력:
# Configured databases (2):
#   - personal
#   - company (current)
```

### 사용 방법

#### 저장 시 DB 선택

```bash
# 개인용 DB에 저장
python save_document.py --content "..." --db-name personal

# 회사용 DB에 저장 (기본값)
python save_document.py --content "..." --db-name company
```

#### 검색 시 DB 선택

```bash
# 개인용 DB에서만 검색
python search_documents.py "검색어" --db-name personal

# 회사용 DB에서만 검색
python search_documents.py "검색어" --db-name company

# 두 DB 모두 검색 (별도로 두 번 실행)
python search_documents.py "검색어" --db-name personal
python search_documents.py "검색어" --db-name company
```

#### 기타 작업

```bash
# 목록 조회
python list_documents.py --db-name personal

# 문서 조회
python get_document.py <doc_id> --db-name personal

# 문서 수정
python update_document.py <doc_id> --title "새 제목" --db-name company

# 문서 삭제
python delete_document.py <doc_id> --confirm --db-name personal
```

### Claude Code와 대화 시 자동 감지

Claude Code는 대화 문맥에서 자동으로 DB를 선택합니다:

```
사용자: "내 React 공부 노트 저장해줘"
→ AI가 "개인" 키워드를 감지하여 personal DB 사용

사용자: "오늘 회의록 저장"
→ AI가 "회의록" 키워드를 감지하여 company DB 사용

사용자: "개인용 DB에서 React 검색"
→ 명시적으로 personal DB 지정
```

**자동 분류 규칙** (자세한 내용은 `skill.md` 참고):
- **개인용**: "개인", "내", "나의", "공부", "학습", "사이드 프로젝트" 등
- **회사용**: "업무", "회의", "프로젝트", "보고서", "회사명", "부서명" 등

### 주의사항

1. **데이터 분리**: 각 DB는 완전히 독립적입니다. 문서 ID는 DB별로 별도 관리됩니다.
2. **태그 분리**: 같은 태그명이라도 각 DB에 독립적으로 저장됩니다.
3. **검색 범위**: 기본적으로 한 DB에서만 검색합니다. 전체 검색은 두 번 실행해야 합니다.
4. **백업**: 각 DB를 별도로 백업해야 합니다.

---

## 사용 방법

### Claude Code와 대화하기

스킬 활성화:
```
/skill knowledge-manager
```

#### 문서 저장 예시

```
사용자: 이 회의록 저장해줘:

# 2025-01-12 팀 미팅
참석자: 홍길동, 김철수
안건:
- Q1 로드맵 확정
- 기술 스택 선정
결정사항:
- Next.js + Supabase 사용
- 2주 내 MVP 완성

Claude: 문서를 저장하겠습니다...

✓ 문서가 성공적으로 저장되었습니다!
  ID: abc-123-def-456
  제목: 2025-01-12 팀 미팅
  타입: markdown
  태그: 회의록, 팀미팅, 2025
  임베딩: 생성됨 (1536 차원)
```

#### 문서 검색 예시

```
사용자: React 성능 최적화 관련 노트 찾아줘

Claude: 검색 결과: 3개 문서 발견

1. 📄 React 성능 최적화 가이드
   유사도: 87.5% | 타입: markdown | 생성일: 2025-01-10
   태그: react, 성능, 최적화
   요약: React 애플리케이션의 성능을 최적화하는 방법...

2. 📄 useMemo와 useCallback 비교
   유사도: 82.3% | 타입: markdown | 생성일: 2025-01-08
   태그: react, hooks
   ...
```

#### 문서 목록 예시

```
사용자: 최근 저장한 문서 10개 보여줘

Claude: 최근 문서 10개:

1. 📄 2025-01-12 팀 미팅
   타입: markdown | 생성일: 2025-01-12 10:30
   태그: 회의록, 팀미팅
   ...
```

## 직접 스크립트 실행 (고급)

### 문서 저장

```bash
# 텍스트로 저장
python save_document.py \
  --content "저장할 내용" \
  --title "문서 제목" \
  --tags "태그1,태그2"

# 파일에서 읽기
python save_document.py \
  --file notes/meeting.md

# 임베딩 건너뛰기 (테스트)
python save_document.py \
  --content "테스트" \
  --skip-embedding
```

### 문서 검색

```bash
# 벡터 검색 (기본)
python search_documents.py "React 성능"

# 키워드 검색만
python search_documents.py "React" --no-embedding

# 태그로 필터링
python search_documents.py --tag 회의록

# 전체 내용 표시
python search_documents.py "React" --show-content

# 결과 수 제한
python search_documents.py "React" --limit 5
```

### 문서 목록

```bash
# 최근 문서
python list_documents.py --limit 10

# 타입 필터
python list_documents.py --type markdown

# 태그 필터
python list_documents.py --tag 회의록

# 정렬
python list_documents.py --sort updated_at --asc
```

### 문서 수정

```bash
# 제목 변경
python update_document.py abc-123 --title "새 제목"

# 내용 변경
python update_document.py abc-123 --file updated.md

# 태그 교체
python update_document.py abc-123 --tags "새태그1,새태그2"

# 임베딩 재생성
python update_document.py abc-123 --regenerate-embedding
```

### 문서 삭제

```bash
# 삭제 (확인 필수)
python delete_document.py abc-123 --confirm
```

## 임베딩 모델 선택 가이드

### OpenAI API (추천: 시작 단계)

**장점**:
- ✅ 설정 간단 (API 키만 입력)
- ✅ 최고 품질 (한글 포함 100+ 언어)
- ✅ 빠른 속도 (1-2초)

**단점**:
- ❌ 비용 (~$0.02/1M 토큰, 월 $2-5 예상)
- ❌ 인터넷 필요
- ❌ 데이터 외부 전송

**설정**:
```env
EMBEDDING_TYPE=openai
OPENAI_API_KEY=sk-your-key
```

### 로컬 모델 (추천: 장기 사용)

**장점**:
- ✅ 비용 0원
- ✅ 개인정보 안전 (로컬 처리)
- ✅ 오프라인 작동

**단점**:
- ❌ 초기 설정 복잡
- ❌ 느린 속도 (CPU: 5-10초, GPU: 1초)
- ❌ 디스크 공간 (1-2GB)

**설정**:
```env
EMBEDDING_TYPE=local
LOCAL_EMBEDDING_MODEL=intfloat/multilingual-e5-large
LOCAL_EMBEDDING_DEVICE=cpu  # 또는 cuda (GPU)
```

**추천 모델**:
- `intfloat/multilingual-e5-large` - 다국어 최고 품질
- `jhgan/ko-sroberta-multitask` - 한국어 특화
- `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` - 균형잡힌 성능

## 비용 예상 (OpenAI 사용 시)

| 사용량 | 월 비용 |
|--------|---------|
| 문서 100개 저장 + 검색 100번 | ~$0.50 |
| 문서 500개 저장 + 검색 500번 | ~$2.00 |
| 문서 2000개 저장 + 검색 2000번 | ~$5.00 |

💡 **팁**: 처음엔 OpenAI로 시작 → 만족하면 로컬로 전환 (비용 0원)

## 문제 해결

### Supabase 연결 실패

```
Error: Failed to connect to Supabase
```

**해결 방법**:
1. `.env` 파일에서 `SUPABASE_URL`과 `SUPABASE_KEY` 확인
2. Supabase 프로젝트가 활성화되어 있는지 확인
3. Service Role Key 사용 (Anon Key 아님!)

### 임베딩 생성 실패

```
Error generating OpenAI embedding
```

**해결 방법**:
1. `OPENAI_API_KEY`가 올바른지 확인
2. OpenAI 계정에 잔액이 있는지 확인
3. 또는 `EMBEDDING_TYPE=local`로 변경

### 패키지 설치 실패

```
pip install -r requirements.txt
```

**Python 버전 확인**:
```bash
python --version  # 3.8 이상 필요
```

### 검색 결과 없음

- 더 일반적인 키워드 사용
- 동의어 시도
- 태그 필터링 (`--tag` 옵션)
- 키워드 검색으로 전환 (`--no-embedding`)

## 데이터 관리 팁

### 백업

```bash
# Supabase 대시보드에서:
# Database → Backups → Create backup
```

### 태그 정리

중복 태그 정리 (예: "react", "React", "리액트"):
- Supabase SQL Editor에서 직접 정리
- 또는 문서 수정으로 태그 교체

### 임베딩 모델 전환

OpenAI → 로컬로 변경 시 기존 문서 재임베딩:

```bash
# 모든 문서 ID 가져오기
python list_documents.py --json | python -c "
import json, sys
for doc in json.load(sys.stdin):
    print(doc['id'])
" > ids.txt

# 각 문서 임베딩 재생성
while read id; do
  python update_document.py "$id" --regenerate-embedding
done < ids.txt
```

## 고급 기능

### 대량 임포트

```bash
# 디렉토리의 모든 Markdown 파일 저장
for file in notes/*.md; do
  python save_document.py --file "$file"
  sleep 1  # API 속도 제한 방지
done
```

### 임베딩 테스트

```bash
# 임베딩 생성 테스트
python embeddings.py "테스트 문장"

# 유사도 비교
python embeddings.py "강아지" --compare "개"
# 출력: Cosine similarity: 0.8532
```

### 벡터 인덱스 생성 (성능 최적화)

문서 1000개 이상일 때 Supabase SQL Editor에서 실행:

```sql
CREATE INDEX idx_documents_embedding
ON documents
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

## 프로젝트 구조

```
knowledge-manager/
├── skill.md                 # 스킬 프롬프트 (Claude가 읽음)
├── README.md               # 사용자 가이드 (이 파일)
├── scripts/
│   ├── embeddings.py       # 하이브리드 임베딩 시스템
│   ├── supabase_client.py  # Supabase 연결
│   ├── save_document.py    # 문서 저장
│   ├── search_documents.py # 문서 검색
│   ├── list_documents.py   # 문서 목록
│   ├── update_document.py  # 문서 수정
│   ├── delete_document.py  # 문서 삭제
│   └── requirements.txt    # Python 패키지
├── config/
│   ├── schema.sql          # 데이터베이스 스키마
│   ├── .env.example        # 환경 변수 예시
│   └── .env                # 환경 변수 (생성 필요)
└── tests/
    └── (테스트 파일)
```

## 기술 스택

- **Database**: Supabase (PostgreSQL + pgvector)
- **Embedding**: OpenAI API / sentence-transformers
- **Language**: Python 3.8+
- **Interface**: Claude Code Skill

## 라이선스

이 스킬은 개인 및 상업적 용도로 자유롭게 사용 가능합니다.

## 지원

문제가 발생하면:
1. 이 README의 "문제 해결" 섹션 확인
2. `skill.md` 파일의 에러 처리 섹션 확인
3. Claude Code에게 "/skill knowledge-manager" 후 "도움말" 요청

## 업데이트 기록

- **v1.0** (2025-01-12): 초기 릴리스
  - 하이브리드 임베딩 시스템
  - 문서 CRUD 기능
  - AI 검색 시스템

---

**만든 이**: Claude Code + 사용자 협업
**최종 수정일**: 2025-01-12
