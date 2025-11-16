# SBDB Edge Function 배포 가이드

Supabase Edge Function을 사용하여 Claude 웹에서도 SBDB 검색을 사용할 수 있습니다.

## 📋 사전 준비

### 1. Supabase CLI 설치

```bash
# Windows (PowerShell)
npm install -g supabase

# 또는 Scoop으로
scoop bucket add supabase https://github.com/supabase/scoop-bucket.git
scoop install supabase
```

### 2. Supabase 프로젝트 로그인

```bash
# Supabase 로그인
supabase login

# 프로젝트 링크
supabase link --project-ref uouhocnkzepzsqdzvunn
```

## 🚀 배포 단계

### 1단계: 벡터 검색 함수 생성

1. Supabase Dashboard 접속:
   👉 https://supabase.com/dashboard/project/uouhocnkzepzsqdzvunn/sql/new

2. `setup_vector_search.sql` 파일 내용 복사

3. SQL Editor에 붙여넣고 **Run** 클릭

4. "Success. No rows returned" 메시지 확인

### 2단계: Edge Function 배포

```bash
# SBDB 디렉토리로 이동
cd C:\Users\hjj\.claude\skills\sbdb

# Edge Function 배포
supabase functions deploy search --project-ref uouhocnkzepzsqdzvunn
```

### 3단계: 환경 변수 설정

OpenAI API 키를 Edge Function에 설정:

```bash
# OpenAI API 키 설정
supabase secrets set OPENAI_API_KEY=your-openai-api-key-here --project-ref your-project-ref
```

## ✅ 배포 확인

배포 완료 후 Edge Function URL:

```
https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

### 테스트 요청

```bash
# PowerShell
$body = @{
    query = "연봉 인상"
    limit = 5
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" -Headers @{
    "Authorization" = "Bearer YOUR_ANON_KEY"
    "Content-Type" = "application/json"
} -Body $body
```

## 🌐 Claude 웹에서 사용하기

### 방법 1: 직접 URL 제공

Claude 웹에서 다음과 같이 요청:

```
이 API로 노사협의회 회의록 검색해줘:
https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search

검색어: "연봉 인상"
```

### 방법 2: 검색 명령어

```
POST https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
Content-Type: application/json

{
  "query": "건강검진 배우자",
  "limit": 10,
  "match_threshold": 0.5
}
```

## 📊 API 사양

### 요청 (Request)

```typescript
POST /functions/v1/search

Headers:
  Authorization: Bearer YOUR_ANON_KEY
  Content-Type: application/json

Body:
{
  "query": string,           // 필수: 검색 쿼리
  "limit": number,           // 옵션: 결과 개수 (기본: 10)
  "match_threshold": number  // 옵션: 유사도 임계값 (기본: 0.5)
}
```

### 응답 (Response)

```typescript
{
  "success": true,
  "query": "연봉 인상",
  "count": 5,
  "results": [
    {
      "id": "uuid",
      "title": "노사협의회 정기회의 회의록 (2024년 4/4분기)",
      "content": "...",
      "content_type": "markdown",
      "tags": ["노사협의회", "회의록", "2024", "연봉"],
      "created_at": "2025-11-12T08:15:00Z",
      "updated_at": "2025-11-12T08:15:00Z",
      "similarity": 0.87
    }
  ]
}
```

## 💰 비용

### 무료 한도
- Edge Function: 월 500,000회 호출
- OpenAI 임베딩: ~$0.00002/검색

### 예상 비용 (월 300회 검색)
- Supabase: **무료** ✅
- OpenAI: **$0.006 (약 8원)** ✅
- **총: 월 10원 미만**

## 🔧 문제 해결

### Edge Function 로그 확인

```bash
# 실시간 로그 보기
supabase functions serve search --env-file .env.local

# 또는 Dashboard에서:
# https://supabase.com/dashboard/project/uouhocnkzepzsqdzvunn/logs/functions
```

### 흔한 오류

**1. "OPENAI_API_KEY not set"**
→ 환경 변수 설정 필요 (3단계 참고)

**2. "match_documents does not exist"**
→ SQL 함수 생성 필요 (1단계 참고)

**3. CORS 오류**
→ 이미 처리됨 (corsHeaders 설정)

## 📝 업데이트

Edge Function 코드 수정 후 재배포:

```bash
supabase functions deploy search --project-ref uouhocnkzepzsqdzvunn
```

## 🔐 보안

- ✅ CORS 활성화 (모든 도메인)
- ✅ Service Role Key는 서버 전용
- ✅ OpenAI API Key는 환경 변수로 보호
- ⚠️ Anon Key는 공개 가능 (Row Level Security 적용)

## 🎯 다음 단계

1. Supabase CLI 설치
2. 벡터 검색 SQL 함수 생성
3. Edge Function 배포
4. OpenAI API 키 설정
5. Claude 웹에서 테스트!
