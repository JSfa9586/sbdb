# SBDB 웹 AI 사용 가이드 (Claude.ai / ChatGPT)

> **대상**: 웹 브라우저에서 Claude Code, ChatGPT 등을 사용하는 경우
> **목적**: 로컬 Python 스크립트를 실행할 수 없을 때 SBDB 기능 활용 방법

---

## 📋 목차

1. [시스템 개요](#시스템-개요)
2. [사전 준비](#사전-준비)
3. [문서 저장하기](#문서-저장하기)
4. [문서 검색하기](#문서-검색하기)
5. [OCR 처리 (스캔 PDF)](#ocr-처리-스캔-pdf)
6. [예시 프롬프트](#예시-프롬프트)

---

## 시스템 개요

**SBDB (Supabase Database Manager)**는 Supabase PostgreSQL 기반의 AI 지식 관리 시스템입니다.

### 핵심 기능
- ✅ 문서 자동 구조화 및 저장
- ✅ AI 기반 하이브리드 검색 (키워드 + 벡터 유사도)
- ✅ 자동 제목/태그 추출 및 요약 생성
- ✅ OpenAI `text-embedding-3-small` 임베딩 (1536차원)

### 데이터베이스 구조

```sql
-- documents 테이블
CREATE TABLE documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title TEXT NOT NULL,                    -- 문서 제목
  content TEXT NOT NULL,                  -- 원본 내용
  summary TEXT,                           -- AI 생성 요약
  tags TEXT[],                            -- 태그 배열
  embedding VECTOR(1536),                 -- 벡터 임베딩
  content_type TEXT DEFAULT 'text',       -- 'text', 'markdown', 'json'
  metadata JSONB DEFAULT '{}',            -- 추가 메타데이터
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 인덱스
CREATE INDEX idx_documents_embedding ON documents
  USING ivfflat (embedding vector_cosine_ops);
CREATE INDEX idx_documents_tags ON documents USING gin(tags);
```

---

## 사전 준비

### 1. Supabase 프로젝트 설정

#### Database Functions 생성

SBDB는 Supabase Database Functions (RPC)를 사용합니다. 다음 함수들을 생성해야 합니다:

**Supabase Dashboard → SQL Editor에서 실행:**

```sql
-- 1. search_documents: 하이브리드 검색
CREATE OR REPLACE FUNCTION search_documents(
    search_query TEXT,
    query_embedding VECTOR(1536),
    match_threshold FLOAT DEFAULT 0.5,
    match_count INT DEFAULT 10
)
RETURNS TABLE (
    id UUID,
    title TEXT,
    content TEXT,
    summary TEXT,
    tags TEXT[],
    content_type TEXT,
    similarity_score FLOAT,
    created_at TIMESTAMPTZ
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        d.id,
        d.title,
        d.content,
        d.summary,
        d.tags,
        d.content_type,
        (1 - (d.embedding <=> query_embedding)) AS similarity_score,
        d.created_at
    FROM documents d
    WHERE
        to_tsvector('simple', d.title || ' ' || d.content)
            @@ plainto_tsquery('simple', search_query)
        AND
        (1 - (d.embedding <=> query_embedding)) > match_threshold
    ORDER BY similarity_score DESC
    LIMIT match_count;
END;
$$;

-- 2. get_documents_by_tag: 태그 기반 검색
CREATE OR REPLACE FUNCTION get_documents_by_tag(tag_name TEXT)
RETURNS TABLE (
    id UUID,
    title TEXT,
    content TEXT,
    summary TEXT,
    tags TEXT[],
    content_type TEXT,
    created_at TIMESTAMPTZ
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        d.id,
        d.title,
        d.content,
        d.summary,
        d.tags,
        d.content_type,
        d.created_at
    FROM documents d
    WHERE tag_name = ANY(d.tags)
    ORDER BY d.created_at DESC;
END;
$$;

-- 3. get_or_create_tag: 태그 자동 생성
CREATE OR REPLACE FUNCTION get_or_create_tag(tag_name TEXT)
RETURNS UUID
LANGUAGE plpgsql
AS $$
DECLARE
    tag_id UUID;
BEGIN
    SELECT id INTO tag_id
    FROM tags
    WHERE name = tag_name;

    IF tag_id IS NULL THEN
        INSERT INTO tags (name)
        VALUES (tag_name)
        RETURNING id INTO tag_id;
    END IF;

    RETURN tag_id;
END;
$$;
```

#### pgvector 확장 활성화

벡터 검색을 위해 pgvector 확장을 활성화해야 합니다:

```sql
-- Supabase Dashboard → SQL Editor
CREATE EXTENSION IF NOT EXISTS vector;
```

#### 테이블 생성

```sql
-- documents 테이블
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    summary TEXT,
    tags TEXT[],
    embedding VECTOR(1536),
    content_type TEXT DEFAULT 'text',
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- tags 테이블 (선택사항)
CREATE TABLE IF NOT EXISTS tags (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT UNIQUE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 인덱스 생성
CREATE INDEX IF NOT EXISTS idx_documents_embedding
    ON documents USING ivfflat (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_documents_tags
    ON documents USING gin(tags);
CREATE INDEX IF NOT EXISTS idx_documents_created_at
    ON documents(created_at DESC);
```

### 2. 환경 변수 확인

```bash
# .env 파일 또는 시스템 환경 변수
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_KEY=your-service-key
OPENAI_API_KEY=sk-your-openai-key
```

**중요**: `SUPABASE_SERVICE_KEY`는 **service_role key**를 사용해야 합니다 (anon key 아님).
- Supabase Dashboard → Settings → API → `service_role` key 복사

### 3. 필요한 Python 패키지

```bash
pip install supabase openai python-dotenv requests
```

---

## 문서 저장하기

### 방법 1: Python 코드 직접 실행 요청

웹 AI에게 다음과 같이 요청하세요:

```
다음 내용을 SBDB에 저장해줘:

---
제목: 중대재해처벌법 개요
태그: 안전관리, 법규, 2022
내용:
[여기에 저장할 내용 입력]
---

Python 코드:
1. Supabase 클라이언트 초기화
2. OpenAI로 임베딩 생성
3. documents 테이블에 INSERT
4. 성공 여부 반환
```

### 방법 2: 구조화된 데이터 제공

```python
# AI에게 이 코드를 실행해달라고 요청
from supabase import create_client
import openai
import os

# 초기화
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_KEY")
)

# 저장할 데이터
document = {
    "title": "문서 제목",
    "content": "문서 내용...",
    "tags": ["태그1", "태그2"],
    "content_type": "text"
}

# 임베딩 생성
embedding_response = openai.embeddings.create(
    model="text-embedding-3-small",
    input=document["content"]
)
document["embedding"] = embedding_response.data[0].embedding

# 저장
result = supabase.table("documents").insert(document).execute()
print(f"✅ 저장 완료: {result.data[0]['id']}")
```

---

## 문서 검색하기

SBDB는 **Supabase Database Functions (RPC)**를 활용하여 효율적인 검색을 제공합니다.

### 사용 가능한 Database Functions

#### 1. `search_documents` - 하이브리드 검색 (추천)

키워드 검색 + 벡터 유사도를 결합한 최적의 검색 방법입니다.

**PostgreSQL Function 정의:**
```sql
CREATE OR REPLACE FUNCTION search_documents(
    search_query TEXT,
    query_embedding VECTOR(1536),
    match_threshold FLOAT DEFAULT 0.5,
    match_count INT DEFAULT 10
)
RETURNS TABLE (
    id UUID,
    title TEXT,
    content TEXT,
    summary TEXT,
    tags TEXT[],
    content_type TEXT,
    similarity_score FLOAT,
    created_at TIMESTAMPTZ
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        d.id,
        d.title,
        d.content,
        d.summary,
        d.tags,
        d.content_type,
        (1 - (d.embedding <=> query_embedding)) AS similarity_score,
        d.created_at
    FROM documents d
    WHERE
        -- 키워드 검색 (Full-Text Search)
        to_tsvector('simple', d.title || ' ' || d.content)
            @@ plainto_tsquery('simple', search_query)
        AND
        -- 벡터 유사도 필터
        (1 - (d.embedding <=> query_embedding)) > match_threshold
    ORDER BY similarity_score DESC
    LIMIT match_count;
END;
$$;
```

**Python 사용법:**
```python
# AI에게 이 코드를 실행해달라고 요청
from supabase import create_client
import openai
import os

supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_KEY")
)

# 검색어
query = "중대재해 예방 조치"

# 1. 쿼리 임베딩 생성
embedding_response = openai.embeddings.create(
    model="text-embedding-3-small",
    input=query
)
query_embedding = embedding_response.data[0].embedding

# 2. search_documents RPC 함수 호출
results = supabase.rpc(
    "search_documents",
    {
        "search_query": query,
        "query_embedding": query_embedding,
        "match_threshold": 0.5,
        "match_count": 10
    }
).execute()

# 3. 결과 출력
for doc in results.data:
    print(f"\n제목: {doc['title']}")
    print(f"유사도: {doc['similarity_score']:.2f}")
    print(f"요약: {doc['summary'][:200]}...")
    print(f"태그: {', '.join(doc['tags'])}")
```

#### 2. `get_documents_by_tag` - 태그 기반 검색

특정 태그를 가진 모든 문서를 검색합니다.

**PostgreSQL Function 정의:**
```sql
CREATE OR REPLACE FUNCTION get_documents_by_tag(tag_name TEXT)
RETURNS TABLE (
    id UUID,
    title TEXT,
    content TEXT,
    summary TEXT,
    tags TEXT[],
    content_type TEXT,
    created_at TIMESTAMPTZ
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        d.id,
        d.title,
        d.content,
        d.summary,
        d.tags,
        d.content_type,
        d.created_at
    FROM documents d
    WHERE tag_name = ANY(d.tags)
    ORDER BY d.created_at DESC;
END;
$$;
```

**Python 사용법:**
```python
# 태그로 검색
results = supabase.rpc(
    "get_documents_by_tag",
    {"tag_name": "안전관리"}
).execute()

for doc in results.data:
    print(f"제목: {doc['title']}")
    print(f"생성일: {doc['created_at']}")
```

#### 3. `get_or_create_tag` - 태그 관리

태그가 없으면 생성하고, 있으면 해당 태그 정보를 반환합니다.

**PostgreSQL Function 정의:**
```sql
CREATE OR REPLACE FUNCTION get_or_create_tag(tag_name TEXT)
RETURNS UUID
LANGUAGE plpgsql
AS $$
DECLARE
    tag_id UUID;
BEGIN
    -- 기존 태그 확인
    SELECT id INTO tag_id
    FROM tags
    WHERE name = tag_name;

    -- 없으면 생성
    IF tag_id IS NULL THEN
        INSERT INTO tags (name)
        VALUES (tag_name)
        RETURNING id INTO tag_id;
    END IF;

    RETURN tag_id;
END;
$$;
```

**Python 사용법:**
```python
# 태그 생성/조회
tag_id = supabase.rpc(
    "get_or_create_tag",
    {"tag_name": "새로운태그"}
).execute()

print(f"태그 ID: {tag_id.data}")
```

### 키워드 전용 검색 (기본 API)

RPC 함수를 사용하지 않는 간단한 검색 방법입니다.

```python
# 간단한 키워드 검색
results = supabase.table("documents")\
    .select("*")\
    .textSearch("content", "중대재해")\
    .execute()
```

---

## OCR 처리 (스캔 PDF)

스캔된 PDF 파일의 텍스트를 추출하여 SBDB에 저장합니다.

### 사전 요구사항

1. **Poppler 설치** (PDF → 이미지 변환)
   - Windows: https://github.com/oschwartz10612/poppler-windows/releases/
   - 설치 후 PATH에 추가

2. **Google Cloud Vision API 설정**
   - Google Cloud 프로젝트 생성
   - Cloud Vision API 활성화
   - **결제 계정 등록** (필수! 무료 티어도 필요)
   - API Key 생성

3. **Python 패키지**
   ```bash
   pip install pillow pdf2image requests
   ```

### OCR 실행 코드

```python
# AI에게 이 코드를 실행해달라고 요청
import base64
import requests
from pdf2image import convert_from_path
from PIL import Image
import io
import os

def image_to_base64(image):
    """PIL Image를 base64로 인코딩"""
    buffered = io.BytesIO()
    image.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode('utf-8')

def ocr_pdf_with_google_vision(pdf_path, api_key):
    """Google Cloud Vision API로 PDF OCR 처리"""

    # PDF를 이미지로 변환
    images = convert_from_path(pdf_path, dpi=300)
    print(f"✓ {len(images)}페이지 변환 완료")

    # API 엔드포인트
    url = f"https://vision.googleapis.com/v1/images:annotate?key={api_key}"

    all_text = []

    # 각 페이지 OCR 처리
    for i, image in enumerate(images, 1):
        print(f"페이지 {i}/{len(images)} 처리 중...", end=' ')

        # base64 인코딩
        base64_image = image_to_base64(image)

        # API 요청
        request_data = {
            "requests": [{
                "image": {"content": base64_image},
                "features": [{"type": "DOCUMENT_TEXT_DETECTION"}]
            }]
        }

        response = requests.post(url, json=request_data)
        response.raise_for_status()
        result = response.json()

        # 텍스트 추출
        if 'responses' in result and len(result['responses']) > 0:
            response_data = result['responses'][0]
            if 'fullTextAnnotation' in response_data:
                extracted = response_data['fullTextAnnotation']['text']
            elif 'textAnnotations' in response_data:
                extracted = response_data['textAnnotations'][0]['description']
            else:
                extracted = "[텍스트 없음]"
        else:
            extracted = "[텍스트 없음]"

        all_text.append(f"\n--- 페이지 {i} ---\n{extracted}")
        print(f"✓ ({len(extracted)}자)")

    return '\n'.join(all_text)

# 사용 예시
api_key = "YOUR_GOOGLE_VISION_API_KEY"
pdf_path = "C:/path/to/scanned.pdf"

text = ocr_pdf_with_google_vision(pdf_path, api_key)
print(f"\n총 추출 텍스트: {len(text)}자")

# SBDB에 저장 (위의 "문서 저장하기" 코드 참조)
```

### 비용 안내

- **Google Cloud Vision API**: 월 1,000건 무료
- 초과 시: $1.50 per 1,000 requests
- 예: 20페이지 PDF = 20 requests = $0.03 (무료 한도 내)

---

## 웹 AI에서 직접 REST API 호출

Python 환경이 없는 경우, 웹 AI가 직접 HTTP 요청을 보낼 수 있습니다.

### Supabase REST API 사용

```javascript
// AI에게 이 코드를 실행해달라고 요청 (JavaScript/Node.js 환경)
const SUPABASE_URL = "https://your-project.supabase.co";
const SUPABASE_KEY = "your-service-key";

// 1. 문서 저장
async function saveDocument(title, content, tags) {
    // OpenAI 임베딩 생성
    const embeddingResponse = await fetch("https://api.openai.com/v1/embeddings", {
        method: "POST",
        headers: {
            "Authorization": `Bearer ${OPENAI_API_KEY}`,
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            model: "text-embedding-3-small",
            input: content
        })
    });
    const embeddingData = await embeddingResponse.json();
    const embedding = embeddingData.data[0].embedding;

    // Supabase에 저장
    const response = await fetch(`${SUPABASE_URL}/rest/v1/documents`, {
        method: "POST",
        headers: {
            "apikey": SUPABASE_KEY,
            "Authorization": `Bearer ${SUPABASE_KEY}`,
            "Content-Type": "application/json",
            "Prefer": "return=representation"
        },
        body: JSON.stringify({
            title,
            content,
            tags,
            embedding,
            content_type: "text"
        })
    });

    return await response.json();
}

// 2. 문서 검색 (RPC 함수 호출)
async function searchDocuments(query) {
    // 쿼리 임베딩 생성
    const embeddingResponse = await fetch("https://api.openai.com/v1/embeddings", {
        method: "POST",
        headers: {
            "Authorization": `Bearer ${OPENAI_API_KEY}`,
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            model: "text-embedding-3-small",
            input: query
        })
    });
    const embeddingData = await embeddingResponse.json();
    const queryEmbedding = embeddingData.data[0].embedding;

    // search_documents RPC 함수 호출
    const response = await fetch(`${SUPABASE_URL}/rest/v1/rpc/search_documents`, {
        method: "POST",
        headers: {
            "apikey": SUPABASE_KEY,
            "Authorization": `Bearer ${SUPABASE_KEY}`,
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            search_query: query,
            query_embedding: queryEmbedding,
            match_threshold: 0.5,
            match_count: 10
        })
    });

    return await response.json();
}

// 사용 예시
const result = await saveDocument(
    "중대재해처벌법 요약",
    "중대재해처벌법의 주요 내용...",
    ["법규", "안전관리"]
);
console.log("저장 완료:", result[0].id);

const searchResults = await searchDocuments("중대재해 예방");
console.log("검색 결과:", searchResults);
```

### cURL로 API 호출 (터미널)

```bash
# 문서 저장
curl -X POST "https://your-project.supabase.co/rest/v1/documents" \
  -H "apikey: your-service-key" \
  -H "Authorization: Bearer your-service-key" \
  -H "Content-Type: application/json" \
  -H "Prefer: return=representation" \
  -d '{
    "title": "문서 제목",
    "content": "문서 내용...",
    "tags": ["태그1", "태그2"],
    "embedding": [0.123, 0.456, ...],  # OpenAI 임베딩
    "content_type": "text"
  }'

# RPC 함수 호출 (search_documents)
curl -X POST "https://your-project.supabase.co/rest/v1/rpc/search_documents" \
  -H "apikey: your-service-key" \
  -H "Authorization: Bearer your-service-key" \
  -H "Content-Type: application/json" \
  -d '{
    "search_query": "중대재해 예방",
    "query_embedding": [0.123, 0.456, ...],
    "match_threshold": 0.5,
    "match_count": 10
  }'

# 태그로 검색
curl -X POST "https://your-project.supabase.co/rest/v1/rpc/get_documents_by_tag" \
  -H "apikey: your-service-key" \
  -H "Authorization: Bearer your-service-key" \
  -H "Content-Type: application/json" \
  -d '{"tag_name": "안전관리"}'
```

---

## 예시 프롬프트

### 1. 문서 저장 요청

```
다음 회의록을 SBDB에 저장해줘:

제목: 2024년 1월 안전 회의록
태그: 회의록, 안전관리, 2024
내용:
[회의록 내용...]

Python으로 Supabase에 저장하는 코드를 작성하고 실행해줘.
OpenAI 임베딩도 함께 생성해서 저장.
```

### 2. 검색 요청

```
SBDB에서 "중대재해 예방"과 관련된 문서를 검색해줘.

하이브리드 검색 방식으로:
1. 키워드: "중대재해 예방"
2. 벡터 유사도 검색 (OpenAI 임베딩)
3. 상위 5개 결과 반환

각 결과의 제목, 요약, 유사도 점수를 보여줘.
```

### 3. OCR 처리 요청

```
C:/docs/scanned_contract.pdf 파일을 OCR 처리해서 SBDB에 저장해줘.

단계:
1. Google Cloud Vision API로 텍스트 추출
2. 추출된 텍스트를 SBDB에 저장
3. 태그: ["OCR", "계약서", "2024"]

API Key: AIzaSy...
```

### 4. 대량 문서 처리

```
C:/docs/policies/ 폴더의 모든 PDF 파일을 SBDB에 저장해줘.

조건:
- 일반 PDF는 PyPDF2로 텍스트 추출
- 텍스트 추출 실패 시 자동으로 OCR 전환
- 공통 태그: ["정책", "2024"]
- 파일명을 제목으로 사용
```

### 5. 검색 후 요약

```
SBDB에서 "안전 교육"과 관련된 모든 문서를 검색하고,
결과를 종합하여 다음 형식으로 요약해줘:

1. 주요 내용 (3-5줄)
2. 핵심 키워드 5개
3. 관련 문서 목록 (제목 + 링크)
```

---

## 💡 추가 팁

### 대용량 문서 처리

```python
# 8,192 토큰 제한 초과 시 청킹 필요
def chunk_document(content, max_tokens=7500):
    """문서를 작은 청크로 분할"""
    # 문단 단위로 분할
    paragraphs = content.split('\n\n')
    chunks = []
    current_chunk = ""

    for para in paragraphs:
        if len(current_chunk) + len(para) < max_tokens * 4:  # 대략적 계산
            current_chunk += para + "\n\n"
        else:
            chunks.append(current_chunk.strip())
            current_chunk = para + "\n\n"

    if current_chunk:
        chunks.append(current_chunk.strip())

    return chunks

# 각 청크를 개별 문서로 저장
chunks = chunk_document(large_content)
for i, chunk in enumerate(chunks, 1):
    save_document({
        "title": f"{title} (Part {i}/{len(chunks)})",
        "content": chunk,
        "tags": tags + [f"part-{i}"]
    })
```

### NULL 문자 제거

```python
# PostgreSQL은 NULL 문자(\x00)를 허용하지 않음
content = content.replace('\x00', '')
```

### 자동 제목 생성

```python
# OpenAI로 자동 제목 생성
def generate_title(content):
    response = openai.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": "문서 내용을 보고 간결한 제목을 생성하세요."},
            {"role": "user", "content": content[:1000]}  # 첫 1000자만 사용
        ]
    )
    return response.choices[0].message.content
```

---

## 🔐 보안 주의사항

1. **API Key 노출 방지**
   - 환경 변수 사용 (`os.getenv()`)
   - 코드에 직접 하드코딩 금지
   - GitHub 등에 업로드 시 `.env` 파일 제외

2. **Supabase Service Key**
   - Row Level Security (RLS) 비활성화된 경우 주의
   - 서버 사이드에서만 사용
   - 클라이언트에 노출 금지

3. **데이터 검증**
   - 입력 데이터 sanitize
   - SQL Injection 방지
   - 파일 크기 제한

---

## 📚 참고 자료

- **Supabase 문서**: https://supabase.com/docs
- **OpenAI Embeddings**: https://platform.openai.com/docs/guides/embeddings
- **Google Cloud Vision**: https://cloud.google.com/vision/docs
- **pgvector**: https://github.com/pgvector/pgvector

---

## ❓ FAQ

**Q: 웹 AI에서 파일을 직접 업로드할 수 있나요?**
A: Claude.ai는 파일 업로드를 지원합니다. 파일을 첨부하고 "이 파일을 SBDB에 저장해줘"라고 요청하세요.

**Q: 로컬 Python 스크립트를 실행할 수 없는데요?**
A: AI에게 코드를 작성해달라고 요청하고, 코드를 복사하여 로컬에서 실행하거나, Jupyter Notebook 등을 통해 실행하세요.

**Q: 검색 결과가 정확하지 않아요.**
A: `match_threshold` 값을 조정하세요 (0.3~0.7 권장). 너무 높으면 결과가 적고, 너무 낮으면 무관한 결과가 많습니다.

**Q: OCR 비용이 부담됩니다.**
A: Tesseract (무료)를 사용하거나, 문서 개수를 줄이세요. Google Vision은 월 1,000건까지 무료입니다.

---

## 📞 문의

문제가 발생하면 다음 정보를 포함하여 문의하세요:

- Python 버전
- 패키지 버전 (`pip list`)
- 에러 메시지 전문
- 실행한 코드
- Supabase 프로젝트 설정 (RLS, 인덱스 등)
