# SBDB 웹 사용 가이드 요약

> **최신 업데이트**: 2025-01-13 - 현재 시스템 구조 반영

SBDB를 웹 브라우저 기반 AI (Claude.ai, ChatGPT)에서 사용하기 위한 가이드입니다.

## ✅ 현재 상태

- ✅ **로컬 Python 스크립트**: 완전히 작동
- ✅ **Edge Functions**: 배포 완료 및 운영 중 (`search`, `save`)
- ✅ **웹 사용 가이드**: 준비 완료 및 사용 가능
- 🌐 **API 엔드포인트**: `https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1`

## 📚 문서 구조

### 1. [DEPLOYED_API_GUIDE.md](./DEPLOYED_API_GUIDE.md) ⭐ **최신**
**배포된 API 상세 가이드**
- 실제 배포된 Edge Functions API 스펙
- Search & Save API 완전한 문서
- cURL 및 JavaScript 예시
- 에러 처리 및 문제 해결
- **추천**: 웹 AI에서 사용하는 경우 필수

### 2. [CLAUDE_WEB_INSTRUCTIONS.md](./CLAUDE_WEB_INSTRUCTIONS.md) 📋
**웹 AI 사용 지침**
- Claude.ai / ChatGPT용 프롬프트 템플릿
- sbdb 명령어 사용법
- 응답 가이드라인 및 예시
- **추천**: 웹 AI에 복사해서 바로 사용

### 3. [WEB_QUICK_START.md](./WEB_QUICK_START.md) ⚡
**5분 빠른 시작 가이드**
- 즉시 사용 가능한 프롬프트
- 단계별 시작 방법
- 주요 기능 예시
- **추천**: 처음 사용하는 경우

### 4. [WEB_USAGE_GUIDE.md](./WEB_USAGE_GUIDE.md) 📖
**상세 기술 가이드**
- Database Functions 설정
- Python/JavaScript 코드
- OCR 처리 방법
- **추천**: 시스템 구조 이해

### 5. [skill.md](./skill.md) 🖥️
**로컬 CLI 사용 가이드**
- Python 스크립트 실행
- Windows 환경 최적화
- **추천**: 로컬 환경 작업

## 🎯 사용 목적별 가이드 선택

| 상황 | 추천 문서 | 이유 |
|------|----------|------|
| **웹 AI에서 즉시 사용** | DEPLOYED_API_GUIDE.md ⭐ | 실제 API 스펙, 바로 사용 가능 |
| **웹 AI 프롬프트** | CLAUDE_WEB_INSTRUCTIONS.md | 복사해서 붙여넣기만 하면 됨 |
| 웹에서 처음 사용 | WEB_QUICK_START.md | 5분 빠른 시작 |
| API 상세 스펙 | DEPLOYED_API_GUIDE.md | 모든 파라미터 및 응답 형식 |
| Database 설정 | WEB_USAGE_GUIDE.md | SQL 스크립트 및 설정 방법 |
| OCR 기능 | WEB_USAGE_GUIDE.md | Google Vision API 설정 |
| 로컬 개발 | skill.md | CLI 스크립트 사용법 |
| Edge Functions 개발 | EDGE_FUNCTIONS_IMPLEMENTATION.md | TypeScript 코드 및 배포 방법 |

## 🚀 빠른 시작 (2단계)

### 1단계: API 정보 확인
```
✅ 이미 배포 완료!

Base URL: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1
Token: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo

Endpoints:
- POST /search (검색)
- POST /save (저장)
```

### 2단계: 웹 AI에서 사용
```
1. CLAUDE_WEB_INSTRUCTIONS.md 열기
2. 전체 내용 복사
3. Claude.ai 또는 ChatGPT에 붙여넣기
4. "sbdb [검색어]" 또는 "sbdb-save [내용]" 명령 실행
```

**완료! 바로 사용 가능합니다.** 🎉

## 💡 핵심 기능

### 문서 저장
- 자동 제목/태그 추출
- OpenAI 임베딩 생성 (1536차원)
- PostgreSQL에 저장

### 하이브리드 검색
- 키워드 검색 (Full-Text Search)
- 벡터 유사도 검색 (pgvector)
- 결합 점수로 정렬

### OCR 처리
- Google Cloud Vision API
- 스캔 PDF → 텍스트 추출
- 자동 SBDB 저장

## 🔑 주요 API

### Supabase RPC Functions
```python
# 하이브리드 검색
supabase.rpc("search_documents", {
    "search_query": "검색어",
    "query_embedding": [벡터],
    "match_threshold": 0.5
})

# 태그 검색
supabase.rpc("get_documents_by_tag", {
    "tag_name": "태그명"
})
```

### OpenAI Embeddings
```python
openai.embeddings.create(
    model="text-embedding-3-small",
    input="텍스트"
)
```

## 📞 지원

### 문제 해결
1. **WEB_QUICK_START.md** → "트러블슈팅" 섹션
2. **WEB_USAGE_GUIDE.md** → "FAQ" 섹션
3. 웹 AI에게 직접 질문:
   ```
   SBDB 설정에 문제가 있어.
   오류: [오류 메시지]
   WEB_USAGE_GUIDE.md를 참고해서 해결해줘.
   ```

### 기능 요청
- 새로운 Database Function 필요
- 검색 알고리즘 개선
- 추가 OCR 엔진 지원

## 💰 비용 예상

| 항목 | 비용 | 무료 한도 |
|------|------|-----------|
| OpenAI Embeddings | ~$0.02/1M 토큰 | - |
| Google Vision OCR | $1.50/1,000 requests | 월 1,000건 |
| Supabase | $25/월 (Pro) | 500MB (Free) |

**일반적인 사용 (월 100개 문서 + 검색)**
- OpenAI: ~$0.10
- Google Vision: $0 (무료 한도 내)
- Supabase: $0 (무료 플랜)
- **총계: $0.10/월**

## 🔒 보안 체크리스트

- [ ] Service Role Key는 환경 변수로 관리
- [ ] API Key는 코드에 하드코딩 금지
- [ ] RLS (Row Level Security) 설정 검토
- [ ] CORS 설정 확인
- [ ] 입력 데이터 검증 (SQL Injection 방지)

## 🎓 학습 경로

1. **초급**: WEB_QUICK_START.md 읽고 템플릿 사용
2. **중급**: WEB_USAGE_GUIDE.md로 시스템 이해
3. **고급**: Database Functions 커스터마이징
4. **전문가**: 로컬 CLI (skill.md)로 자동화

---

**시작하기**: [WEB_QUICK_START.md](./WEB_QUICK_START.md) 🚀
