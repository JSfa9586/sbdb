# sbdb Supabase 연동 - 아키텍처 요약

**작성일**: 2025-11-15
**분석 범위**: sbdb 스킬 v1.0
**타겟**: 다중 데이터베이스 지원 검토

---

## 핵심 발견사항

### 1. 현재 연결 구조

| 항목 | 상세 |
|-----|------|
| **클라이언트 패턴** | Singleton (전역 1개) |
| **연결 방식** | REST API (HTTP 기반) |
| **인증** | Service Role Key |
| **연결 풀링** | ❌ 미구현 |
| **스레드 안전성** | ⚠️ 미보장 |

```python
# 현재: 단일 전역 클라이언트
_supabase_client = None

def get_supabase_client():
    global _supabase_client
    if _supabase_client is None:
        _supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _supabase_client
```

**한계**: 환경 변수에 하드코딩된 URL/KEY로 인해 런타임 중 DB 전환 불가

---

## 데이터베이스 스키마

### 핵심 테이블

```
documents (문서 저장)
├── id: UUID (PK)
├── title: TEXT
├── content: TEXT
├── embedding: VECTOR(1536)  ← pgvector 확장
├── summary: TEXT
├── content_type: VARCHAR(50)
├── created_at: TIMESTAMP
└── updated_at: TIMESTAMP (자동 갱신)

tags (태그)
├── id: UUID (PK)
└── name: VARCHAR(100) (UNIQUE)

document_tags (다대다 관계)
├── document_id: UUID (FK)
└── tag_id: UUID (FK)
```

### 벡터 저장
- **형식**: `VECTOR(1536)` pgvector 타입
- **차원**: 1536 (OpenAI text-embedding-3-small 호환)
- **연산**: 코사인 유사도 (`<=>` 연산자)
- **인덱싱**: IVFFlat 인덱스 (선택사항)

### 저장 프로시저 (RPC)

| 함수 | 용도 |
|-----|------|
| `search_documents()` | 하이브리드 검색 (벡터 + 키워드) |
| `get_documents_by_tag()` | 태그별 문서 조회 |
| `get_or_create_tag()` | 태그 생성/조회 |

---

## 데이터 흐름

### 문서 저장 (7단계)

```
사용자 입력 (content)
    ↓
메타데이터 추출 (제목, 태그, 타입)
    ↓
벡터 임베딩 생성 (OpenAI/로컬)
    ↓
중복 검사 (코사인 유사도)
    ↓
documents 테이블 INSERT
    ↓
document_tags 테이블에 태그 저장 (RPC: get_or_create_tag)
    ↓
결과 반환 (doc_id, created_at)
```

**핵심 코드** (`save_document.py`):
```python
# 1. 메타데이터
title = extract_title(content)
tags = extract_tags_simple(content, title)

# 2. 임베딩
embedding = get_embedding(f"{title}\n\n{content}")

# 3. DB 저장
result = client.table('documents').insert({
    'title': title,
    'content': content,
    'embedding': embedding
}).execute()

# 4. 태그 저장
for tag_name in tags:
    tag_id = client.rpc('get_or_create_tag', {'tag_name': tag_name}).execute()
    client.table('document_tags').insert({
        'document_id': result.data[0]['id'],
        'tag_id': tag_id
    }).execute()
```

### 문서 검색 (3가지 모드)

```
사용자 쿼리
    ↓
┌─────┴─────┬──────────────┐
│           │              │
벡터검색   태그필터    키워드검색
│           │              │
쿼리 임베딩  RPC:get_    FTS쿼리
생성        documents
│          _by_tag     │
└─────┬─────┼──────────┘
      │     │
      RPC: search_documents()
      (PostgreSQL 저장 프로시저)
      │
    (ORDER BY embedding <=> query_embedding)
    또는 (Full-Text Search)
      │
      ▼
   결과 반환 + 태그 로드
```

**성능**:
- 벡터 검색: 1-2초 (임베딩 생성 포함)
- 키워드 검색: 100ms (빠름)
- 태그 검색: 10ms (매우 빠름)

---

## API 호출 패턴

### RPC (Remote Procedure Call)
```python
# 하이브리드 검색
client.rpc('search_documents', {
    'search_query': "React 성능",
    'query_embedding': [0.1, 0.2, ...],  # 1536 차원
    'limit_count': 10
}).execute()

# 태그 검색
client.rpc('get_documents_by_tag', {'tag_name': '회의록'}).execute()

# 태그 생성/조회
client.rpc('get_or_create_tag', {'tag_name': 'react'}).execute()
```

### 직접 테이블 접근
```python
# INSERT
client.table('documents').insert(doc_data).execute()

# SELECT
client.table('documents').select('*').eq('content_type', 'markdown').execute()

# UPDATE (사용 안 함)
client.table('documents').update({'title': 'new'}).eq('id', doc_id).execute()

# DELETE (사용 안 함)
client.table('documents').delete().eq('id', doc_id).execute()
```

---

## 다중 DB 지원 가능성

### 현재 상태: ❌ 미지원

**문제**:
1. 전역 변수 `_supabase_client` 사용
2. URL/KEY가 환경 변수에 하드코딩
3. 런타임 중 전환 메커니즘 없음

### 개선 가능성: ✅ 높음

**복잡도**: 낮음 (1-2시간)

**개선 방안**:
1. **클라이언트 풀** 구현 (Dict 기반)
2. **.env** 포맷 확장 (다중 DB 설정)
3. **스크립트** 수정 (db_name 파라미터)

---

## 권장 아키텍처 (개인용/회사용 분리)

### 단계 1: 클라이언트 풀 추가

```python
# supabase_client_pool.py (신규)
class SupabaseClientPool:
    def __init__(self):
        self._clients = {}  # {'personal': client1, 'company': client2}
        self._configs = {}

    def get_client(self, name: Optional[str] = None):
        # 캐시된 클라이언트 반환
        ...
```

### 단계 2: 환경 변수 확장

```env
# 기본 (호환성)
SUPABASE_URL=https://personal.supabase.co
SUPABASE_KEY=personal-key

# 추가
SUPABASE_DATABASES=personal,company
SUPABASE_COMPANY_URL=https://company.supabase.co
SUPABASE_COMPANY_KEY=company-key
```

### 단계 3: 스크립트 수정

```python
# save_document.py
def save_document(
    content: str,
    ...,
    db_name: Optional[str] = None  # 추가
) -> dict:
    client = get_client(db_name)  # 풀에서 가져오기
    ...
```

### 결과 아키텍처

```
Claude Code
    ↓
/skill sbdb "조직: ABC, 회의록 저장"
    ↓
스킬 프롬프트 (조직 파싱)
    ↓
save_document(..., db_name="abc_db")
    ↓
SupabaseClientPool.get_client("abc_db")
    ↓
[ABC 회사용 Supabase]
```

---

## 임베딩 시스템

### 현재 지원

| 모델 | 비용 | 속도 | 품질 | 프라이버시 |
|-----|------|------|------|----------|
| OpenAI | $0.02/1M | 빠름 | 최고 | ❌ |
| 로컬 (멀티) | 무료 | 느림 | 높음 | ✅ |
| 로컬 (한국어) | 무료 | 느림 | 최고 | ✅ |

**자동 선택 로직**:
```python
if korean_text_ratio > 85%:
    use KR-SBERT (무료, 최고 품질)
else:
    use OpenAI (또는 멀티링걸)
```

### 임베딩 호환성
- 모든 벡터: 1536차원 (OpenAI 호환)
- KR-SBERT: 768차원 → 자동 패딩 (1536)

---

## 성능 최적화

### 인덱스 전략

| 인덱스 | 용도 | 상태 | 성능 |
|-------|------|------|------|
| `idx_documents_fts` | 키워드 검색 | ✅ 활성 | 100ms |
| `idx_documents_embedding` | 벡터 검색 | ⏸️ 선택 | 1-2초 |
| `idx_tags_name` | 태그 검색 | ✅ 활성 | 10ms |
| `idx_documents_created_at` | 시간순 정렬 | ✅ 활성 | 50ms |

**권장**: 문서 1000개 이상일 때 `idx_documents_embedding` 활성화

### 연결 풀링
- **현재**: HTTP 기반 (자동 재사용)
- **미사용**: psycopg2 풀링 (선택사항, 대규모 트래픽 시)

---

## 보안 고려사항

### 인증
- ✅ Service Role Key (관리자 권한)
- ✅ .env 파일에 저장 (버전 관리 제외)
- ❌ API Key 노출 주의

### RLS (Row Level Security)
- **현재**: Service Role Key 사용으로 무시
- **권장**: 멀티테넌트 시 RLS 정책 구현

### 데이터 보호
- 암호화: Supabase (TLS)
- 백업: Supabase 자동 백업

---

## 마이그레이션 경로

### Phase 1: 단일 DB 최적화 (현재)
- ✅ Singleton 클라이언트 안정적
- ✅ 하이브리드 검색 작동
- ⚠️ 다중 DB 지원 없음

### Phase 2: 다중 DB 추가 (권장)
- 클라이언트 풀 구현 (1-2시간)
- 기존 코드 호환성 유지
- 개인/회사 DB 분리

### Phase 3: 조직별 라우팅 (선택)
- 자동 조직 감지
- 권한 기반 접근 제어
- 감사 로깅

---

## 체크리스트: 다중 DB 구현

### 구현 (2-3시간)
- [ ] `supabase_client_pool.py` 작성
- [ ] `save_document.py` 수정 (db_name 추가)
- [ ] `search_documents.py` 수정 (db_name 추가)
- [ ] `list_documents.py`, `update_document.py`, `delete_document.py` 수정
- [ ] `test_multi_db.py` 작성

### 설정 (1시간)
- [ ] `.env.example` 업데이트
- [ ] `.env` 파일 설정
- [ ] 각 데이터베이스 테스트

### 문서화 (1시간)
- [ ] README.md 업데이트
- [ ] skill.md 업데이트
- [ ] 마이그레이션 가이드

### 테스트 (1시간)
- [ ] 단일 DB 호환성 확인
- [ ] 다중 DB 저장/검색 테스트
- [ ] 조직 라우팅 테스트

**총 소요 시간**: 5-7시간

---

## 결론

### 현재 상태 평가
- **안정성**: ✅ 우수 (Singleton 패턴)
- **기능**: ✅ 충분 (하이브리드 검색)
- **확장성**: ⚠️ 제한적 (단일 DB)

### 다중 DB 지원
- **필요성**: 높음 (조직별/개인용 분리)
- **구현 난이도**: 낮음 (기존 코드 변경 최소)
- **호환성**: 완벽 (기존 코드 계속 작동)

### 다음 스텝
1. **즉시**: 클라이언트 풀 구현
2. **1주일 내**: 다중 DB 테스트 완료
3. **2주일 내**: 사용자에게 배포

---

**분석 완료** ✓

더 자세한 정보:
- `SUPABASE_ARCHITECTURE_ANALYSIS.md` - 상세 아키텍처 분석
- `MULTI_DB_IMPLEMENTATION_GUIDE.md` - 구현 가이드

