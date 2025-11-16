# SBDB 다중 DB 대화 플로우 및 키워드 규칙

**상태**: 구현 가이드
**작성일**: 2025-01-15
**목적**: 대화형 인터페이스의 상세 플로우 및 자동 감지 규칙 정의

---

## 1. 전체 대화 플로우 다이어그램

### 1.1 문서 저장 플로우

```
사용자: "이 문서 저장해줘"
              |
              v
        [문서 받음]
              |
              v
    ┌─────────────────────┐
    │ DB 선택 메커니즘    │
    └─────────────────────┘
              |
         ┌────┴────┬────────┬──────────┐
         v         v        v          v
    [명시적]  [자동감지]  [기본DB]  [혼재/불명]
    확인했는가?   성공?      사용     대화형선택
         |        |         |         |
    YES v  NO v  YES v NO v  |         v
        | 명시  |감지  |    |    ┌──────────────┐
        |인   (회/개)|기본|    │사용자에게선택│
        |    신뢰도|DB사용|    │[1]회사[2]개인│
        |    확인|    |    │[3]둘다       │
        |    65%|    |    └──────────────┘
        |    이상?|   |            |
        +────+────+   |            v
             v        v      ┌──────────────┐
         ┌──────────┐  |      │자동감지재수행│
         │DB확정    │  |      │아니면?       │
         └──────────┘  |      └──────────────┘
              |        |            |
              └────+────────────────┘
                   v
        ┌────────────────────┐
        │저장할 DB 결정됨     │
        │(회사/개인)        │
        └────────────────────┘
              |
              v
    ┌────────────────────────┐
    │[저장 프로세스]         │
    │- 제목 추출             │
    │- 태그 추출/생성        │
    │- 요약 생성             │
    │- 임베딩 생성           │
    │- DB에 저장             │
    └────────────────────────┘
              |
              v
    ┌────────────────────────┐
    │저장 완료 메시지        │
    │(DB 명시 표시)         │
    └────────────────────────┘
```

### 1.2 자동 감지 상세 플로우

```
문서 텍스트 분석
    |
    v
┌──────────────────────────────┐
│1단계: 키워드 추출            │
│- 명시적 키워드 찾기          │
│  "개인 DB", "회사 DB" 등     │
└──────────────────────────────┘
    |
    YES: 명시적 DB → 확정
    NO: 다음 단계
    |
    v
┌──────────────────────────────┐
│2단계: 문서 타입 판단         │
│- 회의록, 보고서             │
│- 학습 자료, 메모             │
│- 프로젝트 문서               │
└──────────────────────────────┘
    |
    v
┌──────────────────────────────┐
│3단계: 문맥 분석             │
│- 작성자 관점 분석            │
│  (1인칭 vs 조직)            │
│- 대상자 분석                 │
│  (개인 vs 팀)               │
│- 목적 분석                   │
│  (학습 vs 공유)             │
└──────────────────────────────┘
    |
    v
┌──────────────────────────────┐
│4단계: 신뢰도 계산           │
│- 점수 계산 (0-100)          │
│- 신뢰도 판정:               │
│  >= 75%: 확신 (바로 저장)   │
│  60-74%: 중간 (확인 요청)   │
│  < 60%: 불명 (선택 요청)    │
└──────────────────────────────┘
    |
    ├─ 확신 (75%+)
    │    └─> 자동 저장
    │
    ├─ 중간 (60-74%)
    │    └─> 확인 메시지
    │        "이 내용이 회사 DB에 저장되는 게 맞나요?"
    │
    └─ 불명 (<60%)
         └─> 선택 대화
             "[1] 회사 [2] 개인 [3] 둘다"
```

### 1.3 문서 검색 플로우

```
사용자: "React 자료 찾아줘"
             |
             v
    ┌────────────────────┐
    │검색 범위 판단       │
    └────────────────────┘
             |
        ┌────┴────┬──────────┐
        v         v          v
    [명시적]  [기본설정]  [자동선택]
    범위       사용        필요
    지정했는가?
        |        |         |
    YES v  NO v  |         v
        |    기본 |  ┌─────────────┐
        |   DB만 |  │검색 쿼리 분석│
        |  검색  |  │- "회사에서만"│
        |        |  │- "개인 메모에│
        |        |  │ 서"           │
        |        |  │- 명시 안함   │
        |        |  │ → 전체 검색  │
        |        |  └─────────────┘
        +────+────┤        │
             v    |        v
        ┌─────────────────────┐
        │검색할 DB 범위 확정   │
        │(회사만/개인만/전체) │
        └─────────────────────┘
             |
             v
    ┌─────────────────────────┐
    │[검색 실행]              │
    │- 키워드 검색            │
    │- 벡터 유사도 검색       │
    │- 태그 필터링            │
    │- 결과 정렬 (유사도)     │
    └─────────────────────────┘
             |
             v
    ┌──────────────────────────┐
    │결과 표시                 │
    │- DB별 시각적 구분        │
    │- 유사도 점수             │
    │- 메타데이터 (타입, 날짜) │
    │- 태그                    │
    └──────────────────────────┘
```

---

## 2. 자동 감지 키워드 규칙

### 2.1 강력한 신호 (Strong Signals)

#### 회사 DB 강력한 신호

```python
COMPANY_STRONG = {
    "회의_문서": [
        "회의록", "회의 결과", "회의 기록",
        "미팅 노트", "미팅 결과", "회의 요약",
        "아젠다", "의사록", "회의 결정사항"
    ],
    "보고": [
        "보고서", "보고", "리포트", "report",
        "주간 보고", "월간 보고", "분기보고",
        "실적 보고", "진행 상황 보고"
    ],
    "조직": [
        "팀", "부서", "팀장", "부서장",
        "조직", "회사", "당사", "우리 회사",
        "구성원", "직원", "임직원", "사원"
    ],
    "공식_문서": [
        "공식", "공지", "공시", "지침",
        "규정", "정책", "절차", "매뉴얼",
        "가이드라인", "표준", "기준"
    ],
    "사업": [
        "프로젝트", "프로젝트명", "사업",
        "클라이언트", "고객", "거래처",
        "계약", "제안서", "RFP", "입찰"
    ],
    "경영": [
        "예산", "비용", "매출", "수익",
        "손익", "재정", "회계", "감사",
        "KPI", "OKR", "성과"
    ]
}

# 신뢰도 계산
강력한 신호 1개 발견 = +40점
강력한 신호 2개 이상 = +25점씩 (최대 100점)
```

#### 개인 DB 강력한 신호

```python
PERSONAL_STRONG = {
    "학습": [
        "학습", "공부", "강의", "강좌",
        "튜토리얼", "가이드", "예제", "샘플",
        "노하우", "팁", "기술", "스킬"
    ],
    "개인_노트": [
        "메모", "노트", "기록", "정리",
        "필기", "요약", "정리본", "내 생각"
    ],
    "개인_활동": [
        "독서", "책", "영화", "드라마",
        "공부 기록", "실험", "토이 프로젝트",
        "개인 프로젝트", "취미", "관심사"
    ],
    "개인용": [
        "개인", "개인용", "내", "나의",
        "나만의", "내가", "개인적"
    ],
    "커뮤니티": [
        "스터디", "스터디 그룹", "모임",
        "커뮤니티", "동호회", "클럽",
        "독서 모임", "세미나"
    ]
}

# 신뢰도 계산
강력한 신호 1개 발견 = +40점
강력한 신호 2개 이상 = +25점씩 (최대 100점)
```

---

### 2.2 약한 신호 (Weak Signals)

```python
WEAK_SIGNALS = {
    "company_weak": {
        "keywords": ["자료", "문서", "파일", "결과", "정보"],
        "score": +15  # 각 1개당
    },
    "personal_weak": {
        "keywords": ["자료", "자료 정리", "참고", "아이디어"],
        "score": +15  # 각 1개당
    }
}
```

---

### 2.3 부정 신호 (Negative Signals)

```python
COMPANY_NEGATIVE = [
    "개인", "개인용", "나는", "내가", "나의",
    "개인 시간", "휴가", "휴직", "퇴근"
]
# 각 1개당 -30점

PERSONAL_NEGATIVE = [
    "회사", "팀", "부서", "공식", "정책",
    "고객", "거래처", "사업", "매출", "보고"
]
# 각 1개당 -30점
```

---

### 2.4 1인칭 분석 (Pronoun Analysis)

```python
COMPANY_PRONOUNS = [
    "우리", "우리 팀", "우리 부서", "우리 회사",
    "당사", "팀", "부서", "조직"
]
# 신뢰도 +20점

PERSONAL_PRONOUNS = [
    "나는", "내가", "나의", "저는", "저의",
    "내", "나", "자신"
]
# 신뢰도 +20점
```

---

## 3. 신뢰도 점수 계산 알고리즘

### 3.1 점수 계산 로직

```python
def calculate_db_score(text):
    """
    문서 텍스트에서 회사/개인 DB 신뢰도 계산
    반환값: (selected_db, confidence, reason)
    """

    company_score = 0
    personal_score = 0

    # 1단계: 명시적 지정 확인
    if "개인 DB" in text or "개인 데이터베이스" in text:
        return ("personal", 100, "명시적 지정: 개인 DB")
    if "회사 DB" in text or "회사 데이터베이스" in text:
        return ("company", 100, "명시적 지정: 회사 DB")

    # 2단계: 강력한 신호 분석
    for keyword in COMPANY_STRONG.values():
        count = sum(1 for kw in keyword if kw in text)
        company_score += count * 40

    for keyword in PERSONAL_STRONG.values():
        count = sum(1 for kw in keyword if kw in text)
        personal_score += count * 40

    # 3단계: 약한 신호 분석
    weak_company = sum(1 for kw in WEAK_SIGNALS["company_weak"]
                       if kw in text) * 15
    weak_personal = sum(1 for kw in WEAK_SIGNALS["personal_weak"]
                        if kw in text) * 15

    company_score += weak_company
    personal_score += weak_personal

    # 4단계: 부정 신호 분석
    for kw in COMPANY_NEGATIVE:
        if kw in text:
            company_score -= 30

    for kw in PERSONAL_NEGATIVE:
        if kw in text:
            personal_score -= 30

    # 5단계: 1인칭 분석
    company_pronoun_count = sum(1 for p in COMPANY_PRONOUNS
                                if p in text)
    personal_pronoun_count = sum(1 for p in PERSONAL_PRONOUNS
                                 if p in text)

    company_score += company_pronoun_count * 20
    personal_score += personal_pronoun_count * 20

    # 6단계: 정규화 (0-100)
    total = company_score + personal_score
    if total == 0:
        return (DEFAULT_DB, 0, "신호 부족")

    company_pct = (company_score / total) * 100
    personal_pct = (personal_score / total) * 100

    # 7단계: 결과 판정
    if company_pct > personal_pct:
        selected_db = "company"
        confidence = company_pct
    else:
        selected_db = "personal"
        confidence = personal_pct

    # 신뢰도에 따른 처리
    if confidence >= 75:
        action = "자동 저장"
    elif confidence >= 60:
        action = "확인 요청"
    else:
        action = "사용자 선택"

    return (selected_db, confidence, action,
            f"회사: {company_score}점, 개인: {personal_score}점")
```

---

### 3.2 신뢰도 판정 기준

| 신뢰도 | 범위 | 행동 | 메시지 |
|--------|------|------|--------|
| 🟢 높음 | 75-100% | 자동 저장 | "회사 DB에 자동으로 저장됩니다" |
| 🟡 중간 | 60-74% | 확인 요청 | "회사 DB에 저장하는 게 맞나요?" |
| 🔴 낮음 | <60% | 사용자 선택 | "[1] 회사 [2] 개인 [3] 둘다" |

---

## 4. 사용자 입력 파싱 (Intent Detection)

### 4.1 문서 저장 의도 감지

```python
SAVE_INTENTS = [
    # 저장 명령
    "저장해줘", "저장해주세요",
    "저장", "save", "저장하고",
    "기록해줘", "기록해주세요",
    "등록해줘", "등록해주세요",

    # DB 지정과 함께
    "개인 DB에 저장", "개인에 저장",
    "회사 DB에 저장", "회사에 저장",
    "@personal에 저장", "@company에 저장",
    "/personal 저장", "/company 저장"
]

def detect_save_intent(user_input):
    """저장 의도와 DB 지정 감지"""

    intent_match = False
    db_specified = None

    # 저장 의도 확인
    for pattern in SAVE_INTENTS:
        if pattern in user_input:
            intent_match = True
            break

    if not intent_match:
        return None, None

    # DB 지정 확인
    if "개인" in user_input and ("DB" in user_input or "저장" in user_input):
        db_specified = "personal"
    elif "회사" in user_input and ("DB" in user_input or "저장" in user_input):
        db_specified = "company"
    elif "@personal" in user_input or "/personal" in user_input:
        db_specified = "personal"
    elif "@company" in user_input or "/company" in user_input:
        db_specified = "company"

    return True, db_specified
```

---

### 4.2 문서 검색 의도 감지

```python
SEARCH_INTENTS = [
    "찾아줘", "찾아주세요",
    "검색", "search",
    "보여줘", "보여주세요",
    "조회", "조회해줘"
]

def detect_search_intent(user_input):
    """검색 의도와 DB 범위 감지"""

    intent_match = False
    db_range = "all"  # 기본: 전체 검색

    # 검색 의도 확인
    for pattern in SEARCH_INTENTS:
        if pattern in user_input:
            intent_match = True
            break

    if not intent_match:
        return None, None

    # DB 범위 확인
    if ("개인" in user_input and "검색" in user_input) or \
       ("개인 메모" in user_input) or \
       ("개인" in user_input and "찾" in user_input):
        db_range = "personal"
    elif ("회사" in user_input and ("검색" in user_input or "찾" in user_input)) or \
         ("회사 문서" in user_input):
        db_range = "company"
    elif "전체" in user_input or "모두" in user_input:
        db_range = "all"

    return True, db_range
```

---

## 5. 응답 템플릿 및 문구

### 5.1 저장 시나리오별 응답

#### **시나리오 1: 명시적 지정 + 명확한 저장**

```
사용자: "이 회의록 회사 DB에 저장해줘: [문서]"

Claude 응답:
✓ 문서가 성공적으로 저장되었습니다!

📊 저장 정보:
  ID: meeting-20250115-001
  제목: [자동 추출]
  데이터베이스: 🏢 회사 DB (명시적 지정)
  타입: markdown
  태그: [자동 추출]
  임베딩: 생성됨 (1536 차원)

🔍 나중에 검색 시:
  "회사에서 [키워드] 찾아줘"
```

#### **시나리오 2: 자동 감지 (확신도 높음)**

```
사용자: "이 2025년 Q1 팀 회의 기록 저장해줘: [문서]"

Claude 분석:
  키워드: "팀 회의", "기록"
  신뢰도: 89% (높음)
  → 자동 저장 결정

✓ 회사 DB에 자동으로 저장되었습니다!

📊 저장 정보:
  ID: meeting-20250115-q1
  제목: 2025년 Q1 팀 회의 기록
  데이터베이스: 🏢 회사 DB (자동 감지)
  타입: markdown
  태그: 회의록, 팀미팅, Q1
  임베딩: 생성됨 (1536 차원)

💡 팁: 다른 DB에 저장하려면 "개인 DB에" 같이 명시해주세요.
```

#### **시나리오 3: 자동 감지 (확신도 중간)**

```
사용자: "팀 프로젝트 학습 자료 저장해줘: [문서]"

Claude 분석:
  키워드: "팀" (회사), "학습" (개인)
  신뢰도: 62% (중간)
  → 확인 요청

❓ 어느 DB에 저장할까요?

문서 분석:
  감지 신뢰도: 62% (중간)
  주요 키워드: "팀 프로젝트", "학습 자료"
  예상 DB: 회사 DB (팀 중심)

선택해주세요:
  [1] 회사 DB - 팀 업무 중심
  [2] 개인 DB - 개인 학습 중심
  [3] 둘다 - 각 DB에 따로 저장

입력 예: "1" 또는 "회사" 또는 "회사 DB"
```

#### **시나리오 4: 자동 감지 (신뢰도 낮음)**

```
사용자: "이 내용 저장해줘: [모호한 문서]"

Claude 분석:
  키워드: 불충분
  신뢰도: 38% (낮음)
  → 사용자 선택

❓ DB를 선택해주세요

현재 기본 DB: 회사 DB

더 명확히 알려주시면 좋습니다:
  "개인 메모니까 개인 DB에 저장"
  또는
  "회사 문서라 회사 DB에 저장"

또는 선택하세요:
  [1] 회사 DB
  [2] 개인 DB
  [3] 둘다 저장
```

---

### 5.2 검색 시나리오별 응답

#### **시나리오 1: 기본 검색 (전체 DB)**

```
사용자: "React 자료 찾아줘"

Claude:
🔍 전체 DB에서 검색 중...

검색 결과: 5개 문서 발견

🏢 회사 DB (3개)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. 📄 React 성능 최적화 가이드
   유사도: 87.5% | 작성일: 2025-01-10
   태그: react, 성능, 최적화
   요약: React 애플리케이션의 성능 최적화...

2. 📄 Next.js App Router 구현 가이드
   유사도: 76.3% | 작성일: 2025-01-05
   태그: nextjs, 웹개발
   요약: Next.js 13+ App Router 사용 방법...

3. 📄 TypeScript + React 프로젝트 셋업
   유사도: 68.9% | 작성일: 2024-12-28
   태그: typescript, react, 프로젝트
   요약: TypeScript를 사용한 React 프로젝트...

👤 개인 DB (2개)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. 📄 React Hooks 정리 노트
   유사도: 84.2% | 작성일: 2025-01-08
   태그: react, hooks, 학습
   요약: React Hooks 사용 패턴 정리...

2. 📄 상태 관리 라이브러리 비교
   유사도: 71.5% | 작성일: 2025-01-02
   태그: react, 상태관리, 학습
   요약: Redux, Zustand, Recoil 비교분석...

📊 통계:
  회사 DB: 60% (3개)
  개인 DB: 40% (2개)

💡 필터링:
  "회사 결과만 보여줘"
  "개인 자료만 보여줘"
```

#### **시나리오 2: 특정 DB 검색**

```
사용자: "회사 DB에서 React 검색해줘"

Claude:
🔍 회사 DB에서 검색 중...

검색 결과: 3개 (회사 DB만)

1. 📄 React 성능 최적화 가이드
   유사도: 87.5% | 작성일: 2025-01-10
   📌 DB: 회사 DB
   태그: react, 성능, 최적화

2. 📄 Next.js App Router 구현 가이드
   유사도: 76.3% | 작성일: 2025-01-05
   📌 DB: 회사 DB
   태그: nextjs, 웹개발

3. 📄 TypeScript + React 프로젝트 셋업
   유사도: 68.9% | 작성일: 2024-12-28
   📌 DB: 회사 DB
   태그: typescript, react, 프로젝트

💡 전체 DB에서 검색하려면:
  "React 자료 모두 찾아줘"
```

---

## 6. 예외 처리 및 에러 메시지

### 6.1 DB 연결 오류

```
사용자: "자료 저장해줘: [문서]"

❌ 오류: 데이터베이스 연결 실패

현재 상태:
  회사 DB: ❌ 연결 안 됨
  개인 DB: ✅ 연결됨

원인:
  - 회사 DB의 Supabase URL/Key가 올바르지 않음
  - 또는 인터넷 연결 문제

해결 방법:
  1. config/user_config.json에서 회사 DB 정보 확인
  2. Supabase 대시보드에서 API Key 재확인
  3. 인터넷 연결 확인

현재는 개인 DB에만 저장/검색 가능합니다.

지금 저장하시겠습니까?
  [1] 개인 DB에만 저장
  [2] 나중에 저장 (DB 문제 해결 후)
  [3] 취소
```

### 6.2 모호한 DB 지정

```
사용자: "이걸 팀 DB에 저장해줘"

⚠️ 경고: "팀 DB"를 인식하지 못했습니다

사용 가능한 DB:
  🏢 회사 DB (@company, "회사 DB에 저장")
  👤 개인 DB (@personal, "개인 DB에 저장")

다시 시도해주세요:
  "회사 DB에 저장해줘" 또는 "@company에 저장"
```

### 6.3 신뢰도 낮음 확인

```
사용자: "자료 저장해줘: [혼재된 내용]"

❓ DB 선택이 애매합니다

감지 신뢰도: 41% (낮음)
  회사 신호: 팀, 프로젝트
  개인 신호: 학습, 노트

명확히 지정해주세요:
  1. "개인 DB에 저장" ← 개인 학습용
  2. "회사 DB에 저장" ← 회사 업무용
  3. "개인과 회사에 모두" ← 둘 다 필요

또는 쿼리를 더 구체적으로:
  "팀 프로젝트 학습 자료 중 개인 참고용으로 저장"
```

---

## 7. 고급 사용 패턴

### 7.1 일괄 저장 (한 번에 여러 문서)

```
사용자: "다음 3개 모두 회사 DB에 저장:
1. 회의록 [내용]
2. 프로젝트 계획 [내용]
3. 팀 공지사항 [내용]"

Claude:
✓ 3개 문서를 회사 DB에 저장 중...

[1/3] 회의록 저장 완료
      ID: doc-001

[2/3] 프로젝트 계획 저장 완료
      ID: doc-002

[3/3] 팀 공지사항 저장 완료
      ID: doc-003

✅ 3개 모두 회사 DB에 저장 완료!

저장된 문서:
1. 회의록
2. 프로젝트 계획
3. 팀 공지사항
```

### 7.2 조건부 저장

```
사용자: "이 자료가 개인이면 개인 DB에, 회사 것이면 회사 DB에 저장"

Claude:
🔍 자료 분석 중...

분석 결과: 회사 문서 (신뢰도 87%)

✓ 회사 DB에 자동으로 저장되었습니다!

📌 DB: 회사 DB (자동 감지)
ID: doc-001
```

### 7.3 검색 후 이동

```
사용자: "이 문서 아이디 doc-123을 개인 DB로 옮겨줘"

Claude:
❓ 아직 미지원 기능입니다.

현재:
  ✅ 저장 (DB 선택)
  ✅ 검색 (DB 범위 선택)
  ❌ 이동 (향후 지원 예정)

대안:
  1. 문서 내용 복사
  2. 다른 DB에 다시 저장
  3. 기존 문서 삭제

필요하신가요?
```

---

## 8. 디버깅 및 테스트 명령어

### 8.1 자동 감지 테스트

```bash
# 문서 텍스트로 DB 자동 감지 테스트
python test_auto_detect.py --content "이 회의록 저장해줘..."

# 출력:
# Detected: company
# Confidence: 89%
# Reason: 회의록, 팀 미팅 키워드 감지
```

### 8.2 신뢰도 점수 계산

```bash
# 점수 상세 분석
python test_auto_detect.py --analyze "문서 내용"

# 출력:
# Company Score: 85
#   - 회의록 (+40)
#   - 팀 언급 (+20)
#   - 프로젝트 (+15)
#   - 기타 약한 신호 (+10)
#
# Personal Score: 15
#   - 메모 (+15)
#
# Final: Company 85%, Personal 15%
# Confidence: 85% (높음)
# Action: 자동 저장
```

---

**문서 작성 완료**: 2025-01-15
**다음 단계**: 구현 및 테스트
