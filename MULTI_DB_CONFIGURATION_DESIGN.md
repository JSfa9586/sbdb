# 다중 Supabase 데이터베이스 설정 구조 설계

**작성일**: 2025-11-15
**목표**: 개인용/회사용 DB 동시 지원 + 하위 호환성 유지

---

## 목차

1. [설정 구조 옵션 비교](#1-설정-구조-옵션-비교)
2. [권장 옵션 및 근거](#2-권장-옵션-및-근거)
3. [Python 설정 로더 (Pydantic)](#3-python-설정-로더-pydantic)
4. [구현 가이드](#4-구현-가이드)
5. [사용 예시](#5-사용-예시)
6. [마이그레이션 경로](#6-마이그레이션-경로)

---

## 1. 설정 구조 옵션 비교

### Option A: 환경변수 기반 (권장)

**특징**: 환경변수로 DB 목록과 자격증명 정의

```env
# 기본 DB (호환성)
SUPABASE_URL=https://default.supabase.co
SUPABASE_KEY=default-key

# 추가 DB 설정
SUPABASE_DATABASES=personal,company,dev
SUPABASE_PERSONAL_URL=https://personal.supabase.co
SUPABASE_PERSONAL_KEY=personal-key
SUPABASE_COMPANY_URL=https://company.supabase.co
SUPABASE_COMPANY_KEY=company-key
SUPABASE_DEV_URL=https://dev.supabase.co
SUPABASE_DEV_KEY=dev-key
```

**장점**:
- ✅ 가장 간단하고 직관적
- ✅ 하위 호환성 완벽 (기존 사용자는 변경 없음)
- ✅ Docker, CI/CD 환경에 최적
- ✅ 환경마다 다른 설정 쉽게 관리 가능
- ✅ 추가 도구 설치 필요 없음

**단점**:
- ❌ DB 개수가 많아지면 환경변수 개수 증가
- ❌ 복잡한 메타데이터 저장 어려움
- ❌ IDE 자동완성 지원 없음

**사용 사례**:
- 소규모 팀 (DB 3-5개)
- 단순한 설정만 필요한 경우
- Docker/Kubernetes 환경

---

### Option B: JSON/YAML 설정 파일

**특징**: 전용 설정 파일에서 모든 DB 정보 정의

```json
{
  "databases": {
    "default": {
      "url": "https://default.supabase.co",
      "key": "default-key",
      "type": "default",
      "is_default": true
    },
    "personal": {
      "url": "https://personal.supabase.co",
      "key": "personal-key",
      "type": "personal",
      "description": "개인 노트 및 학습 자료"
    },
    "company": {
      "url": "https://company.supabase.co",
      "key": "company-key",
      "type": "company",
      "description": "회사 문서 및 프로젝트"
    }
  },
  "organizations": [
    {"org_name": "ABC회사", "database_name": "company"},
    {"org_name": "개인", "database_name": "personal"}
  ]
}
```

**장점**:
- ✅ 구조화된 형식 (메타데이터, 설명 추가 가능)
- ✅ DB가 많아도 관리 용이
- ✅ JSON/YAML 검증 도구 활용 가능
- ✅ 조직별 매핑 등 복잡한 설정 가능

**단점**:
- ❌ 하위 호환성 떨어짐 (설정 파일 필수)
- ❌ .env와 설정 파일 이중 관리
- ❌ 보안 키 노출 위험 (파일 커밋 실수)
- ❌ 모든 팀원이 같은 구조 유지해야 함

**사용 사례**:
- 대규모 조직 (DB 10개 이상)
- 복잡한 조직 구조
- 설정 관리 도구가 필요한 경우

---

### Option C: 하이브리드 (환경변수 + 설정 파일)

**특징**: 환경변수로 기본 설정, JSON으로 고급 옵션

```env
# 기본 설정 (필수)
SUPABASE_URL=https://default.supabase.co
SUPABASE_KEY=default-key

# 추가 DB (선택)
SUPABASE_DATABASES=personal,company
SUPABASE_PERSONAL_URL=...

# 설정 파일 경로
SBDB_CONFIG_PATH=/etc/sbdb/config.json
```

```json
{
  "organizations": [
    {"org_name": "ABC회사", "database_name": "company"}
  ],
  "search": {
    "default_limit": 10,
    "keyword_weight": 0.3
  }
}
```

**장점**:
- ✅ 기존 사용자 호환성 유지
- ✅ 필요시 설정 파일로 확장 가능
- ✅ 단순 설정은 .env, 복잡한 설정은 JSON

**단점**:
- ❌ 이중 관리로 복잡성 증가
- ❌ 설정 충돌 가능성
- ❌ 초보자에게 혼란 야기

**사용 사례**:
- 기존 사용자 마이그레이션
- 단계적 확장이 필요한 경우

---

## 2. 권장 옵션 및 근거

### ✅ 권장: Option A (환경변수 기반)

**근거**:

1. **하위 호환성 완벽**
   - 기존 사용자는 .env 변경 없이 계속 사용
   - 신규 사용자만 필요시 추가 설정

2. **배포 환경 최적**
   - Docker: `docker run -e SUPABASE_PERSONAL_URL=...`
   - 클라우드: 환경변수 UI에서 직접 관리
   - CI/CD: 파이프라인에서 쉽게 주입

3. **보안성**
   - 설정 파일 실수로 커밋할 위험 없음
   - 민감한 키는 환경에서만 관리

4. **단순성**
   - 추가 도구/라이브러리 불필요
   - 팀원 모두 이해하기 쉬움

5. **확장성**
   - `SUPABASE_DATABASES`로 동적 DB 추가
   - 조직 매핑도 환경변수로 관리 가능

---

## 3. Python 설정 로더 (Pydantic)

### 파일 위치

```
config/
├── settings.py          # 설정 로더 (이 문서에 포함됨)
├── .env                 # 실제 설정 (git 제외)
├── .env.example         # 템플릿 (기존)
└── .env.example.multi-db  # 다중 DB 템플릿
```

### 주요 특징

**1. Pydantic v2 기반**
- 타입 검증 및 강제
- 자동 직렬화/역직렬화
- IDE 자동완성 지원

**2. 계층적 설정**
```python
MultiDatabaseSettings
├── databases: Dict[str, DatabaseConfig]
│   ├── name, url, key
│   ├── type (default/personal/company/custom)
│   ├── enabled, is_default
│   └── description
├── embedding: EmbeddingConfig
├── search: SearchConfig
├── organizations: List[OrganizationMapping]
└── log_level, validate_credentials
```

**3. 자동 검증**
- URL 형식 검증
- API 키 길이 검증
- Service Role Key vs Anon Key 감지
- 가중치 합 검증 (keyword + vector = 1.0)

**4. 편의 기능**
```python
settings = get_settings()

# 데이터베이스 조회
db = settings.get_database("company")
db = settings.get_database_for_org("ABC회사")

# 목록 조회
settings.list_databases()
settings.list_organizations()

# 기본 DB
default_db = settings.get_default_database()
```

---

## 4. 구현 가이드

### 4.1 설치 및 초기화

**단계 1: 의존성 설치**

```bash
pip install pydantic pydantic-settings python-dotenv
```

**단계 2: .env 파일 생성**

```bash
# 기본 (기존 사용자 - 변경 없음)
cp config/.env.example config/.env

# 다중 DB (신규 사용자 또는 확장)
cp config/.env.example.multi-db config/.env
```

**단계 3: 설정값 입력**

```env
SUPABASE_URL=https://your-default-db.supabase.co
SUPABASE_KEY=your-service-role-key

# 선택: 추가 DB
SUPABASE_DATABASES=personal,company
SUPABASE_PERSONAL_URL=...
SUPABASE_PERSONAL_KEY=...
```

### 4.2 코드 예시

**기본 사용**

```python
from config.settings import get_settings

# 설정 로드
settings = get_settings()

# 기본 DB 사용 (호환성)
default_db = settings.get_default_database()
url = default_db.credentials.url
key = default_db.credentials.key

# 특정 DB 사용
company_db = settings.get_database("company")
personal_db = settings.get_database("personal")

# 조직 기반 DB
abc_db = settings.get_database_for_org("ABC회사")
```

**설정 검증**

```python
try:
    settings = get_settings()

    # 모든 자격증명 검증
    results = settings.validate_all_credentials()
    for db_name, is_valid in results.items():
        print(f"{db_name}: {'✓' if is_valid else '✗'}")

except ValidationError as e:
    print(f"설정 오류: {e}")
```

**설정 출력 (디버깅)**

```python
import json
from config.settings import get_settings

settings = get_settings()

# 기본값만 출력
print(json.dumps(settings.to_dict(), indent=2))

# 민감한 정보 마스킹
print(json.dumps(settings.to_dict(exclude_secrets=True), indent=2))
```

### 4.3 기존 스크립트 수정

**supabase_client.py 수정 (호환성 유지)**

```python
from config.settings import get_settings

def get_supabase_client(db_name=None):
    """기존 함수에 db_name 파라미터 추가"""
    settings = get_settings()

    if db_name:
        db_config = settings.get_database(db_name)
    else:
        db_config = settings.get_default_database()

    if not db_config:
        raise ValueError(f"Database not found: {db_name}")

    from supabase import create_client
    return create_client(db_config.credentials.url, db_config.credentials.key)
```

**save_document.py 수정**

```python
# CLI 인자 추가
parser.add_argument(
    "--db-name",
    type=str,
    default=None,
    help="Database name (default: use default database)"
)

# 함수 호출 시 전달
def save_document(content, title=None, db_name=None, ...):
    client = get_supabase_client(db_name)
    # 기존 코드 유지
```

---

## 5. 사용 예시

### 5.1 단일 DB (기존 사용자)

**.env**
```env
SUPABASE_URL=https://project.supabase.co
SUPABASE_KEY=your-key
EMBEDDING_TYPE=openai
OPENAI_API_KEY=sk-...
```

**코드**
```python
from config.settings import get_settings

settings = get_settings()
db = settings.get_default_database()  # 자동으로 기본 DB 사용
```

### 5.2 개인용 + 회사용 DB

**.env**
```env
# 기본 (회사용)
SUPABASE_URL=https://company.supabase.co
SUPABASE_KEY=company-key

# 개인용 추가
SUPABASE_DATABASES=personal
SUPABASE_PERSONAL_URL=https://personal.supabase.co
SUPABASE_PERSONAL_KEY=personal-key

# 조직 매핑 (선택)
ORG_MAPPING=ABC회사:default,개인:personal
```

**코드**
```python
from config.settings import get_settings

settings = get_settings()

# 방법 1: DB 이름으로 선택
company_client = get_supabase_client("default")
personal_client = get_supabase_client("personal")

# 방법 2: 조직명으로 선택
abc_db = settings.get_database_for_org("ABC회사")
personal_db = settings.get_database_for_org("개인")

# 방법 3: 기본 DB (명시하지 않음)
default_client = get_supabase_client()  # 회사 DB 사용
```

**CLI 사용**
```bash
# 기본 DB에 저장
python scripts/save_document.py "회의록 내용" "회의록 제목"

# 개인 DB에 저장
python scripts/save_document.py --db-name personal "개인 노트" "노트 제목"

# 기본 DB에서 검색
python scripts/search_documents.py "프로젝트"

# 개인 DB에서 검색
python scripts/search_documents.py --db-name personal "학습"
```

### 5.3 대규모 조직 (여러 팀/부서)

**.env**
```env
# 기본 (회사 공용)
SUPABASE_URL=https://company.supabase.co
SUPABASE_KEY=company-key

# 팀별 DB
SUPABASE_DATABASES=dev_team,sales_team,research_team
SUPABASE_DEV_TEAM_URL=https://dev-team.supabase.co
SUPABASE_DEV_TEAM_KEY=dev-key
SUPABASE_SALES_TEAM_URL=https://sales-team.supabase.co
SUPABASE_SALES_TEAM_KEY=sales-key
SUPABASE_RESEARCH_TEAM_URL=https://research-team.supabase.co
SUPABASE_RESEARCH_TEAM_KEY=research-key

# 조직 매핑
ORG_MAPPING=개발팀:dev_team,영업팀:sales_team,연구팀:research_team
```

**코드**
```python
from config.settings import get_settings

settings = get_settings()

# 팀별 자동 라우팅
teams = settings.list_organizations()

for team_name in teams:
    team_db = settings.get_database_for_org(team_name)
    if team_db:
        # 팀별 처리
        documents = search_documents(query, db_name=team_db.name)
```

---

## 6. 마이그레이션 경로

### Phase 1: 호환성 유지 (즉시 가능)

```
현재: SUPABASE_URL, SUPABASE_KEY
→ 변경 없음 (하위 호환성 100%)
```

### Phase 2: 다중 DB 지원 (점진적)

**신규 기능 추가** (.env 확장)

```env
# 기존 설정 유지
SUPABASE_URL=...
SUPABASE_KEY=...

# 새로운 DB 추가 (선택)
SUPABASE_DATABASES=personal
SUPABASE_PERSONAL_URL=...
SUPABASE_PERSONAL_KEY=...
```

**스크립트 업데이트** (점진적)
- `save_document.py`: `--db-name` 인자 추가
- `search_documents.py`: `--db-name` 인자 추가
- 기존 사용자는 인자 생략하면 기존대로 작동

### Phase 3: 고급 기능 (필요시)

```env
# 조직 매핑
ORG_MAPPING=ABC회사:company,개인:personal

# 임베딩 설정
EMBEDDING_TYPE=openai
OPENAI_API_KEY=...
```

---

## 7. 문제 해결

### Q1: "SUPABASE_PERSONAL_KEY not found"

**원인**: 추가 DB 설정 누락

**해결**:
```env
# SUPABASE_DATABASES에 추가했으면
# 다음 두 환경변수도 필수:
SUPABASE_DATABASES=personal
SUPABASE_PERSONAL_URL=...
SUPABASE_PERSONAL_KEY=...
```

### Q2: "기본 DB가 설정되지 않음"

**원인**: `SUPABASE_URL` 또는 `SUPABASE_KEY` 누락

**해결**: 기본 설정은 선택사항이 아님
```env
# 필수 (다중 DB 사용 시에도)
SUPABASE_URL=https://...
SUPABASE_KEY=...
```

### Q3: 기존 코드와 호환되나?

**답변**: 완벽히 호환됩니다.
```python
# 기존 코드 (변경 없음)
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# 새 코드 (권장)
settings = get_settings()
db = settings.get_default_database()
```

---

## 8. 체크리스트

### 초기 설정

- [ ] `config/settings.py` 파일 생성
- [ ] `config/.env.example.multi-db` 파일 생성
- [ ] `.env` 파일에 설정값 입력
- [ ] Pydantic 의존성 설치 확인

### 코드 수정

- [ ] `supabase_client.py` 업데이트 (db_name 파라미터)
- [ ] `save_document.py` 업데이트 (--db-name 인자)
- [ ] `search_documents.py` 업데이트 (--db-name 인자)
- [ ] 기존 테스트 통과 확인

### 문서화

- [ ] README.md 업데이트
- [ ] skill.md에 다중 DB 사용법 추가
- [ ] .env.example.multi-db 설명 추가

### 테스트

- [ ] 단일 DB 호환성 테스트
- [ ] 다중 DB 설정 테스트
- [ ] 각 DB 연결 테스트
- [ ] 조직 매핑 테스트

---

## 9. 성능 및 보안 권장사항

### 성능

1. **싱글톤 캐싱**
   ```python
   @lru_cache(maxsize=1)
   def get_settings():
       return SettingsLoader.from_env()
   ```

2. **클라이언트 풀**
   - DB당 1개 클라이언트 인스턴스만 유지
   - 재사용으로 오버헤드 최소화

### 보안

1. **환경변수 검증**
   ```python
   # 설정 로드 시 자동 검증
   settings.validate_all_credentials()
   ```

2. **민감한 정보 마스킹**
   ```python
   # 로그 출력 시
   settings.to_dict(exclude_secrets=True)
   ```

3. **Service Role Key 강제**
   - Anon Key 감지 시 경고
   - 프로덕션에서는 강제

---

## 참고: 설정 파일 구조

### settings.py 클래스 다이어그램

```
MultiDatabaseSettings
├─ databases: Dict[str, DatabaseConfig]
│  ├─ name: str
│  ├─ db_type: DatabaseTypeEnum
│  ├─ credentials: SupabaseCredentials
│  │  ├─ url: str
│  │  └─ key: str
│  ├─ enabled: bool
│  ├─ is_default: bool
│  └─ description: Optional[str]
├─ embedding: EmbeddingConfig
│  ├─ type: "openai" | "local"
│  ├─ openai_api_key: Optional[str]
│  ├─ openai_model: str
│  ├─ auto_detect_language: bool
│  └─ ...
├─ search: SearchConfig
│  ├─ limit: int
│  ├─ keyword_weight: float
│  └─ vector_weight: float
├─ organizations: List[OrganizationMapping]
│  ├─ org_name: str
│  ├─ database_name: str
│  └─ priority: int
└─ log_level: str
```

---

**설계 완료!** 다음은 [구현 가이드](./MULTI_DB_IMPLEMENTATION_GUIDE.md)를 참고하세요.
