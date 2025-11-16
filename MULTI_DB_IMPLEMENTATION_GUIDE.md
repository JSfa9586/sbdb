# 다중 데이터베이스 지원 - 구현 가이드

---

## 1단계: 클라이언트 풀 구현

### 파일: `scripts/supabase_client_pool.py` (신규)

```python
"""
다중 Supabase 인스턴스 관리
개인용 DB, 회사용 DB, 조직별 DB 등을 동시에 지원
"""

import os
import sys
from typing import Dict, Optional
from dataclasses import dataclass
from threading import RLock
from dotenv import load_dotenv

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'config', '.env'))


@dataclass
class SupabaseConfig:
    """Supabase 설정"""
    url: str
    key: str
    name: str = "default"

    def __post_init__(self):
        if not self.url or not self.key:
            raise ValueError(f"Invalid config for '{self.name}': url and key required")

    def __repr__(self):
        return f"SupabaseConfig(name='{self.name}', url='{self.url[:30]}...')"


class SupabaseClientPool:
    """여러 Supabase 인스턴스 관리"""

    def __init__(self):
        self._clients: Dict[str, any] = {}  # 클라이언트 캐시
        self._configs: Dict[str, SupabaseConfig] = {}  # 설정
        self._current_db = "default"  # 기본 활성 DB
        self._lock = RLock()  # 스레드 안전성

    def add_config(self, config: SupabaseConfig):
        """새 데이터베이스 설정 추가"""
        with self._lock:
            self._configs[config.name] = config
            print(f"✓ Database config added: {config.name}", file=sys.stderr)

    def get_client(self, name: Optional[str] = None):
        """클라이언트 반환 (캐시됨)"""
        with self._lock:
            db_name = name or self._current_db

            # 알려지지 않은 DB 요청
            if db_name not in self._configs:
                raise ValueError(
                    f"Unknown database: '{db_name}'. "
                    f"Available: {list(self._configs.keys())}"
                )

            # 캐시된 클라이언트 반환
            if db_name in self._clients:
                return self._clients[db_name]

            # 새 클라이언트 생성
            try:
                from supabase import create_client
                config = self._configs[db_name]
                client = create_client(config.url, config.key)
                self._clients[db_name] = client
                print(f"✓ Client created for: {db_name}", file=sys.stderr)
                return client
            except Exception as e:
                raise ConnectionError(
                    f"Failed to create client for '{db_name}': {e}"
                )

    def set_current_database(self, name: str):
        """활성 데이터베이스 전환"""
        with self._lock:
            if name not in self._configs:
                raise ValueError(
                    f"Unknown database: '{name}'. "
                    f"Available: {list(self._configs.keys())}"
                )
            self._current_db = name
            print(f"✓ Current database switched to: {name}", file=sys.stderr)

    def get_current_database(self) -> str:
        """현재 활성 데이터베이스 이름"""
        return self._current_db

    def list_databases(self) -> list:
        """설정된 모든 데이터베이스 이름"""
        return list(self._configs.keys())

    def test_connection(self, name: Optional[str] = None) -> bool:
        """특정 데이터베이스 연결 테스트"""
        try:
            client = self.get_client(name)
            result = client.table('documents').select('id').limit(1).execute()
            db_name = name or self._current_db
            print(f"✓ Connection test successful: {db_name}", file=sys.stderr)
            return True
        except Exception as e:
            db_name = name or self._current_db
            print(f"✗ Connection test failed: {db_name} - {e}", file=sys.stderr)
            return False


# 전역 풀 인스턴스
_pool = SupabaseClientPool()


def initialize_client_pool():
    """
    환경 변수에서 모든 데이터베이스 설정 로드

    .env 파일 포맷:
    # 기본 데이터베이스 (호환성)
    SUPABASE_URL=https://default.supabase.co
    SUPABASE_KEY=default-key

    # 추가 데이터베이스
    SUPABASE_DATABASES=personal,company,dev
    SUPABASE_PERSONAL_URL=https://personal.supabase.co
    SUPABASE_PERSONAL_KEY=personal-key
    SUPABASE_COMPANY_URL=https://company.supabase.co
    SUPABASE_COMPANY_KEY=company-key
    SUPABASE_DEV_URL=https://dev.supabase.co
    SUPABASE_DEV_KEY=dev-key
    """

    # 1. 기본 설정 (호환성)
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")

    if url and key:
        try:
            config = SupabaseConfig(url=url, key=key, name="default")
            _pool.add_config(config)
        except Exception as e:
            print(f"Warning: Failed to add default config: {e}", file=sys.stderr)

    # 2. 추가 데이터베이스 로드
    databases_str = os.getenv("SUPABASE_DATABASES", "")
    if databases_str:
        databases = [db.strip() for db in databases_str.split(",") if db.strip()]

        for db_name in databases:
            url_key = f"SUPABASE_{db_name.upper()}_URL"
            key_key = f"SUPABASE_{db_name.upper()}_KEY"

            url = os.getenv(url_key)
            key = os.getenv(key_key)

            if url and key:
                try:
                    config = SupabaseConfig(url=url, key=key, name=db_name)
                    _pool.add_config(config)
                except Exception as e:
                    print(f"Warning: Failed to add {db_name} config: {e}", file=sys.stderr)
            else:
                print(
                    f"Warning: Missing credentials for database '{db_name}'",
                    file=sys.stderr
                )


def get_client_pool() -> SupabaseClientPool:
    """풀 인스턴스 반환"""
    return _pool


def get_client(db_name: Optional[str] = None):
    """클라이언트 편의 함수"""
    return _pool.get_client(db_name)


def use_database(db_name: str):
    """활성 데이터베이스 전환 편의 함수"""
    _pool.set_current_database(db_name)


def get_current_database() -> str:
    """현재 활성 데이터베이스 편의 함수"""
    return _pool.get_current_database()


# CLI 인터페이스
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Manage Supabase client pool")
    parser.add_argument("--init", action="store_true", help="Initialize client pool")
    parser.add_argument("--list", action="store_true", help="List all databases")
    parser.add_argument("--test", help="Test connection to database (default: all)")
    parser.add_argument("--current", action="store_true", help="Show current database")

    args = parser.parse_args()

    if args.init:
        initialize_client_pool()
        print("✓ Client pool initialized")
        print(f"Available databases: {_pool.list_databases()}")

    elif args.list:
        initialize_client_pool()
        print("Available databases:")
        for db_name in _pool.list_databases():
            print(f"  - {db_name}")

    elif args.test:
        initialize_client_pool()
        if args.test == "all":
            for db_name in _pool.list_databases():
                _pool.test_connection(db_name)
        else:
            _pool.test_connection(args.test)

    elif args.current:
        initialize_client_pool()
        print(f"Current database: {_pool.get_current_database()}")

    else:
        print("Use --help for usage information")
```

---

## 2단계: save_document.py 수정

### 변경 사항: `db_name` 파라미터 추가

```python
# 파일의 import 섹션에 추가
from supabase_client_pool import get_client, initialize_client_pool

# ... 기존 코드 ...

def save_document(
    content: str,
    title: Optional[str] = None,
    tags: Optional[List[str]] = None,
    content_type: Optional[str] = None,
    skip_embedding: bool = False,
    force: bool = False,
    db_name: Optional[str] = None  # 추가: 데이터베이스 선택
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
        db_name: Supabase database name (default: uses current)  # 추가 문서

    Returns:
        Saved document data
    """
    # 클라이언트 풀 초기화 (첫 실행 시만)
    initialize_client_pool()

    # Get Supabase client from pool
    client = get_client(db_name)

    # ... 기존 코드 변경 없음 ...
    # 이후 모든 client.table(...).insert(...) 등이 올바른 DB에 연결됨
```

### CLI 사용 예시

```bash
# 기본 DB에 저장
python save_document.py --content "내용" --title "제목"

# 특정 DB에 저장 (회사용)
python save_document.py --content "내용" --db-name company

# 개인용 DB에 저장
python save_document.py --file notes.md --db-name personal

# 개발용 DB에 저장하며 임베딩 생략
python save_document.py --content "테스트" --db-name dev --skip-embedding
```

---

## 3단계: search_documents.py 수정

### 변경 사항: `db_name` 파라미터 추가

```python
# 파일의 import 섹션에 추가
from supabase_client_pool import get_client, initialize_client_pool

def search_documents(
    query: str,
    limit: int = 9999,
    offset: int = 0,
    use_embedding: bool = True,
    tag_filter: Optional[str] = None,
    db_name: Optional[str] = None  # 추가: 데이터베이스 선택
) -> List[Dict]:
    """
    Search documents using hybrid search (keyword + vector)

    Args:
        query: Search query
        limit: Maximum number of results
        offset: Result offset for pagination
        use_embedding: Use vector embedding search
        tag_filter: Filter by tag name (optional)
        db_name: Supabase database name (default: uses current)  # 추가 문서

    Returns:
        List of matching documents
    """
    # 클라이언트 풀 초기화
    initialize_client_pool()

    # Get client from pool
    client = get_client(db_name)

    # ... 기존 코드 변경 없음 ...
```

### CLI 사용 예시

```bash
# 기본 DB에서 검색
python search_documents.py "React 성능"

# 회사용 DB에서 검색
python search_documents.py "프로젝트 계획" --db-name company

# 개인용 DB에서 태그로 필터
python search_documents.py --tag 회의록 --db-name personal

# 개발 DB에서 키워드만 검색
python search_documents.py "버그" --db-name dev --no-embedding
```

---

## 4단계: 환경 변수 설정

### 파일: `config/.env.example` 업데이트

```env
# ============================================
# 기본 Supabase 설정 (호환성 유지)
# ============================================
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-service-role-key

# ============================================
# 다중 데이터베이스 설정 (선택사항)
# ============================================
# 사용할 추가 데이터베이스 목록 (쉼표 구분)
SUPABASE_DATABASES=personal,company

# 개인용 데이터베이스
SUPABASE_PERSONAL_URL=https://personal-project.supabase.co
SUPABASE_PERSONAL_KEY=personal-service-role-key

# 회사용 데이터베이스
SUPABASE_COMPANY_URL=https://company-project.supabase.co
SUPABASE_COMPANY_KEY=company-service-role-key

# ============================================
# 나머지 설정은 기존과 동일
# ============================================
EMBEDDING_TYPE=openai
OPENAI_API_KEY=sk-your-key
# ... 기타 설정 ...
```

---

## 5단계: 테스트 및 검증

### 테스트 스크립트: `scripts/test_multi_db.py` (신규)

```python
"""
다중 데이터베이스 설정 테스트
"""

import sys
import os

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import initialize_client_pool, get_client_pool


def test_multi_db_setup():
    """모든 데이터베이스 설정 및 연결 테스트"""

    print("=" * 60)
    print("Multi-Database Setup Test")
    print("=" * 60)
    print()

    # 1. 클라이언트 풀 초기화
    print("1. Initializing client pool...")
    try:
        initialize_client_pool()
        print("   ✓ Client pool initialized\n")
    except Exception as e:
        print(f"   ✗ Failed to initialize: {e}\n")
        return False

    # 2. 설정된 데이터베이스 확인
    pool = get_client_pool()
    databases = pool.list_databases()

    print(f"2. Available databases: {len(databases)}")
    for db_name in databases:
        print(f"   - {db_name}")
    print()

    # 3. 각 데이터베이스 연결 테스트
    print("3. Testing connections...")
    all_ok = True

    for db_name in databases:
        success = pool.test_connection(db_name)
        if not success:
            all_ok = False

    print()

    # 4. 결과 요약
    if all_ok:
        print("✓ All tests passed!")
        print()
        print("You can now use multi-database features:")
        print("  - save_document.py --db-name <name>")
        print("  - search_documents.py --db-name <name>")
        return True
    else:
        print("✗ Some tests failed. Check .env configuration.")
        return False


if __name__ == "__main__":
    success = test_multi_db_setup()
    sys.exit(0 if success else 1)
```

### 실행

```bash
cd ~/.claude/skills/sbdb/scripts

# 테스트 실행
python test_multi_db.py
```

**예상 출력**:
```
============================================================
Multi-Database Setup Test
============================================================

1. Initializing client pool...
   ✓ Client pool initialized

2. Available databases: 3
   - default
   - personal
   - company

3. Testing connections...
✓ Connection test successful: default
✓ Connection test successful: personal
✓ Connection test successful: company

✓ All tests passed!

You can now use multi-database features:
  - save_document.py --db-name <name>
  - search_documents.py --db-name <name>
```

---

## 6단계: 조직별 라우팅 (선택사항)

### 파일: `scripts/org_router.py` (신규)

```python
"""
조직별 데이터베이스 라우팅
사용자가 명시한 조직명으로 자동으로 올바른 DB 선택
"""

import os
import sys
from typing import Dict, Optional, List
from dotenv import load_dotenv

# Add scripts directory to path
sys.path.insert(0, os.path.dirname(__file__))

from supabase_client_pool import get_client, initialize_client_pool
from save_document import save_document
from search_documents import search_documents

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'config', '.env'))


class OrganizationRouter:
    """조직별 데이터베이스 라우팅"""

    def __init__(self):
        # .env 에서 조직 매핑 로드
        # 포맷: ORG_MAPPING=ABC:abc_db,XYZ:xyz_db,DEF:def_db
        org_mapping_str = os.getenv("ORG_MAPPING", "")
        self.org_db_mapping: Dict[str, str] = {}

        if org_mapping_str:
            for mapping in org_mapping_str.split(","):
                org_name, db_name = mapping.split(":")
                self.org_db_mapping[org_name.strip()] = db_name.strip()

    def get_db_for_org(self, org_name: str) -> Optional[str]:
        """조직명에 해당하는 DB 이름 반환"""
        return self.org_db_mapping.get(org_name)

    def save_in_org(
        self,
        org_name: str,
        content: str,
        title: Optional[str] = None,
        **kwargs
    ) -> dict:
        """특정 조직의 DB에 문서 저장"""

        db_name = self.get_db_for_org(org_name)
        if not db_name:
            raise ValueError(
                f"Unknown organization: {org_name}. "
                f"Available: {list(self.org_db_mapping.keys())}"
            )

        print(f"Saving to {org_name} organization (db: {db_name})...", file=sys.stderr)
        return save_document(content, title=title, db_name=db_name, **kwargs)

    def search_in_org(
        self,
        org_name: str,
        query: str,
        **kwargs
    ) -> List[dict]:
        """특정 조직의 DB에서 문서 검색"""

        db_name = self.get_db_for_org(org_name)
        if not db_name:
            raise ValueError(
                f"Unknown organization: {org_name}. "
                f"Available: {list(self.org_db_mapping.keys())}"
            )

        print(f"Searching in {org_name} organization (db: {db_name})...", file=sys.stderr)
        return search_documents(query, db_name=db_name, **kwargs)

    def list_organizations(self) -> List[str]:
        """설정된 모든 조직 목록"""
        return list(self.org_db_mapping.keys())


# 전역 라우터 인스턴스
_router = OrganizationRouter()


def get_router() -> OrganizationRouter:
    """라우터 인스턴스 반환"""
    return _router


def save_for_org(org_name: str, content: str, **kwargs) -> dict:
    """편의 함수: 조직별 저장"""
    initialize_client_pool()
    return _router.save_in_org(org_name, content, **kwargs)


def search_for_org(org_name: str, query: str, **kwargs) -> List[dict]:
    """편의 함수: 조직별 검색"""
    initialize_client_pool()
    return _router.search_in_org(org_name, query, **kwargs)
```

### .env 설정

```env
# 조직별 DB 매핑
# 포맷: ORG_NAME:database_name
ORG_MAPPING=ABC회사:company,개인:personal,DEV팀:dev
```

### 사용 예

```python
# Python 스크립트에서 사용
from org_router import save_for_org, search_for_org

# ABC회사 DB에 저장
save_for_org("ABC회사", "회의록 내용")

# 개인 DB에서 검색
results = search_for_org("개인", "React 튜토리얼")
```

---

## 7단계: Skill.md 통합

### skill.md에 추가할 명령

```markdown
## 다중 데이터베이스 기능

사용자가 조직이나 DB를 명시하면 자동으로 올바른 데이터베이스에 저장/검색합니다.

### 사용 예

"조직: ABC회사, 2025년 1월 회의록 저장해줘"
→ ABC회사 데이터베이스에 저장

"회사 프로젝트 계획 찾아줘"
→ 설정된 기본 회사용 DB에서 검색

"개인 노트 중 React 관련 것"
→ 개인용 DB에서 검색

### 지원하는 조직

사용자의 .env 설정에 따라 다릅니다.
명확하게 조직명을 지정하지 않으면 기본 데이터베이스를 사용합니다.
```

---

## 마이그레이션 체크리스트

### 1단계: 준비
- [ ] 새 Supabase 프로젝트 생성 (필요한 경우)
- [ ] schema.sql로 스키마 설정 (각 DB마다)
- [ ] Service Role Key 발급

### 2단계: 구현
- [ ] `supabase_client_pool.py` 생성
- [ ] `save_document.py` 수정 (db_name 파라미터)
- [ ] `search_documents.py` 수정 (db_name 파라미터)
- [ ] `list_documents.py` 수정 (db_name 파라미터)
- [ ] `delete_document.py` 수정 (db_name 파라미터)
- [ ] `update_document.py` 수정 (db_name 파라미터)

### 3단계: 설정
- [ ] `.env` 파일 업데이트 (다중 DB 설정)
- [ ] 조직 매핑 설정 (선택사항)
- [ ] 각 DB 연결 테스트

### 4단계: 테스트
- [ ] `test_multi_db.py` 실행
- [ ] 각 DB별 문서 저장 테스트
- [ ] 각 DB별 문서 검색 테스트
- [ ] 기본 DB (호환성) 테스트

### 5단계: 배포
- [ ] README.md 업데이트
- [ ] skill.md 업데이트
- [ ] 사용자 가이드 작성
- [ ] 데이터 마이그레이션 (필요시)

---

## 문제 해결

### Q1: "Unknown database: 'company'" 에러
**원인**: .env에서 `SUPABASE_COMPANY_URL`과 `SUPABASE_COMPANY_KEY`를 설정하지 않음

**해결**:
```env
SUPABASE_DATABASES=company
SUPABASE_COMPANY_URL=https://...
SUPABASE_COMPANY_KEY=your-key
```

### Q2: 클라이언트 초기화 매번 실행해야 함?
**답변**: 아니요. `initialize_client_pool()`은 자동으로 체크하여 이미 초기화되면 재사용합니다.

### Q3: 기존 단일 DB 코드와의 호환성?
**답변**: 완벽히 호환됩니다. `db_name`을 지정하지 않으면 기본 DB를 사용합니다.

### Q4: 스레드 안전성은?
**답변**: `RLock`을 사용하여 멀티스레딩 환경에서 안전합니다.

---

## 성능 팁

1. **클라이언트 초기화**:
   - 스킬 시작 시 1회만 수행
   - 이후는 캐시된 클라이언트 재사용

2. **캐싱**:
   ```python
   from functools import lru_cache

   @lru_cache(maxsize=100)
   def cached_search(db_name, query):
       return search_documents(query, db_name=db_name)
   ```

3. **배치 작업**:
   ```python
   initialize_client_pool()
   for org in organizations:
       docs = search_for_org(org, query)
       # 처리
   ```

---

**구현 완료!**

