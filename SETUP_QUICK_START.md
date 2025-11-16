# 다중 Supabase DB 설정 - 빠른 시작 가이드

**시간**: 5분 (기본 설정)
**전제조건**: Python 3.8+, pip

---

## 방법 1: 기본만 사용 (기존 사용자 - 변경 없음)

### 1단계: 확인

```bash
# 현재 설정 확인
cat config/.env | grep SUPABASE
```

**출력 예**:
```
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-key
```

**완료!** 변경할 것이 없습니다.

---

## 방법 2: 개인용 + 회사용 DB 추가

### 1단계: Pydantic 설치

```bash
pip install pydantic pydantic-settings
```

### 2단계: .env 파일 수정

**현재 상태**:
```env
SUPABASE_URL=https://company.supabase.co
SUPABASE_KEY=company-key
```

**수정**:
```env
# 기본 (회사용)
SUPABASE_URL=https://company.supabase.co
SUPABASE_KEY=company-key

# 추가 DB
SUPABASE_DATABASES=personal
SUPABASE_PERSONAL_URL=https://personal.supabase.co
SUPABASE_PERSONAL_KEY=personal-key
```

### 3단계: 검증

```bash
python -m config.settings
```

**성공 시**:
```
설정 로드 성공!
활성 DB: ['default', 'personal']
기본 DB: DatabaseConfig(name=default, type=default, ...)
```

### 4단계: 사용

**Python에서**:
```python
from config.settings import get_settings

settings = get_settings()

# 회사 DB (기본)
company_db = settings.get_database("default")

# 개인 DB
personal_db = settings.get_database("personal")
```

**CLI에서**:
```bash
# 회사 DB (기본)
python scripts/save_document.py --content "회의록"

# 개인 DB
python scripts/save_document.py --content "노트" --db-name personal
```

---

## 방법 3: 조직별 자동 라우팅 추가

### 1단계: 조직 매핑 추가

**.env에 추가**:
```env
ORG_MAPPING=ABC회사:default,개인:personal
```

### 2단계: 조직명으로 DB 조회

```python
from config.settings import get_settings

settings = get_settings()

# 조직별 DB 자동 선택
abc_db = settings.get_database_for_org("ABC회사")
personal_db = settings.get_database_for_org("개인")
```

### 3단계: 스킬에서 활용

```python
# 사용자 메시지에서 조직명 추출
org_name = extract_org_from_message("ABC회사 2025년 회의록")

# 해당 조직의 DB에 저장
db = settings.get_database_for_org(org_name)
save_document(content, db_name=db.name if db else None)
```

---

## 완전한 예시 설정 파일

### 파일: config/.env

```env
# ============================================
# Supabase 설정
# ============================================
SUPABASE_URL=https://company.supabase.co
SUPABASE_KEY=eyJhbGc... (회사 Service Role Key)

# 추가 DB (선택)
SUPABASE_DATABASES=personal
SUPABASE_PERSONAL_URL=https://personal.supabase.co
SUPABASE_PERSONAL_KEY=eyJhbGc... (개인 Service Role Key)

# ============================================
# 조직 매핑 (선택)
# ============================================
ORG_MAPPING=ABC회사:default,개인:personal

# ============================================
# 임베딩 설정
# ============================================
EMBEDDING_TYPE=openai
OPENAI_API_KEY=sk-... (OpenAI API Key)
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
AUTO_DETECT_LANGUAGE=true

# ============================================
# 검색 설정
# ============================================
SEARCH_LIMIT=10
KEYWORD_WEIGHT=0.3
VECTOR_WEIGHT=0.7

# ============================================
# 로깅
# ============================================
LOG_LEVEL=INFO
```

---

## 테스트 명령어

```bash
# 1. 설정 검증
python -m config.settings

# 2. DB 연결 테스트
python scripts/supabase_client.py --test all

# 3. DB 목록 확인
python scripts/supabase_client.py --list

# 4. 자격증명 검증 (Service Key 확인)
python scripts/supabase_client.py --check-creds

# 5. 문서 저장 테스트
python scripts/save_document.py --content "테스트" --title "테스트"
python scripts/save_document.py --content "테스트" --title "테스트" --db-name personal

# 6. 문서 검색 테스트
python scripts/search_documents.py "테스트"
python scripts/search_documents.py "테스트" --db-name personal

# 7. 전체 테스트 실행
pytest tests/test_settings.py -v
```

---

## 흔한 실수와 해결

| 오류 | 원인 | 해결 |
|------|------|------|
| `ValidationError: URL format invalid` | Supabase URL 형식 잘못 | `.supabase.co`로 끝나야 함 |
| `Unknown database: 'personal'` | SUPABASE_PERSONAL_KEY 누락 | 두 개의 KEY 환경변수 모두 필수 |
| `Failed to connect to Supabase` | Anon Key 사용 | Service Role Key 사용 (100자 이상) |
| `No module named 'config'` | 경로 문제 | scripts 디렉토리에서 실행하거나 절대경로 사용 |

---

## 파일 생성 확인

```bash
# 필수 파일 확인
ls -la config/settings.py              # ✅ 필수
ls -la config/.env.example.multi-db    # ℹ️ 참고용
ls -la tests/test_settings.py          # ℹ️ 테스트용

# 문서 확인
ls -la MULTI_DB_CONFIGURATION_DESIGN.md    # 📚 설계 문서
ls -la CONFIG_OPTIONS_SUMMARY.md           # 📚 옵션 비교
ls -la INTEGRATION_GUIDE.md                # 📚 통합 가이드
ls -la SETUP_QUICK_START.md                # 이 문서
```

---

## 다음 단계

### 즉시 (선택사항)
- [ ] Pydantic 설치
- [ ] .env 파일 업데이트 (필요한 경우)
- [ ] 설정 검증

### 나중에 (기능 추가)
- [ ] 조직 매핑 설정
- [ ] 자동 조직 감지 스크립트 작성
- [ ] 권한 관리 추가

### 문서
- [ ] 팀원에게 공지
- [ ] 사용 예시 공유
- [ ] 구성원별 .env 템플릿 제공

---

## 도움말

### 더 자세한 정보

```bash
# 설정 문서
cat MULTI_DB_CONFIGURATION_DESIGN.md

# 옵션 비교
cat CONFIG_OPTIONS_SUMMARY.md

# 기존 코드 통합
cat INTEGRATION_GUIDE.md
```

### 문제 해결

```bash
# 설정 검증
python -c "from config.settings import get_settings; print(get_settings())"

# 환경변수 확인
echo $SUPABASE_URL
echo $SUPABASE_DATABASES

# 로그 레벨 증가
LOG_LEVEL=DEBUG python scripts/save_document.py ...
```

---

## 요약

| 단계 | 시간 | 필수 |
|------|------|------|
| Pydantic 설치 | 1분 | ✅ |
| .env 파일 수정 | 2분 | ❌ (선택) |
| 설정 검증 | 1분 | ✅ |
| **총계** | **5분** | |

**준비 완료!** 이제 여러 Supabase DB를 사용할 수 있습니다.
