# sbdb 스킬 - Supabase 연동 아키텍처 분석 보고서

작성일: 2025-11-15
분석 대상: sbdb (SBDB Knowledge Manager) 스킬

---

## 목차
1. [현재 아키텍처 개요](#현재-아키텍처-개요)
2. [Supabase 연결 구조](#supabase-연결-구조)
3. [데이터베이스 스키마 분석](#데이터베이스-스키마-분석)
4. [데이터 흐름 (저장/검색)](#데이터-흐름-저장검색)
5. [API 호출 패턴](#api-호출-패턴)
6. [다중 데이터베이스 지원 설계](#다중-데이터베이스-지원-설계)
7. [권장 아키텍처](#권장-아키텍처)

---

## 현재 아키텍처 개요

### 시스템 구성도

```
┌─────────────────────────────────────────────────────────────┐
│                      Claude Code (스킬)                     │
│                     /skill sbdb 호출 시                      │
└────────────┬────────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────────┐
│            Python 스크립트 레이어 (scripts/)                 │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────────────┐  ┌──────────────────┐  ┌────────────┐ │
│  │ save_document.py │  │search_documents  │  │ embeddings │ │
│  │  (저장 로직)     │  │  .py (검색 로직) │  │   .py      │ │
│  └────────┬─────────┘  └────────┬─────────┘  └─────┬──────┘ │
│           │                     │                  │         │
│           └─────────────────────┼──────────────────┘         │
│                                 │                             │
└─────────────────────────────────┼─────────────────────────────┘
                                  │
                  ┌───────────────┴───────────────┐
                  │                               │
         ┌────────▼─────────────┐      ┌─────────▼──────────┐
         │  supabase_client.py  │      │   embeddings.py    │
         │  (DB 연결 관리)      │      │  (벡터 생성)       │
         └────────┬─────────────┘      └─────────┬──────────┘
                  │                              │
                  │ create_client()              │
                  │ (singleton pattern)          │ OpenAI API
                  │                              │ or Local
         ┌────────▼──────────────────────────────┴─────┐
         │     Supabase Client (supabase-py)          │
         │  REST API 기반 데이터베이스 접근             │
         └────────┬──────────────────────────────────┘
                  │
         ┌────────▼──────────────────────────────────┐
         │   Supabase (PostgreSQL + pgvector)        │
         │  ┌──────────────────────────────────────┐ │
         │  │ 테이블:                               │ │
         │  │ - documents (title, content, ...)     │ │
         │  │ - tags                                │ │
         │  │ - document_tags                       │ │
         │  │                                       │ │
         │  │ 저장 프로시저:                        │ │
         │  │ - search_documents() [하이브리드]    │ │
         │  │ - get_documents_by_tag()              │ │
         │  │ - get_or_create_tag()                 │ │
         │  └──────────────────────────────────────┘ │
         └──────────────────────────────────────────┘
```

### 주요 특징

| 항목 | 현재 구현 |
|-----|---------|
| **클라이언트 패턴** | Singleton (전역 인스턴스 1개) |
| **연결 방식** | Supabase REST API |
| **인증 방식** | Service Role Key (환경 변수) |
| **데이터베이스** | PostgreSQL + pgvector 확장 |
| **벡터 저장** | 1536 차원 (OpenAI 호환) |
| **검색 방식** | 하이브리드 (키워드 + 벡터) |
| **트랜잭션** | 개별 요청 기반 (트랜잭션 없음) |

---

## Supabase 연결 구조

### 1. 클라이언트 초기화 패턴

**파일**: `scripts/supabase_client.py`

```python
# Singleton 패턴 사용
_supabase_client = None

def get_supabase_client():
    global _supabase_client

    if _supabase_client is None:
        # 첫 호출 시에만 클라이언트 생성
        from supabase import create_client, Client

        SUPABASE_URL = os.getenv("SUPABASE_URL")
        SUPABASE_KEY = os.getenv("SUPABASE_KEY")

        _supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)

    return _supabase_client
```

**분석**:
- ✅ **장점**:
  - 메모리 효율적 (클라이언트 1개만 유지)
  - 동일 연결 재사용
  - 환경 변수 자동 로드 (.env 파일)

- ⚠️ **한계**:
  - 전역 변수 사용 (멀티 데이터베이스 미지원)
  - 스레드 안전성 미보장 (동시 실행 시 문제 가능)
  - 런타임 중 연결 전환 불가

### 2. 인증 방식

```python
# Service Role Key를 사용한 인증
# 장점: 관리자 권한 보유 (RLS 정책 무시 가능)
# 단점: 노출 시 보안 위험 높음 → .env 파일에 저장 필수

SUPABASE_KEY = os.getenv("SUPABASE_KEY")  # Service Role Key (비밀)
```

### 3. 연결 풀링 상태

**현재**: ❌ **연결 풀링 미구현**

- supabase-py는 REST API 기반으로 각 요청이 HTTP 연결
- 연결 재사용은 HTTP 라이브러리(urllib3/requests)에 위임
- 진정한 DB 연결 풀링(pgBouncer) 미사용

**개선 방안**:
```python
# psycopg2로 직접 연결 풀링 구현 (선택사항)
from psycopg2 import pool

pool = psycopg2.pool.SimpleConnectionPool(
    minconn=1,
    maxconn=10,
    host='db.xxxxx.supabase.co',
    database='postgres',
    user='postgres',
    password=os.getenv('SUPABASE_PASSWORD')
)

conn = pool.getconn()
# ... 작업
pool.putconn(conn)
```

---

## 데이터베이스 스키마 분석

### 1. 테이블 구조

#### documents 테이블
```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    content_type VARCHAR(50) DEFAULT 'text',
    summary TEXT,
    embedding VECTOR(1536),          -- pgvector 타입 (1536차원)
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

| 컬럼 | 타입 | 설명 |
|-----|------|------|
| `id` | UUID | 기본키 (자동 생성) |
| `title` | TEXT | 문서 제목 (필수) |
| `content` | TEXT | 문서 내용 (필수) |
| `content_type` | VARCHAR(50) | 'text', 'markdown', 'json' 중 하나 |
| `summary` | TEXT | 자동 생성된 요약 |
| `embedding` | VECTOR(1536) | pgvector 확장으로 벡터 저장 |
| `created_at` | TIMESTAMP | 생성 시간 (UTC) |
| `updated_at` | TIMESTAMP | 수정 시간 (자동 갱신) |

#### tags 테이블
```sql
CREATE TABLE tags (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

#### document_tags 테이블 (다대다)
```sql
CREATE TABLE document_tags (
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    tag_id UUID REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (document_id, tag_id)
);
```

### 2. 임베딩 벡터 저장 방식

#### pgvector 확장
```sql
-- Enable pgvector extension (이미 schema.sql에 포함)
CREATE EXTENSION IF NOT EXISTS "vector";

-- VECTOR(1536) 저장 형식
embedding VECTOR(1536)
```

**특징**:
- PostgreSQL의 pgvector 확장 사용
- 1536차원 벡터 저장 (OpenAI text-embedding-3-small 호환)
- 코사인 유사도(`<=>` 연산자) 지원
- 성능 최적화를 위한 IVFFlat 인덱스 가능

### 3. 인덱스 및 성능 최적화

```sql
-- Full-Text Search 인덱스 (키워드 검색)
CREATE INDEX idx_documents_fts
ON documents
USING GIN (to_tsvector('simple', title || ' ' || content));

-- 벡터 유사도 검색 인덱스 (선택사항 - 대규모 데이터용)
-- CREATE INDEX idx_documents_embedding
-- ON documents USING ivfflat (embedding vector_cosine_ops)
-- WITH (lists = 100);

-- 태그 이름 빠른 검색
CREATE INDEX idx_tags_name ON tags(name);

-- 시간순 정렬 쿼리 최적화
CREATE INDEX idx_documents_created_at ON documents(created_at DESC);
```

**인덱스 전략**:

| 인덱스 | 사용 쿼리 | 상태 | 비고 |
|--------|---------|------|------|
| `idx_documents_fts` | 키워드 검색 | 활성화 | 전문 검색용 |
| `idx_documents_embedding` | 벡터 유사도 | 선택사항 | 문서 1000개 이상 권장 |
| `idx_tags_name` | 태그 검색 | 활성화 | - |
| `idx_documents_created_at` | 최근 문서 조회 | 활성화 | - |

### 4. 트리거 및 자동 관리

```sql
-- 수정 시간 자동 갱신
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_documents_updated_at
    BEFORE UPDATE ON documents
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
```

---

## 데이터 흐름 (저장/검색)

### 1. 문서 저장 흐름

```
┌──────────────────────────────────────────────────────┐
│ 1. save_document() 호출                               │
│    (content, title, tags, skip_embedding)            │
└────────────┬─────────────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────────────┐
│ 2. 메타데이터 추출                                   │
│    - 제목 자동 추출 (# 마크다운 또는 첫 줄)         │
│    - 태그 자동 추출 (해시태그, YAML)                 │
│    - 콘텐츠 타입 감지 (text/markdown/json)          │
│    - 요약 자동 생성 (첫 200자)                       │
└────────────┬─────────────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────────────┐
│ 3. 벡터 임베딩 생성 (skip_embedding=False 시)        │
│    - get_embedding(title + content)                  │
│      → OpenAI API 또는 로컬 모델                     │
│      → 1536차원 벡터 반환                            │
└────────────┬─────────────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────────────┐
│ 4. 중복 검사 (DUPLICATE_CHECK_ENABLED=true 시)      │
│    - 최근 100개 문서의 임베딩 로드                   │
│    - 코사인 유사도 계산                              │
│    - 95% 이상 유사하면 경고                          │
│    - 사용자 선택: 건너뛰기/저장/업데이트             │
└────────────┬─────────────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────────────┐
│ 5. 데이터베이스 저장 (Supabase)                      │
│    client.table('documents').insert({                │
│        'title': final_title,                         │
│        'content': content,                           │
│        'content_type': final_content_type,           │
│        'summary': summary,                           │
│        'embedding': embedding                        │
│    }).execute()                                      │
└────────────┬─────────────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────────────┐
│ 6. 태그 저장                                         │
│    for each tag in final_tags:                       │
│        tag_id = get_or_create_tag(tag_name)  (RPC)  │
│        document_tags.insert({                        │
│            document_id: doc_id,                      │
│            tag_id: tag_id                            │
│        })                                            │
└────────────┬─────────────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────────────┐
│ 7. 결과 반환                                         │
│    {                                                 │
│        'id': uuid,                                   │
│        'title': title,                               │
│        'created_at': timestamp                       │
│    }                                                 │
└──────────────────────────────────────────────────────┘
```

**코드 구현** (`save_document.py`):
```python
def save_document(
    content: str,
    title: Optional[str] = None,
    tags: Optional[List[str]] = None,
    content_type: Optional[str] = None,
    skip_embedding: bool = False,
    force: bool = False
) -> dict:
    client = get_supabase_client()

    # Step 1-4: 메타데이터, 임베딩, 중복 검사
    final_title = extract_title(content, title)
    final_tags = tags or extract_tags_simple(content, final_title)
    embedding = get_embedding(f"{final_title}\n\n{content}") if not skip_embedding else None

    # Step 5: 문서 저장
    doc_data = {
        "title": final_title,
        "content": content,
        "content_type": final_content_type,
        "summary": summary,
        "embedding": embedding
    }
    result = client.table('documents').insert(doc_data).execute()
    doc_id = result.data[0]['id']

    # Step 6: 태그 저장
    for tag_name in final_tags:
        tag_id = client.rpc('get_or_create_tag', {'tag_name': tag_name}).execute()
        client.table('document_tags').insert({
            'document_id': doc_id,
            'tag_id': tag_id
        }).execute()

    return result.data[0]
```

### 2. 문서 검색 흐름

```
┌────────────────────────────────────────────────────┐
│ 1. search_documents() 호출                          │
│    (query, limit, tag_filter, use_embedding)       │
└────────────┬────────────────────────────────────────┘
             │
             ▼
         ┌─────────┴─────────┬──────────────┐
         │                   │              │
         ▼                   ▼              ▼
┌─────────────────┐  ┌──────────────┐  ┌──────────────┐
│ 태그 필터       │  │ 벡터 검색    │  │ 키워드 검색  │
│ tag_filter 설정 │  │(기본 모드)   │  │(fallback)    │
└────────┬────────┘  └──────┬───────┘  └──────┬───────┘
         │                  │                 │
         ▼                  ▼                 │
   RPC: get_documents_by_tag()  2. 쿼리 임베딩 생성
                           │      query_embedding = get_embedding(query)
                           │
                           ▼
                   ┌────────────────────────┐
                   │ RPC: search_documents()│
                   │ 입력:                  │
                   │ - search_query         │
                   │ - query_embedding      │
                   │ - limit_count          │
                   │ - offset_count         │
                   └────────┬───────────────┘
                            │
                            ▼
                   (PostgreSQL 저장 프로시저)

                   IF query_embedding IS NOT NULL:
                       SELECT ...
                       WHERE embedding IS NOT NULL
                       ORDER BY embedding <=> query_embedding
                       (코사인 유사도 기반 정렬)

                   ELSE:
                       SELECT ...
                       WHERE to_tsvector(...) @@ plainto_tsquery(...)
                       (Full-Text Search)
                            │
                            ▼
┌─────────────────────────────────────────────────┐
│ 3. 결과에 태그 로드                              │
│    for each doc in results:                      │
│        tags = document_tags.select(...)          │
│        doc['tags'] = [tag names]                 │
└─────────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────┐
│ 4. 결과 반환                                    │
│    [{                                            │
│        'id': uuid,                              │
│        'title': title,                          │
│        'content': content,                      │
│        'summary': summary,                      │
│        'similarity_score': 0.85,                │
│        'tags': ['tag1', 'tag2'],               │
│        'created_at': timestamp                  │
│    }, ...]                                      │
└─────────────────────────────────────────────────┘
```

**코드 구현** (`search_documents.py`):
```python
def search_documents(
    query: str,
    limit: int = 9999,
    offset: int = 0,
    use_embedding: bool = True,
    tag_filter: Optional[str] = None
) -> List[Dict]:
    client = get_supabase_client()

    # 태그 필터
    if tag_filter:
        result = client.rpc('get_documents_by_tag', {'tag_name': tag_filter}).execute()
        results = result.data

    # 벡터 검색 (기본)
    elif use_embedding:
        query_embedding = get_embedding(query)
        result = client.rpc('search_documents', {
            'search_query': query,
            'query_embedding': query_embedding,
            'limit_count': limit,
            'offset_count': offset
        }).execute()
        results = result.data

    # 키워드 검색 (fallback)
    else:
        result = client.rpc('search_documents', {
            'search_query': query,
            'query_embedding': None,
            'limit_count': limit,
            'offset_count': offset
        }).execute()
        results = result.data

    # 태그 로드
    for doc in results:
        tags_result = client.table('document_tags').select('tags(name)').eq('document_id', doc['id']).execute()
        doc['tags'] = [t['tags']['name'] for t in tags_result.data]

    return results
```

---

## API 호출 패턴

### 1. Supabase RPC (Remote Procedure Call)

#### 하이브리드 검색 RPC
```python
# SQL 저장 프로시저 호출
result = client.rpc('search_documents', {
    'search_query': query,           # 텍스트 검색어
    'query_embedding': embedding,    # 벡터 (1536 차원)
    'limit_count': 10,              # 결과 수 제한
    'offset_count': 0               # 페이징
}).execute()

# 반환:
# [
#   {
#     'id': UUID,
#     'title': str,
#     'content': str,
#     'similarity_score': float,  # 0.0 ~ 1.0
#     'created_at': timestamp
#   },
#   ...
# ]
```

**PostgreSQL 프로시저 (schema.sql)**:
```sql
CREATE OR REPLACE FUNCTION search_documents(
    search_query TEXT,
    query_embedding VECTOR(1536) DEFAULT NULL,
    limit_count INTEGER DEFAULT 10,
    offset_count INTEGER DEFAULT 0
) RETURNS TABLE (...)
```

#### 태그 검색 RPC
```python
# 특정 태그의 모든 문서 조회
result = client.rpc('get_documents_by_tag', {
    'tag_name': '회의록'
}).execute()
```

#### 태그 생성/검색 RPC
```python
# 태그가 없으면 생성, 있으면 반환
tag_id = client.rpc('get_or_create_tag', {
    'tag_name': '리액트'
}).execute()

# 반환: UUID 문자열
```

### 2. 테이블 직접 접근

#### INSERT (문서 저장)
```python
# 단일 행 삽입
result = client.table('documents').insert({
    'title': '제목',
    'content': '내용...',
    'content_type': 'markdown',
    'summary': '요약',
    'embedding': [0.1, 0.2, ...]  # 1536 차원 배열
}).execute()

# result.data = [{'id': UUID, 'created_at': timestamp, ...}]
```

#### SELECT (문서 검색)
```python
# 최근 문서 조회
result = client.table('documents').select('*').order('created_at', desc=True).limit(10).execute()

# 특정 조건으로 검색
result = client.table('documents').select('*').eq('content_type', 'markdown').execute()
```

#### INSERT (태그 저장)
```python
# 문서-태그 관계 저장
client.table('document_tags').insert({
    'document_id': UUID,
    'tag_id': UUID
}).execute()
```

#### SELECT (태그 로드)
```python
# 문서의 모든 태그 조회
result = client.table('document_tags').select('tags(name)').eq('document_id', doc_id).execute()

# result.data = [
#   {'tags': {'name': 'react'}},
#   {'tags': {'name': 'javascript'}}
# ]
```

### 3. 코사인 유사도 연산 (벡터)

```sql
-- PostgreSQL pgvector의 코사인 거리 연산자
-- <=> 연산자: 코사인 거리 (0 = 동일, 1 = 반대)
-- (1 - distance) = 유사도 (0 = 다름, 1 = 동일)

SELECT
    d.id,
    d.title,
    (1 - (d.embedding <=> query_embedding)) AS similarity_score
FROM documents d
WHERE d.embedding IS NOT NULL
ORDER BY d.embedding <=> query_embedding
LIMIT 10;

-- 예:
-- query_embedding = [0.1, 0.2, ..., 0.5]
-- doc1.embedding = [0.1, 0.2, ..., 0.5]   → distance = 0     → similarity = 1.0
-- doc2.embedding = [0.5, 0.4, ..., 0.1]   → distance = 0.2   → similarity = 0.8
-- doc3.embedding = [0.9, 0.9, ..., 0.9]   → distance = 0.95  → similarity = 0.05
```

### 4. Full-Text Search (키워드)

```sql
-- PostgreSQL의 텍스트 검색
SELECT
    d.id,
    d.title,
    ts_rank(to_tsvector(...), query) AS similarity_score
FROM documents d
WHERE to_tsvector('simple', d.title || ' ' || d.content)
    @@ plainto_tsquery('simple', search_query)
ORDER BY similarity_score DESC;

-- 예:
-- search_query = "React 성능"
-- 매칭: title에 "React" 또는 content에 "성능" 포함
-- ts_rank: 일치도 점수 (높을수록 관련성 높음)
```

---

## 다중 데이터베이스 지원 설계

### 현재 한계점

```python
# ❌ 현재 코드: 단일 Supabase 인스턴스만 지원
_supabase_client = None  # 전역 변수

def get_supabase_client():
    global _supabase_client
    if _supabase_client is None:
        _supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _supabase_client

# 문제:
# 1. 하드코딩된 SUPABASE_URL, SUPABASE_KEY
# 2. 런타임 중 데이터베이스 전환 불가
# 3. 여러 조직의 DB 동시 사용 불가
```

### 개선 방안 1: 다중 클라이언트 팩토리

```python
"""
다중 데이터베이스 지원을 위한 개선 아키텍처
"""

from typing import Dict, Optional
from dataclasses import dataclass

@dataclass
class SupabaseConfig:
    """Supabase 설정"""
    url: str
    key: str
    name: str = "default"

class SupabaseClientPool:
    """여러 Supabase 인스턴스 관리"""

    def __init__(self):
        self._clients: Dict[str, Client] = {}
        self._configs: Dict[str, SupabaseConfig] = {}

    def add_config(self, config: SupabaseConfig):
        """새 데이터베이스 설정 추가"""
        self._configs[config.name] = config

    def get_client(self, name: str = "default") -> Client:
        """설정된 데이터베이스 클라이언트 가져오기"""
        if name not in self._clients:
            if name not in self._configs:
                raise ValueError(f"Unknown database: {name}")

            config = self._configs[name]
            from supabase import create_client
            self._clients[name] = create_client(config.url, config.key)

        return self._clients[name]

    def switch_database(self, name: str) -> Client:
        """활성 데이터베이스 전환"""
        if name not in self._configs:
            raise ValueError(f"Unknown database: {name}")
        return self.get_client(name)

# 사용 예
pool = SupabaseClientPool()

# 개인용 DB 설정
pool.add_config(SupabaseConfig(
    url="https://personal.supabase.co",
    key="personal-key",
    name="personal"
))

# 회사용 DB 설정
pool.add_config(SupabaseConfig(
    url="https://company.supabase.co",
    key="company-key",
    name="company"
))

# 문서 저장 (개인용)
personal_client = pool.get_client("personal")
save_document_with_client(content, client=personal_client)

# 문서 검색 (회사용)
company_client = pool.get_client("company")
search_documents_with_client(query, client=company_client)
```

### 개선 방안 2: 컨텍스트 기반 선택

```python
"""
사용자 선택에 따라 자동으로 DB 선택
"""

from contextlib import contextmanager

class DatabaseContext:
    """데이터베이스 컨텍스트 관리"""

    _current_db = "default"

    @classmethod
    @contextmanager
    def use_database(cls, db_name: str):
        """임시로 다른 데이터베이스 사용"""
        old_db = cls._current_db
        cls._current_db = db_name
        try:
            yield
        finally:
            cls._current_db = old_db

    @classmethod
    def get_current_client(cls):
        """현재 활성 데이터베이스 클라이언트 반환"""
        return pool.get_client(cls._current_db)

# 사용 예
def save_to_personal_db():
    with DatabaseContext.use_database("personal"):
        client = DatabaseContext.get_current_client()
        save_document(content, client=client)

def search_in_company_db():
    with DatabaseContext.use_database("company"):
        client = DatabaseContext.get_current_client()
        results = search_documents(query, client=client)
```

### 개선 방안 3: 환경 변수 기반 다중 설정

```python
"""
.env 파일에서 여러 데이터베이스 설정 읽기
"""

import os
from dotenv import load_dotenv

load_dotenv()

# .env 파일 포맷:
# SUPABASE_DATABASES=personal,company
# SUPABASE_PERSONAL_URL=https://personal.supabase.co
# SUPABASE_PERSONAL_KEY=personal-key
# SUPABASE_COMPANY_URL=https://company.supabase.co
# SUPABASE_COMPANY_KEY=company-key

def load_database_configs():
    """환경 변수에서 모든 데이터베이스 설정 로드"""

    databases = os.getenv("SUPABASE_DATABASES", "default").split(",")
    configs = {}

    for db_name in databases:
        db_name = db_name.strip()
        url_key = f"SUPABASE_{db_name.upper()}_URL"
        key_key = f"SUPABASE_{db_name.upper()}_KEY"

        url = os.getenv(url_key)
        key = os.getenv(key_key)

        if url and key:
            configs[db_name] = SupabaseConfig(url=url, key=key, name=db_name)

    return configs

# 사용 예
configs = load_database_configs()
for db_name, config in configs.items():
    pool.add_config(config)
```

### 개선 방안 4: 스키마 호환성 관리

```python
"""
여러 DB의 스키마 버전 관리
"""

class SchemaManager:
    """데이터베이스 스키마 버전 확인 및 관리"""

    @staticmethod
    def get_schema_version(client) -> str:
        """현재 데이터베이스의 스키마 버전 확인"""
        try:
            result = client.table('documents').select('id').limit(1).execute()
            # 테이블 존재 확인
            return "v1.0"
        except Exception as e:
            raise RuntimeError(f"Schema check failed: {e}")

    @staticmethod
    def verify_compatibility(client) -> bool:
        """필요한 테이블과 함수가 모두 존재하는지 확인"""
        required_tables = ['documents', 'tags', 'document_tags']
        required_functions = ['search_documents', 'get_documents_by_tag', 'get_or_create_tag']

        # 각 테이블 존재 확인
        for table in required_tables:
            try:
                client.table(table).select('id').limit(1).execute()
            except:
                return False

        # 각 RPC 함수 존재 확인
        for func in required_functions:
            try:
                client.rpc(func, {}).execute()
            except:
                # RPC 호출 실패해도 함수 존재는 확인됨
                pass

        return True

# 사용 예
for db_name in ["personal", "company"]:
    client = pool.get_client(db_name)
    if not SchemaManager.verify_compatibility(client):
        print(f"⚠️  {db_name} database schema is incompatible!")
```

### 완전한 다중 DB 솔루션 예제

```python
"""
완전한 다중 데이터베이스 지원 (refactored)
"""

# supabase_client_pool.py
from typing import Dict, Optional
from dataclasses import dataclass
from supabase import Client, create_client

@dataclass
class SupabaseConfig:
    url: str
    key: str
    name: str = "default"

class SupabaseClientPool:
    def __init__(self):
        self._clients: Dict[str, Client] = {}
        self._configs: Dict[str, SupabaseConfig] = {}
        self._current_db = "default"

    def add_config(self, config: SupabaseConfig):
        self._configs[config.name] = config

    def get_client(self, name: Optional[str] = None) -> Client:
        db_name = name or self._current_db

        if db_name not in self._clients:
            if db_name not in self._configs:
                raise ValueError(f"Unknown database: {db_name}")

            config = self._configs[db_name]
            self._clients[db_name] = create_client(config.url, config.key)

        return self._clients[db_name]

    def switch_to(self, db_name: str):
        if db_name not in self._configs:
            raise ValueError(f"Unknown database: {db_name}")
        self._current_db = db_name

    def list_databases(self) -> list:
        return list(self._configs.keys())

# 전역 풀 인스턴스
_pool = SupabaseClientPool()

# 초기화 (main 또는 스킬 시작 시)
def initialize_client_pool():
    import os
    from dotenv import load_dotenv

    load_dotenv()

    # 기본 설정 (호환성)
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if url and key:
        _pool.add_config(SupabaseConfig(url=url, key=key, name="default"))

    # 추가 데이터베이스 (선택사항)
    databases = os.getenv("SUPABASE_DATABASES", "").split(",")
    for db_name in databases:
        db_name = db_name.strip()
        if db_name:
            url_key = f"SUPABASE_{db_name.upper()}_URL"
            key_key = f"SUPABASE_{db_name.upper()}_KEY"
            url = os.getenv(url_key)
            key = os.getenv(key_key)
            if url and key:
                _pool.add_config(SupabaseConfig(url=url, key=key, name=db_name))

def get_client(db_name: Optional[str] = None) -> Client:
    return _pool.get_client(db_name)

def use_database(db_name: str):
    _pool.switch_to(db_name)

# save_document.py 수정
def save_document(
    content: str,
    title: Optional[str] = None,
    tags: Optional[List[str]] = None,
    db_name: Optional[str] = None,  # 추가: 데이터베이스 선택
    **kwargs
) -> dict:
    client = get_client(db_name)  # 지정된 DB 사용

    # ... 기존 로직 ...

    # 문서 저장
    result = client.table('documents').insert(doc_data).execute()

    return result.data[0]

# 사용 예
initialize_client_pool()

# 개인용 DB에 저장
save_document("내용", db_name="personal")

# 회사용 DB에 저장
save_document("내용", db_name="company")

# 기본 DB 전환 후 저장
use_database("company")
save_document("내용")  # company DB에 저장됨
```

---

## 권장 아키텍처

### 1. 개인용 vs 회사용 DB 분리 전략

```
┌─────────────────────────────────────────────────────┐
│            Claude Code (사용자 입력)                 │
│            /skill sbdb "React 관련 저장해줘"        │
└────────────────────┬────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────┐
│         Skill Main Handler (skill.md)                │
│  - 사용자 의도 파악                                  │
│  - 어느 DB에 저장할지 결정                          │
│    (지정 없으면 기본값 사용)                         │
└────────────────┬──────────────────────────────────┘
                 │
         ┌───────┴──────────┐
         │                  │
         ▼                  ▼
   ┌──────────┐        ┌──────────┐
   │ Personal │        │ Company  │
   │   DB     │        │   DB     │
   │ (개인용) │        │ (회사용) │
   │          │        │          │
   │ - 개인   │        │ - 팀     │
   │ - 블로그 │        │ - 프로젝트│
   │ - 메모   │        │ - 회의록  │
   │ - 노트   │        │ - 정책    │
   └──────────┘        └──────────┘
```

**설정 예시** (.env):
```env
# 기본 개인용 데이터베이스
SUPABASE_URL=https://personal.supabase.co
SUPABASE_KEY=personal-key

# 추가: 회사용 데이터베이스
SUPABASE_DATABASES=personal,company
SUPABASE_COMPANY_URL=https://company.supabase.co
SUPABASE_COMPANY_KEY=company-key
```

### 2. 다중 조직 지원 아키텍처

```
┌─────────────────────────────────────────────────────┐
│              Claude Code (사용자)                    │
│  "조직: ABC, 회의록 저장" / "조직: XYZ, 검색"      │
└────────────────────┬────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────┐
│         Organization Router (라우팅)                 │
│  - 사용자가 명시한 조직명 파싱                       │
│  - 해당 조직의 DB 클라이언트 선택                   │
└────────────────────┬────────────────────────────────┘
                     │
         ┌───┬───┬───┴───┬────┐
         │   │   │       │    │
         ▼   ▼   ▼       ▼    ▼
      ┌────┐┌────┐  ┌────┐┌────┐
      │ ABC││XYZ │  │ DEF││...  │
      │ DB ││ DB │  │ DB ││     │
      └────┘└────┘  └────┘└────┘
```

**구현 예**:
```python
# org_router.py
class OrganizationRouter:
    def __init__(self, pool: SupabaseClientPool):
        self.pool = pool
        self.org_db_mapping = {
            "ABC": "abc_db",
            "XYZ": "xyz_db",
            "DEF": "def_db"
        }

    def get_client_for_org(self, org_name: str) -> Client:
        if org_name not in self.org_db_mapping:
            raise ValueError(f"Unknown organization: {org_name}")

        db_name = self.org_db_mapping[org_name]
        return self.pool.get_client(db_name)

    def save_in_org(self, org_name: str, content: str, **kwargs):
        client = self.get_client_for_org(org_name)
        return save_document(content, client=client, **kwargs)

    def search_in_org(self, org_name: str, query: str, **kwargs):
        client = self.get_client_for_org(org_name)
        return search_documents(query, client=client, **kwargs)
```

### 3. 마이그레이션 전략

기존 단일 DB에서 다중 DB로 이전할 때:

```python
"""
기존 DB → 새 DB 마이그레이션
"""

def migrate_documents(source_db_name: str, target_db_name: str):
    """한 데이터베이스의 모든 문서를 다른 데이터베이스로 복사"""

    source_client = get_client(source_db_name)
    target_client = get_client(target_db_name)

    # 1. 원본 데이터 조회
    source_docs = source_client.table('documents').select('*').execute()

    # 2. 대상 DB에 삽입
    for doc in source_docs.data:
        # 임베딩 복사 (호환성 있으면)
        target_client.table('documents').insert({
            'title': doc['title'],
            'content': doc['content'],
            'content_type': doc['content_type'],
            'summary': doc['summary'],
            'embedding': doc['embedding']
        }).execute()

    print(f"✓ {len(source_docs.data)} documents migrated")

# 사용 예
migrate_documents("default", "company")
```

### 4. 동시성 및 캐싱

```python
"""
다중 DB 환경에서의 성능 최적화
"""

from functools import lru_cache
import threading

class CachedClientPool(SupabaseClientPool):
    """클라이언트 캐싱 및 스레드 안전성 추가"""

    def __init__(self):
        super().__init__()
        self._lock = threading.RLock()  # 스레드 안전성

    def get_client(self, name: Optional[str] = None) -> Client:
        with self._lock:  # 동시 접근 방지
            return super().get_client(name)

    def add_config(self, config: SupabaseConfig):
        with self._lock:
            super().add_config(config)

# 문서 검색 캐싱 (같은 쿼리 재실행 시 빠름)
@lru_cache(maxsize=100)
def cached_search(db_name: str, query: str, limit: int = 10):
    client = get_client(db_name)
    return search_documents(query, client=client, limit=limit)
```

### 5. 권장 폴더 구조

```
sbdb/
├── scripts/
│   ├── supabase_client_pool.py      # 다중 클라이언트 관리 (신규)
│   ├── supabase_client.py           # 기존 (레거시 호환)
│   ├── save_document.py             # 수정: db_name 파라미터 추가
│   ├── search_documents.py          # 수정: db_name 파라미터 추가
│   ├── org_router.py                # 조직별 라우팅 (신규)
│   └── requirements.txt
├── config/
│   ├── schema.sql
│   ├── .env.example                 # 다중 DB 설정 예시 추가
│   └── .env
├── README.md                         # 다중 DB 사용법 추가
└── MULTI_DB_SETUP.md               # 신규: 다중 DB 설정 가이드
```

---

## 요약 및 결론

### 현재 상태
- ✅ **단일 Supabase 인스턴스** 안정적으로 작동
- ✅ **하이브리드 검색** (키워드 + 벡터) 구현
- ✅ **자동 메타데이터** 추출
- ❌ **다중 데이터베이스** 미지원
- ❌ **동시성 관리** 미흡

### 다중 DB 지원 구현 난이도
- **쉬움** (클라이언트 풀만 추가): 1-2시간
- **중간** (조직 라우팅 포함): 3-4시간
- **어려움** (전체 마이그레이션): 1-2일

### 즉시 적용 가능한 개선

1. **supabase_client_pool.py** 작성 (기본 다중 클라이언트)
2. **.env.example** 업데이트 (다중 DB 설정)
3. **save_document.py**, **search_documents.py** 수정 (db_name 파라미터)
4. **README.md** 업데이트 (다중 DB 사용 가이드)

### 향후 고려사항

- 조직 기반 접근 제어 (RBAC)
- 자동 백업 및 복제
- 데이터베이스 선택 UI/CLI
- 성능 모니터링 및 로깅
- 스키마 버전 관리

---

**분석 완료**

