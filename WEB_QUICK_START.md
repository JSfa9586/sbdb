# SBDB 웹 AI 빠른 시작 가이드

> **5분 안에 웹 Claude/ChatGPT에서 SBDB 사용하기**

---

## 🚀 빠른 시작

### 1단계: 웹 AI에게 복사해서 붙여넣기

웹 Claude나 ChatGPT에 다음 프롬프트를 입력하세요:

```
다음 설정으로 Supabase Database에 연결하고 문서를 저장/검색할 수 있게 도와줘:

환경 변수:
- SUPABASE_URL: https://your-project.supabase.co
- SUPABASE_SERVICE_KEY: your-service-key
- OPENAI_API_KEY: sk-your-key

필요한 기능:
1. 문서 저장 (제목, 내용, 태그 포함)
2. 하이브리드 검색 (키워드 + 벡터 유사도)
3. 태그 기반 검색

Python으로 supabase-py와 openai 라이브러리 사용해서 코드 작성해줘.
```

### 2단계: 문서 저장하기

```
다음 내용을 SBDB에 저장해줘:

제목: 2024년 안전 회의록
태그: 회의록, 안전관리, 2024
내용:
[여기에 저장할 내용 입력]

OpenAI 임베딩도 생성해서 함께 저장해줘.
```

### 3단계: 문서 검색하기

```
SBDB에서 "중대재해 예방"과 관련된 문서를 검색해줘.

- 하이브리드 검색 사용 (키워드 + 벡터 유사도)
- 상위 5개 결과
- 제목, 요약, 유사도 점수 표시
```

---

## 📌 주요 프롬프트 템플릿

### 문서 저장

```
다음 [문서 타입]을 SBDB에 저장해줘:

제목: [제목]
태그: [태그1, 태그2, 태그3]
내용:
[내용]

저장 후 문서 ID와 생성된 임베딩 정보를 알려줘.
```

### 하이브리드 검색

```
SBDB에서 "[검색어]"를 검색해줘.

조건:
- search_documents RPC 함수 사용
- match_threshold: 0.5
- match_count: 10
- 결과를 제목, 유사도, 요약 순으로 정렬해서 보여줘
```

### 태그 검색

```
SBDB에서 "[태그명]" 태그를 가진 모든 문서를 찾아줘.

get_documents_by_tag RPC 함수를 사용하고,
최신순으로 정렬해서 보여줘.
```

### OCR 처리

```
[파일 경로]의 스캔 PDF를 OCR 처리해서 SBDB에 저장해줘.

Google Cloud Vision API 사용:
- API Key: AIzaSy...
- 태그: ["OCR", "스캔문서", "2024"]

처리 과정과 추출된 텍스트 길이를 보여줘.
```

### 대량 문서 일괄 저장

```
다음 문서들을 SBDB에 일괄 저장해줘:

1. 제목: "문서1", 태그: ["태그A"], 내용: "..."
2. 제목: "문서2", 태그: ["태그B"], 내용: "..."
3. ...

각 문서의 저장 결과(성공/실패)를 요약해서 보고해줘.
```

### 검색 후 요약

```
SBDB에서 "[주제]"와 관련된 모든 문서를 검색하고,
다음 형식으로 종합 요약해줘:

1. 주요 내용 (3-5줄)
2. 핵심 키워드 (5개)
3. 관련 문서 목록 (제목 + 생성일)
```

---

## ⚡ 빠른 참조

### 필수 Python 코드

**초기화:**
```python
from supabase import create_client
import openai

supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
```

**문서 저장:**
```python
# 임베딩 생성
embedding = openai.embeddings.create(
    model="text-embedding-3-small",
    input=content
).data[0].embedding

# 저장
supabase.table("documents").insert({
    "title": title,
    "content": content,
    "tags": tags,
    "embedding": embedding
}).execute()
```

**하이브리드 검색:**
```python
# 쿼리 임베딩
query_embedding = openai.embeddings.create(
    model="text-embedding-3-small",
    input=query
).data[0].embedding

# 검색
results = supabase.rpc("search_documents", {
    "search_query": query,
    "query_embedding": query_embedding,
    "match_threshold": 0.5,
    "match_count": 10
}).execute()
```

### RPC 함수 목록

| 함수 이름 | 용도 | 파라미터 |
|----------|------|---------|
| `search_documents` | 하이브리드 검색 | `search_query`, `query_embedding`, `match_threshold`, `match_count` |
| `get_documents_by_tag` | 태그 검색 | `tag_name` |
| `get_or_create_tag` | 태그 생성/조회 | `tag_name` |

### 유용한 설정값

| 항목 | 권장값 | 설명 |
|-----|-------|------|
| `match_threshold` | 0.5 | 벡터 유사도 필터 (0.3~0.7) |
| `match_count` | 10 | 검색 결과 개수 |
| `embedding_model` | `text-embedding-3-small` | OpenAI 임베딩 모델 |
| `dpi` (OCR) | 300 | PDF 이미지 변환 해상도 |

---

## 🔧 트러블슈팅

### 오류: "Function not found"

Database Functions가 생성되지 않았습니다.

**해결방법:**
```
Supabase Dashboard → SQL Editor에 가서
WEB_USAGE_GUIDE.md의 "사전 준비 > Database Functions 생성" 섹션의
SQL 코드를 실행해줘.
```

### 오류: "Embedding dimension mismatch"

임베딩 벡터 차원이 맞지 않습니다 (1536 필요).

**해결방법:**
```python
# 올바른 모델 사용
embedding = openai.embeddings.create(
    model="text-embedding-3-small",  # ✅ 1536차원
    input=content
)

# 잘못된 모델
# model="text-embedding-ada-002"  # ❌ 1536차원이지만 구형
```

### 오류: "NULL character error"

PostgreSQL은 NULL 문자(`\x00`)를 허용하지 않습니다.

**해결방법:**
```python
content = content.replace('\x00', '')  # NULL 문자 제거
```

### 검색 결과가 너무 적거나 많음

`match_threshold` 값을 조정하세요.

| Threshold | 결과 특성 |
|-----------|----------|
| 0.3 | 매우 관대 (많은 결과, 정확도 낮음) |
| 0.5 | 균형잡힌 (권장) |
| 0.7 | 매우 엄격 (적은 결과, 정확도 높음) |

---

## 💰 비용 안내

### OpenAI Embeddings
- **모델**: `text-embedding-3-small`
- **비용**: ~$0.02 / 1M 토큰
- **예시**: 100개 문서 (각 500단어) = 약 50,000 토큰 = **$0.001**

### Google Cloud Vision (OCR)
- **무료 한도**: 월 1,000 requests
- **초과 비용**: $1.50 / 1,000 requests
- **예시**: 20페이지 PDF = 20 requests = **무료**

### Supabase
- **무료 플랜**: 500MB 데이터베이스, 50,000 월간 API 호출
- **Pro 플랜**: $25/월 (8GB DB, 무제한 API)

**월 $1 미만으로도 충분히 사용 가능합니다!**

---

## 📚 더 자세한 정보

- **전체 가이드**: `WEB_USAGE_GUIDE.md`
- **로컬 CLI 사용법**: `skill.md`
- **Database 스키마**: `WEB_USAGE_GUIDE.md` → "데이터베이스 구조"
- **OCR 상세 설정**: `WEB_USAGE_GUIDE.md` → "OCR 처리"

---

## ✅ 체크리스트

시작하기 전에 확인하세요:

- [ ] Supabase 프로젝트 생성
- [ ] pgvector 확장 활성화
- [ ] documents 테이블 생성
- [ ] Database Functions 생성 (search_documents 등)
- [ ] Service Role Key 발급
- [ ] OpenAI API Key 발급
- [ ] (OCR 사용 시) Google Cloud Vision API Key 발급
- [ ] (OCR 사용 시) Poppler 설치

---

## 🆘 도움이 필요하신가요?

웹 AI에게 다음과 같이 질문하세요:

```
SBDB 설정에 문제가 있어.

환경:
- Supabase URL: [URL]
- 오류 메시지: [오류]
- 시도한 작업: [작업]

WEB_USAGE_GUIDE.md를 참고해서 문제를 해결해줘.
```
