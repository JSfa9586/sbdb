# 다중 Supabase DB 설정 - 기존 스크립트 통합 가이드

**목표**: Option A (환경변수 기반) 선택안을 기존 코드에 통합
**예상 시간**: 30분-1시간
**하위 호환성**: 100% 유지

---

## 단계별 통합 가이드

### Step 1: 의존성 설치

```bash
# Pydantic 설치 (설정 검증용)
pip install pydantic>=2.0 pydantic-settings python-dotenv
```

**확인**:
```bash
python -c "import pydantic; print(f'Pydantic {pydantic.__version__}')"
```

### Step 2: 설정 파일 준비

1. **config/settings.py 생성** (이미 생성됨)
   ```bash
   ls -la config/settings.py
   ```

2. **.env.example.multi-db 생성** (이미 생성됨)
   ```bash
   ls -la config/.env.example.multi-db
   ```

3. **.env 파일 확인**
   ```bash
   # 기존 설정 확인
   grep SUPABASE config/.env
   ```

### Step 3: 기존 스크립트 수정

#### 3.1 supabase_client.py 수정

**현재 코드**:
```python
# 기존: config/scripts/supabase_client.py (약 104줄)
import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'config', '.env'))

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

def get_supabase_client():
    """..."""
    global _supabase_client
    if _supabase_client is None:
        _supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _supabase_client
```

**수정 코드** (하위 호환성 유지):
```python
"""
Supabase Client Helper for Knowledge Manager
Provides easy access to Supabase database with multi-DB support
"""

import os
import sys
from typing import Optional
from pathlib import Path

# 상대 경로 지원 (scripts 디렉토리에서 실행)
script_dir = Path(__file__).parent
config_dir = script_dir.parent / "config"

# 환경변수 로드
from dotenv import load_dotenv
dotenv_path = config_dir / ".env"
if dotenv_path.exists():
    load_dotenv(str(dotenv_path))

# 새 설정 로더 import
from config.settings import get_settings, SettingsLoader

# Singleton client 캐시
_supabase_clients = {}
_supabase_clients_lock = None

try:
    from threading import RLock
    _supabase_clients_lock = RLock()
except ImportError:
    pass


def get_supabase_client(db_name: Optional[str] = None):
    """
    Get or create Supabase client (singleton pattern)

    Args:
        db_name: Optional database name (default: uses configured default)

    Returns:
        Supabase client instance

    Note:
        For backward compatibility, call without db_name to use default DB
    """
    global _supabase_clients

    try:
        from supabase import create_client, Client
    except ImportError:
        raise ImportError(
            "Supabase library not installed. "
            "Install with: pip install supabase"
        )

    # 설정 로드
    try:
        settings = get_settings()
    except Exception as e:
        raise ValueError(
            f"Failed to load settings: {e}\n"
            f"Make sure config/.env is properly configured"
        )

    # DB 설정 선택
    if db_name:
        db_config = settings.get_database(db_name)
        if not db_config:
            raise ValueError(
                f"Database '{db_name}' not found. "
                f"Available: {settings.list_databases()}"
            )
    else:
        db_config = settings.get_default_database()
        if not db_config:
            raise ValueError(
                "No default database configured. "
                "Set SUPABASE_URL and SUPABASE_KEY in .env"
            )

    # 스레드 안전하게 캐시 확인
    client_key = db_config.name
    if _supabase_clients_lock:
        with _supabase_clients_lock:
            if client_key in _supabase_clients:
                return _supabase_clients[client_key]
    elif client_key in _supabase_clients:
        return _supabase_clients[client_key]

    # 새 클라이언트 생성
    try:
        url = db_config.credentials.url
        key = db_config.credentials.key

        client = create_client(url, key)

        # 캐시 저장
        if _supabase_clients_lock:
            with _supabase_clients_lock:
                _supabase_clients[client_key] = client
        else:
            _supabase_clients[client_key] = client

        db_display = f"{db_config.name} (type={db_config.db_type.value})"
        print(f"Connected to Supabase: {db_display}", file=sys.stderr)

        return client

    except Exception as e:
        raise ConnectionError(
            f"Failed to connect to Supabase ({db_config.name}): {e}"
        )


def test_connection(db_name: Optional[str] = None) -> bool:
    """
    Test Supabase connection

    Args:
        db_name: Optional database name (default: test default DB)

    Returns:
        True if connection successful, False otherwise
    """
    try:
        client = get_supabase_client(db_name)
        result = client.table('documents').select('id').limit(1).execute()

        db_display = db_name or "default"
        print(f"✓ Supabase connection successful ({db_display})!", file=sys.stderr)
        return True

    except Exception as e:
        db_display = db_name or "default"
        print(
            f"✗ Supabase connection failed ({db_display}): {e}",
            file=sys.stderr
        )
        return False


# CLI interface for testing
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Manage Supabase connections")
    parser.add_argument("--test", nargs="?", const="all", help="Test connection (optional: specify db name)")
    parser.add_argument("--list", action="store_true", help="List available databases")
    parser.add_argument("--check-creds", action="store_true", help="Validate all credentials")

    args = parser.parse_args()

    if args.list:
        settings = get_settings()
        print("Available databases:")
        for db_name in settings.list_databases():
            db = settings.get_database(db_name)
            is_default = " (default)" if db.is_default else ""
            print(f"  - {db_name}{is_default}")

    elif args.check_creds:
        settings = get_settings()
        print("Checking credentials...")
        results = settings.validate_all_credentials()
        for db_name, is_valid in results.items():
            status = "✓" if is_valid else "⚠"
            key_type = "Service Key" if is_valid else "Anon Key (warn)"
            print(f"  {status} {db_name}: {key_type}")

    elif args.test:
        if args.test == "all":
            settings = get_settings()
            all_ok = True
            for db_name in settings.list_databases():
                if not test_connection(db_name):
                    all_ok = False
            sys.exit(0 if all_ok else 1)
        else:
            success = test_connection(args.test)
            sys.exit(0 if success else 1)

    else:
        # 기본: 기본 DB 테스트
        test_connection()
```

**변경 사항**:
- ✅ `db_name` 파라미터 추가
- ✅ 다중 클라이언트 캐싱
- ✅ 스레드 안전성 (RLock)
- ✅ 상세한 에러 메시지
- ✅ 완벽한 하위 호환성

#### 3.2 save_document.py 수정

**현재 함수 시그니처**:
```python
def save_document(
    content: str,
    title: Optional[str] = None,
    tags: Optional[List[str]] = None,
    content_type: Optional[str] = None,
    skip_embedding: bool = False,
    force: bool = False
) -> dict:
```

**수정 함수 시그니처**:
```python
def save_document(
    content: str,
    title: Optional[str] = None,
    tags: Optional[List[str]] = None,
    content_type: Optional[str] = None,
    skip_embedding: bool = False,
    force: bool = False,
    db_name: Optional[str] = None  # 추가
) -> dict:
```

**구현 예시**:
```python
def save_document(
    content: str,
    title: Optional[str] = None,
    tags: Optional[List[str]] = None,
    content_type: Optional[str] = None,
    skip_embedding: bool = False,
    force: bool = False,
    db_name: Optional[str] = None
) -> dict:
    """
    Save document to Supabase

    Args:
        content: Document content
        title: Document title (auto-extracted if not provided)
        tags: List of tags (auto-extracted if not provided)
        content_type: Content type (auto-detected if not provided)
        skip_embedding: Skip embedding generation (for testing)
        force: Force save even if duplicate detected
        db_name: Supabase database name (default: uses default DB)

    Returns:
        Saved document data
    """
    # 기존 코드에서 client 생성 부분만 변경
    from supabase_client import get_supabase_client

    try:
        client = get_supabase_client(db_name)  # db_name 전달
    except (ValueError, ConnectionError) as e:
        print(f"Database error: {e}", file=sys.stderr)
        sys.exit(1)

    # 이후 기존 코드 유지...
    # 모든 client.table(...) 호출이 올바른 DB에 연결됨
```

**CLI 인자 추가**:
```python
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Save document to SBDB")

    # ... 기존 인자들 ...

    # 추가
    parser.add_argument(
        "--db-name",
        type=str,
        default=None,
        help="Database name (default: use configured default database)"
    )

    args = parser.parse_args()

    # 사용
    result = save_document(
        content=args.content,
        title=args.title,
        tags=args.tags,
        db_name=args.db_name  # 전달
    )
```

#### 3.3 search_documents.py 수정

**함수 수정**:
```python
def search_documents(
    query: str,
    limit: int = 9999,
    offset: int = 0,
    use_embedding: bool = True,
    tag_filter: Optional[str] = None,
    db_name: Optional[str] = None  # 추가
) -> List[Dict]:
    """
    Search documents using hybrid search (keyword + vector)

    Args:
        query: Search query
        limit: Maximum number of results
        offset: Result offset for pagination
        use_embedding: Use vector embedding search
        tag_filter: Filter by tag name (optional)
        db_name: Supabase database name (default: uses default DB)

    Returns:
        List of matching documents
    """
    from supabase_client import get_supabase_client

    try:
        client = get_supabase_client(db_name)  # db_name 전달
    except (ValueError, ConnectionError) as e:
        print(f"Database error: {e}", file=sys.stderr)
        sys.exit(1)

    # 이후 기존 코드 유지...
```

#### 3.4 다른 스크립트 수정

동일한 패턴으로 수정하면 됩니다:

| 파일 | 함수 이름 | 추가 파라미터 |
|------|---------|-------------|
| get_document.py | `get_document()` | `db_name` |
| list_documents.py | `list_documents()` | `db_name` |
| delete_document.py | `delete_document()` | `db_name` |
| update_document.py | `update_document()` | `db_name` |

---

### Step 4: .env 파일 설정

#### 4.1 기존 사용자 (변경 없음)

```env
# 이미 설정되어 있음
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-service-role-key

# 그 외 기존 설정 유지
EMBEDDING_TYPE=openai
OPENAI_API_KEY=sk-...
```

**작업**: 없음 (완벽한 호환성)

#### 4.2 다중 DB 추가 (선택)

```env
# 기본 설정 (필수)
SUPABASE_URL=https://company.supabase.co
SUPABASE_KEY=company-service-role-key

# 추가 DB 설정 (선택)
SUPABASE_DATABASES=personal,dev

# 개인용 DB
SUPABASE_PERSONAL_URL=https://personal.supabase.co
SUPABASE_PERSONAL_KEY=personal-service-role-key

# 개발용 DB (선택)
# SUPABASE_DEV_URL=https://dev.supabase.co
# SUPABASE_DEV_KEY=dev-service-role-key

# 조직 매핑 (선택)
# ORG_MAPPING=ABC회사:default,개인:personal

# 기타 설정 유지
EMBEDDING_TYPE=openai
OPENAI_API_KEY=sk-...
```

---

### Step 5: 테스트

#### 5.1 설정 검증

```bash
# 설정 로드 및 검증
cd /path/to/sbdb
python -m config.settings
```

**예상 출력**:
```
설정 로드 성공!
활성 DB: ['default', 'personal']
기본 DB: DatabaseConfig(name=default, type=default, ...)

설정 요약:
{
  "databases": {
    "default": {
      "name": "default",
      "db_type": "default",
      "is_default": true,
      "enabled": true,
      "credentials": {
        "url": "https://company.supabase.co",
        "key": "comp...key"
      }
    },
    ...
  }
}
```

#### 5.2 연결 테스트

```bash
# 기본 DB 테스트
python scripts/supabase_client.py --test

# 모든 DB 테스트
python scripts/supabase_client.py --test all

# 특정 DB 테스트
python scripts/supabase_client.py --test personal

# DB 목록 확인
python scripts/supabase_client.py --list

# 자격증명 검증
python scripts/supabase_client.py --check-creds
```

**예상 출력**:
```
✓ Supabase connection successful (default)!
✓ Supabase connection successful (personal)!
```

#### 5.3 문서 저장/검색 테스트

```bash
# 기본 DB에 저장
python scripts/save_document.py --content "테스트" --title "테스트 제목"

# 개인 DB에 저장
python scripts/save_document.py --content "개인 노트" --title "노트" --db-name personal

# 검색
python scripts/search_documents.py "테스트"
python scripts/search_documents.py "노트" --db-name personal
```

#### 5.4 자동화 테스트

```bash
# pytest 실행
cd tests
pytest test_settings.py -v

# 모든 테스트 실행
pytest test_settings.py --tb=short
```

**예상 결과**: 모든 테스트 통과 (100개 이상)

---

### Step 6: 문서 업데이트

#### 6.1 README.md 업데이트

```markdown
## 다중 데이터베이스 지원

이 스킬은 이제 여러 Supabase 데이터베이스를 동시에 지원합니다.

### 기본 사용법 (변경 없음)

```bash
python scripts/save_document.py --content "내용"
```

### 여러 DB 사용

```bash
# .env에 설정
SUPABASE_DATABASES=personal
SUPABASE_PERSONAL_URL=https://personal.supabase.co
SUPABASE_PERSONAL_KEY=...

# CLI에서 지정
python scripts/save_document.py --content "내용" --db-name personal
```

### 조직별 자동 라우팅

```bash
# .env에서
ORG_MAPPING=ABC회사:default,개인:personal

# 스킬에서 자동 감지
"ABC회사 회의록 저장해줘" → default DB에 저장
"개인 노트 저장해줘" → personal DB에 저장
```

자세한 내용은 [MULTI_DB_CONFIGURATION_DESIGN.md](./MULTI_DB_CONFIGURATION_DESIGN.md)를 참고하세요.
```

#### 6.2 skill.md 업데이트

```markdown
## 다중 데이터베이스 기능

### 개인용/회사용 DB 분리

설정:
- `.env`에서 `SUPABASE_DATABASES=personal,company` 설정
- 각 DB의 URL과 KEY 설정

사용 방법:
- "개인 노트 저장": personal DB
- "회사 회의록 저장": company DB (기본)
- "ABC회사 문서 찾아줘": 자동 조직 감지

### 조직별 자동 라우팅

설정: `ORG_MAPPING=ABC회사:company,개인:personal`

사용:
- "ABC회사 2025년 회의록 저장해줘" → company DB
- "개인 공부 노트 검색해줘" → personal DB
```

---

## 검증 체크리스트

### 코드 수정
- [ ] `supabase_client.py` 수정 및 테스트
- [ ] `save_document.py` 수정 및 테스트
- [ ] `search_documents.py` 수정 및 테스트
- [ ] 기타 스크립트 수정
- [ ] 기존 테스트 통과 확인

### 설정
- [ ] `config/settings.py` 생성 확인
- [ ] `.env.example.multi-db` 생성 확인
- [ ] `.env` 파일 구성 확인
- [ ] 환경변수 검증

### 테스트
- [ ] `supabase_client.py --test` 통과
- [ ] `pytest test_settings.py` 통과
- [ ] 문서 저장 테스트 통과
- [ ] 문서 검색 테스트 통과

### 문서
- [ ] README.md 업데이트
- [ ] skill.md 업데이트
- [ ] 변경 로그 작성

### 배포
- [ ] Staging 환경 테스트
- [ ] Production 배포 준비
- [ ] 팀원 공지

---

## 문제 해결

### 문제: "ValidationError: 1 validation error..."

**원인**: 환경변수 형식이 잘못됨

**해결**:
```bash
# 환경변수 확인
echo $SUPABASE_DATABASES
echo $SUPABASE_PERSONAL_URL

# 형식 검증
python -m config.settings
```

### 문제: "Unknown database: 'personal'"

**원인**: SUPABASE_DATABASES에 personal을 추가했지만
SUPABASE_PERSONAL_URL/KEY가 없음

**해결**:
```env
SUPABASE_DATABASES=personal
SUPABASE_PERSONAL_URL=https://personal.supabase.co
SUPABASE_PERSONAL_KEY=personal-key
```

### 문제: 기존 코드가 작동하지 않음

**원인**: 호환성 문제 (대부분 발생하지 않음)

**해결**:
```python
# db_name 생략하면 기존대로 작동
client = get_supabase_client()  # 기본 DB 사용

# 명시적으로 기본 DB 지정
client = get_supabase_client("default")
```

### 문제: 속도 저하

**원인**: 매번 클라이언트를 생성하는 경우

**확인**:
```python
# 캐싱 확인
_supabase_clients  # 비어있지 않아야 함
```

---

## 성능 팁

### 1. 클라이언트 재사용

```python
# ❌ 비효율적
for i in range(100):
    client = get_supabase_client()  # 매번 생성
    client.table(...).select(...)

# ✅ 효율적
client = get_supabase_client()  # 1회만
for i in range(100):
    client.table(...).select(...)
```

### 2. 배치 작업

```python
# 여러 DB에서 작업할 때
settings = get_settings()
for db_name in settings.list_databases():
    client = get_supabase_client(db_name)
    # 배치 처리
```

### 3. 연결 풀 (고급)

```python
# 로컬 캐시 재사용
from functools import lru_cache

@lru_cache(maxsize=10)
def get_cached_client(db_name: str):
    return get_supabase_client(db_name)
```

---

## 다음 단계

1. **기본 통합 완료 후**
   - 조직 매핑 기능 추가
   - 스킬에서 자동 조직 감지

2. **심화 기능**
   - 조직별 저장소 분리
   - 권한 관리
   - 감사 로그

3. **대규모 배포**
   - 연결 풀 최적화
   - 캐싱 전략
   - 모니터링

---

**통합 완료!** 이제 다중 Supabase DB를 지원하는 준비가 되었습니다.
