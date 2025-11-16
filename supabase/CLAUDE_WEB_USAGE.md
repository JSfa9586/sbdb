# Claude 웹에서 SBDB 검색 사용하기

Edge Function 배포 후 Claude 웹(claude.ai)에서 노사협의회 회의록을 검색할 수 있습니다.

## 🌐 사용 방법

### 방법 1: 간단한 요청 (추천)

Claude 웹 대화창에서 다음과 같이 입력:

```
이 API로 검색해줘:
https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search

검색어: "연봉 인상"
```

Claude가 자동으로 API를 호출하고 결과를 분석해서 보여줍니다.

### 방법 2: 구체적인 요청

```
POST 요청으로 노사협의회 회의록 검색해줘:

URL: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search

Body:
{
  "query": "건강검진 배우자",
  "limit": 10
}
```

### 방법 3: 자연어 질문

```
노사협의회 회의록에서 "출산장려금"에 대한 내용 찾아줘.
검색 API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

## 📝 검색 예시

### 예시 1: 연봉 관련 회의록 찾기

```
연봉 인상률 변화 추이를 분석해줘.
API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
검색어: "연봉 인상"
```

**결과**: 2019년부터 2025년까지의 연봉 인상률 변화를 요약

### 예시 2: 복지제도 변화 추적

```
회사 복지제도가 어떻게 변화했는지 알려줘.
API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
검색어: "복지제도 야근비 출산장려금"
```

**결과**: 야근비 도입(2019), 출산장려금(2024) 등 시간순 정리

### 예시 3: 특정 안건 추적

```
근무복 교체 주기 논의가 어떻게 진행됐는지 정리해줘.
API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
검색어: "근무복 교체"
```

**결과**: 2025년 2분기 요청 → 3분기 결정(5년 주기) 과정 정리

## 🎯 활용 시나리오

### 1. 트렌드 분석

```
노사협의회에서 가장 자주 논의된 주제가 뭐야?
API로 여러 키워드 검색해서 분석해줘:
https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

### 2. 안건 추적

```
건강검진 배우자 확대 안건이 어떻게 처리됐어?
2분기부터 3분기까지 추적해줘.
API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

### 3. 비교 분석

```
2024년과 2025년 주요 안건을 비교해줘.
API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

### 4. 의사결정 지원

```
앞으로 노사협의회에서 논의할 만한 주제를 추천해줘.
기존 회의록을 분석해서 제안해줘.
API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

## 🔧 API 파라미터

### query (필수)
검색할 텍스트

```json
{ "query": "연봉 인상" }
```

### limit (옵션, 기본값: 10)
반환할 최대 결과 수

```json
{ "query": "복지", "limit": 5 }
```

### match_threshold (옵션, 기본값: 0.5)
유사도 임계값 (0.0 ~ 1.0)
- 0.5: 보통 (추천)
- 0.7: 엄격 (정확한 매칭)
- 0.3: 느슨 (더 많은 결과)

```json
{
  "query": "야근",
  "limit": 10,
  "match_threshold": 0.7
}
```

## 💡 팁

### 검색어 작성 팁

**✅ 좋은 검색어:**
- "연봉 인상률 변화"
- "복지제도 개선 요구"
- "근무환경 시설"

**❌ 피해야 할 검색어:**
- "뭐" (너무 모호)
- "1" (숫자만)
- "ㅋㅋ" (의미 없음)

### 복합 검색

여러 키워드를 조합:

```
"야근비 출산장려금 건강검진" 중 관련된 회의록 모두 찾아줘.
API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

### 시간 범위 지정

```
2024년 이후 연봉 관련 회의록만 찾아줘.
API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
검색어: "2024 2025 연봉"
```

## 🚨 주의사항

1. **API 키 불필요**: Claude가 자동으로 처리
2. **응답 시간**: 보통 2-5초 소요
3. **비용**: 검색 1회당 약 0.02원
4. **한도**: 월 50만회 (걱정 없음)

## 📱 모바일에서도 가능

Claude 앱(iOS/Android)에서도 동일하게 작동:

```
노사협의회 회의록 검색:
https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search

검색어: "단체상조"
```

## 🔄 실시간 업데이트

새로운 회의록을 SBDB에 저장하면 즉시 검색 가능:

1. Claude Code로 PDF 저장
2. 바로 Claude 웹에서 검색 가능
3. 별도 동기화 불필요

## 🎓 고급 활용

### 멀티 쿼리 분석

```
다음 3가지 주제를 각각 검색해서 종합 분석해줘:
1. 연봉 인상
2. 복지제도
3. 근무환경

API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

### 트렌드 리포트

```
지난 5년간 노사협의회 주요 이슈를 시간순으로 정리하고
트렌드를 분석해줘.

API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

### 의사결정 지원

```
다음 분기 노사협의회에서 제안할 안건을 추천해줘.
기존 미해결 안건과 새로운 니즈를 분석해서.

API: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search
```

---

이제 언제 어디서든 Claude 웹만 있으면 노사협의회 회의록을 검색할 수 있습니다! 🚀
