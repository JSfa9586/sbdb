# SBDB 웹 배포 로드맵

> **현재 상태**: Edge Functions 구현 완료, 배포 대기 중

---

## 📊 현재 상황

### ✅ 완료된 작업

1. **로컬 시스템 구축**
   - ✅ Python 스크립트 (save, search, update, delete, list)
   - ✅ Database 스키마 및 Functions
   - ✅ OpenAI 임베딩 통합
   - ✅ 하이브리드 검색 (키워드 + 벡터)
   - ✅ 중복 문서 감지
   - ✅ 자동 제목/태그 추출
   - ✅ OCR 처리 (Google Cloud Vision)

2. **Edge Functions 설계**
   - ✅ TypeScript 코드 작성 완료
   - ✅ Search Function 구현
   - ✅ Save Function 구현
   - ✅ CORS 설정
   - ✅ 에러 처리
   - ✅ 중복 감지 로직

3. **웹 사용 가이드**
   - ✅ 사용자 지침 문서 (CLAUDE_WEB_INSTRUCTIONS.md)
   - ✅ 빠른 시작 가이드 (WEB_QUICK_START.md)
   - ✅ 상세 가이드 (WEB_USAGE_GUIDE.md)
   - ✅ Edge Functions 가이드 (WEB_EDGE_FUNCTIONS_GUIDE.md)
   - ✅ 구현 가이드 (EDGE_FUNCTIONS_IMPLEMENTATION.md)

### ⏳ 대기 중인 작업

1. **Edge Functions 배포**
   - ⏳ Supabase 프로젝트에 함수 배포
   - ⏳ 환경 변수 설정
   - ⏳ API 테스트
   - ⏳ 엔드포인트 URL 확정

2. **문서 업데이트**
   - ⏳ 실제 API URL로 예시 업데이트
   - ⏳ 응답 예시 실제 데이터로 교체
   - ⏳ 테스트 결과 반영

---

## 🚀 배포 단계

### Phase 1: Edge Functions 배포 (1-2시간)

#### 1.1 Supabase CLI 설정
```bash
# Supabase CLI 설치 (아직 안했다면)
npm install -g supabase

# 프로젝트 로그인
supabase login

# 프로젝트 연결
supabase link --project-ref your-project-ref
```

#### 1.2 함수 파일 생성
```bash
# 프로젝트 루트에서
mkdir -p supabase/functions/{search,save,_shared}

# 파일 생성
# supabase/functions/search/index.ts
# supabase/functions/save/index.ts
# supabase/functions/_shared/cors.ts
```

**파일 내용**: `EDGE_FUNCTIONS_IMPLEMENTATION.md` 참조

#### 1.3 환경 변수 설정
```bash
supabase secrets set OPENAI_API_KEY=sk-...
supabase secrets set SUPABASE_URL=https://your-project.supabase.co
supabase secrets set SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
```

#### 1.4 함수 배포
```bash
# Search 배포
supabase functions deploy search --no-verify-jwt

# Save 배포
supabase functions deploy save --no-verify-jwt
```

#### 1.5 테스트
```bash
# Search 테스트
curl -X POST "https://your-project.supabase.co/functions/v1/search" \
  -H "Authorization: Bearer YOUR_ANON_KEY" \
  -H "Content-Type: application/json" \
  -d '{"query": "테스트", "limit": 10}'

# Save 테스트
curl -X POST "https://your-project.supabase.co/functions/v1/save" \
  -H "Authorization: Bearer YOUR_ANON_KEY" \
  -H "Content-Type: application/json" \
  -d '{"content": "# 테스트 문서\n\n테스트 내용입니다."}'
```

### Phase 2: 문서 업데이트 (30분)

#### 2.1 API URL 업데이트
다음 파일들의 API URL을 실제 URL로 변경:

- `CLAUDE_WEB_INSTRUCTIONS.md`
  - Line 28: API 엔드포인트 URL
  - Line 212: Save API URL

- `WEB_EDGE_FUNCTIONS_GUIDE.md`
  - Line 45: Base URL 업데이트
  - 모든 예시 코드의 URL 업데이트

- `WEB_QUICK_START.md`
  - 프롬프트 템플릿의 API URL 업데이트

#### 2.2 실제 데이터로 예시 업데이트
실제 API 호출 결과를 복사하여 문서의 예시 응답 업데이트

#### 2.3 "구현 예정" 표시 제거
모든 문서에서 "구현 예정", "배포 대기" 등의 표시 제거

### Phase 3: 웹 AI 테스트 (30분)

#### 3.1 Claude.ai에서 테스트
1. Claude.ai 열기
2. `CLAUDE_WEB_INSTRUCTIONS.md` 내용 복사
3. 프롬프트로 제공
4. 검색/저장 테스트

#### 3.2 ChatGPT에서 테스트
1. ChatGPT Plus (Code Interpreter) 열기
2. 동일한 지침 제공
3. 동작 확인

#### 3.3 문제 해결
- 에러 발생 시 로그 확인
- CORS 이슈 확인
- 응답 시간 측정

### Phase 4: 최적화 (선택사항)

#### 4.1 성능 최적화
- 임베딩 캐싱 구현
- Database 인덱스 최적화
- Edge Function 코드 최적화

#### 4.2 기능 추가
- OCR Function 추가
- 문서 업데이트 Function
- 문서 삭제 Function
- 태그 관리 Function

#### 4.3 보안 강화
- JWT 검증 활성화
- Rate Limiting 구현
- 입력 검증 강화

---

## 📝 체크리스트

### 배포 전 확인사항
- [ ] Supabase 프로젝트 준비
- [ ] OpenAI API Key 발급
- [ ] Service Role Key 확보
- [ ] Supabase CLI 설치
- [ ] Database Functions 생성 확인
- [ ] pgvector 확장 활성화 확인

### 배포 중 확인사항
- [ ] Edge Functions 파일 생성
- [ ] 환경 변수 설정
- [ ] Search Function 배포 성공
- [ ] Save Function 배포 성공
- [ ] cURL 테스트 통과

### 배포 후 확인사항
- [ ] 문서 URL 업데이트
- [ ] 예시 응답 업데이트
- [ ] Claude.ai 테스트 성공
- [ ] ChatGPT 테스트 성공
- [ ] 응답 시간 2-3초 이내
- [ ] 에러 처리 정상 작동

---

## 💰 예상 비용

### 월 사용량 기준 (100개 문서 + 500회 검색)

| 항목 | 무료 한도 | 실제 비용 | 월 총액 |
|------|----------|----------|---------|
| **OpenAI Embeddings** | - | 저장: ~$0.10<br>검색: ~$0.10 | $0.20 |
| **Supabase Edge Functions** | 500,000 호출/월 | $0 (무료 한도 내) | $0 |
| **Supabase Database** | 500MB | $0 (무료 한도 내) | $0 |
| **Google Vision (OCR)** | 1,000 requests/월 | $0 (무료 한도 내) | $0 |
| **총계** | - | - | **$0.20/월** |

### 확장 시나리오 (1000개 문서 + 5000회 검색)

| 항목 | 비용 |
|------|------|
| OpenAI Embeddings | $2.00 |
| Supabase Edge Functions | $0 (여전히 무료 한도 내) |
| Supabase Database | $0 또는 $25 (Pro 플랜) |
| **총계** | **$2 ~ $27/월** |

---

## 🎯 성공 기준

### 기능 요구사항
- ✅ 검색 응답 시간 3초 이내
- ✅ 저장 성공률 99% 이상
- ✅ 중복 문서 감지 정확도 95% 이상
- ✅ 자동 태그 추출 정확도 80% 이상

### 사용성 요구사항
- ✅ 웹 AI에서 간단한 명령어로 사용 가능
- ✅ 명확한 에러 메시지 제공
- ✅ 검색 결과 가독성 우수
- ✅ 문서 저장 피드백 즉시 제공

### 안정성 요구사항
- ✅ 99.9% Uptime (Supabase 보장)
- ✅ 에러 발생 시 자동 복구
- ✅ 데이터 무결성 보장
- ✅ 중복 저장 방지

---

## 🔜 다음 단계

### 즉시 진행
1. **Edge Functions 배포**
   - Supabase CLI로 함수 배포
   - 환경 변수 설정
   - 테스트 실행

2. **문서 최종 업데이트**
   - 실제 API URL 반영
   - 테스트 결과 반영

### 단기 (1-2주)
1. **OCR Function 추가**
   - Google Vision API 통합
   - Edge Function으로 래핑

2. **관리 Functions 추가**
   - 문서 업데이트
   - 문서 삭제
   - 태그 관리

### 중기 (1개월)
1. **성능 최적화**
   - 캐싱 구현
   - Database 인덱스 튜닝

2. **보안 강화**
   - JWT 검증
   - Rate Limiting

### 장기 (3개월)
1. **기능 확장**
   - 멀티모달 검색 (이미지 + 텍스트)
   - 문서 버전 관리
   - 협업 기능

2. **대시보드 개발**
   - 검색 통계
   - 사용량 모니터링
   - 문서 관리 UI

---

## 📞 지원

문제가 발생하면:

1. **로그 확인**
   ```bash
   supabase functions logs search
   supabase functions logs save
   ```

2. **Database 확인**
   - Supabase Dashboard → Database → Query Editor

3. **문서 참조**
   - `EDGE_FUNCTIONS_IMPLEMENTATION.md`: 구현 상세
   - `WEB_USAGE_GUIDE.md`: 사용 방법
   - `CLAUDE_WEB_INSTRUCTIONS.md`: 웹 AI 지침

---

**준비 완료! 배포만 하면 됩니다.** 🚀

배포 후 이 문서를 업데이트하여 실제 사용 가능 상태로 표시하세요.
