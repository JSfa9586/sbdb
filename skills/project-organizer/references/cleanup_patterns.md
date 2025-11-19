# Cleanup Patterns Reference

사용하지 않는 파일을 식별하기 위한 포괄적인 패턴 가이드입니다.

## 1. Temporary Files (임시 파일)

### 패턴
- `*.tmp` - 임시 파일
- `*.bak` - 백업 파일
- `*.swp`, `*.swo` - Vim 스왑 파일
- `*~` - 에디터 백업 파일
- `*.orig` - Merge conflict 원본
- `*.rej` - Patch reject 파일
- `*.diff`, `*.patch` - Diff/Patch 파일

### 판단 기준
- **안전하게 삭제 가능**: 대부분의 경우 안전하게 삭제할 수 있음
- **예외**: 의도적으로 보관 중인 백업이 있을 수 있으므로 사용자 확인 필요

### 예시
```
temp_data.tmp
config.bak
file.swp
README.md~
style.css.orig
```

---

## 2. Build Artifacts (빌드 산출물)

### 패턴
- `*.pyc`, `*.pyo`, `*.pyd` - Python 컴파일 파일
- `__pycache__/` - Python 캐시 디렉토리
- `node_modules/` - Node.js 의존성
- `dist/`, `build/`, `out/` - 빌드 출력 디렉토리
- `.next/` - Next.js 빌드 캐시
- `*.egg-info/` - Python 패키지 메타데이터
- `.pytest_cache/`, `.tox/` - 테스트 캐시
- `target/` - Java/Rust 빌드 출력
- `bin/`, `obj/` - C#/.NET 빌드 출력
- `*.class` - Java 컴파일 파일
- `*.o`, `*.so`, `*.dylib`, `*.dll` - 컴파일된 라이브러리

### 판단 기준
- **안전하게 삭제 가능**: 소스코드에서 재생성 가능
- **예외**: 배포 전용 빌드는 보관 필요할 수 있음

### 주의사항
- `node_modules/`는 매우 크므로 삭제 전 디스크 공간 확인
- 빌드 산출물 삭제 후 `npm install`, `pip install` 등으로 재설치 필요

---

## 3. IDE Files (IDE 관련 파일)

### 패턴
- `.DS_Store` - macOS Finder 메타데이터
- `Thumbs.db` - Windows 썸네일 캐시
- `desktop.ini` - Windows 폴더 설정
- `.vscode/` - VS Code 설정 (선택적)
- `.idea/` - JetBrains IDE 설정 (선택적)
- `*.sublime-project`, `*.sublime-workspace` - Sublime Text

### 판단 기준
- **안전하게 삭제 가능**:
  - `.DS_Store`, `Thumbs.db`, `desktop.ini`는 항상 삭제 가능
- **주의 필요**:
  - `.vscode/`, `.idea/`는 팀 공유 설정이 있을 수 있으므로 확인 필요
  - `.vscode/settings.json`, `.vscode/launch.json` 등은 보관 권장

### 권장 사항
- 개인 설정은 삭제하고 `.gitignore`에 추가
- 팀 공유 설정은 보관하고 버전 관리

---

## 4. Log Files (로그 파일)

### 패턴
- `*.log` - 일반 로그 파일
- `*.log.*` - 로테이션된 로그 (예: `app.log.1`)
- `logs/` - 로그 디렉토리
- `npm-debug.log`, `yarn-error.log` - 패키지 매니저 에러 로그
- `.eslintcache` - ESLint 캐시
- `coverage/` - 테스트 커버리지 리포트

### 판단 기준
- **안전하게 삭제 가능**: 개발 중 생성된 로그는 대부분 삭제 가능
- **예외**:
  - 프로덕션 에러 로그는 분석 완료 전까지 보관
  - 오래된 로그 (30일 이상)는 아카이브 후 삭제

### 권장 사항
- 로그 파일은 `.gitignore`에 추가하여 버전 관리에서 제외
- 중요한 에러 로그는 `archive/logs/YYYY-MM-DD/`로 이동

---

## 5. Duplicate Files (중복 파일)

### 패턴
- `*.copy` - 복사본
- `*.old` - 이전 버전
- `*.backup` - 백업
- `*_old.*` - 이전 버전 (언더스코어)
- `*_backup.*` - 백업 (언더스코어)
- `* - Copy.*` - Windows 복사본
- `* (2).*`, `* (3).*` - Windows 중복 파일

### 판단 기준
- **삭제 전 확인 필요**:
  - 파일 내용을 비교하여 원본과 동일한지 확인
  - 수정 날짜를 확인하여 최신 버전 식별
- **아카이브 권장**:
  - 즉시 삭제하지 말고 `archive/YYYY-MM-DD/`로 이동
  - Git 히스토리에 있다면 안전하게 삭제 가능

### 예시
```
script.old.py
config.backup.json
data_old.csv
Report - Copy.docx
Image (2).png
```

---

## 6. Test Files (테스트 관련)

### 패턴
- `*.test.js`, `*.spec.js` - JavaScript 테스트
- `*_test.py`, `test_*.py` - Python 테스트
- `*.test.ts`, `*.spec.ts` - TypeScript 테스트

### 판단 기준
- **절대 삭제 금지**: 테스트 파일은 코드 품질 유지에 필수
- **예외**: 더 이상 사용하지 않는 기능의 테스트는 아카이브 가능

### 권장 사항
- 테스트 파일은 `tests/` 또는 `__tests__/` 디렉토리로 정리
- 삭제 대신 업데이트 권장

---

## 7. Documentation (문서)

### 패턴
- `*.md` - Markdown 문서
- `*.txt` - 텍스트 파일
- `*.pdf`, `*.doc`, `*.docx` - 문서 파일

### 판단 기준
- **보관 권장**: 대부분의 문서는 보관
- **삭제 가능**:
  - `README.old.md`, `TODO.old.txt` 등 명시적으로 구버전
  - 빈 파일이거나 의미 없는 내용

### 권장 사항
- 구버전 문서는 `archive/docs/`로 이동
- 활성 문서는 `docs/` 디렉토리에 정리

---

## 8. Package Manager Files (패키지 매니저)

### 패턴
- `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml` - JavaScript 락 파일
- `Pipfile.lock`, `poetry.lock` - Python 락 파일
- `Gemfile.lock` - Ruby 락 파일
- `Cargo.lock` - Rust 락 파일

### 판단 기준
- **절대 삭제 금지**: 정확한 의존성 재현을 위해 필수
- **예외**: `.old`, `.backup` 접미사가 있는 백업 버전은 삭제 가능

---

## 9. Environment Files (환경 설정)

### 패턴
- `.env` - 환경 변수
- `.env.local`, `.env.development`, `.env.production` - 환경별 설정
- `.env.example` - 환경 변수 예시 (보관)

### 판단 기준
- **절대 삭제 금지**: `.env` 파일은 중요한 설정 포함
- **보안 주의**: 민감한 정보 포함 여부 확인
- **예외**: `.env.old`, `.env.backup` 등 명시적 백업은 확인 후 삭제

### 권장 사항
- `.env`는 `.gitignore`에 추가하여 버전 관리에서 제외
- `.env.example`은 버전 관리에 포함하여 팀원들과 공유

---

## 10. Media Files (미디어 파일)

### 패턴
- `*.png`, `*.jpg`, `*.jpeg`, `*.gif` - 이미지
- `*.mp4`, `*.avi`, `*.mov` - 비디오
- `*.mp3`, `*.wav` - 오디오

### 판단 기준
- **보관 권장**: 프로젝트에 사용되는 미디어는 보관
- **삭제 가능**:
  - 썸네일 캐시
  - 테스트용 임시 이미지
  - 중복된 파일

### 주의사항
- 미디어 파일은 용량이 크므로 Git LFS 사용 검토
- 사용하지 않는 고해상도 원본은 외부 스토리지로 이동

---

## 삭제 전 체크리스트

### 1. 안전성 확인
- [ ] Git 커밋이 최신 상태인가?
- [ ] 삭제할 파일이 Git 히스토리에 있는가?
- [ ] 팀원들에게 삭제 계획을 공유했는가?

### 2. 백업 확인
- [ ] 중요한 파일은 아카이브로 이동했는가?
- [ ] 삭제 전 프로젝트 전체를 백업했는가?

### 3. 테스트
- [ ] 파일 삭제 후 빌드가 성공하는가?
- [ ] 파일 삭제 후 테스트가 통과하는가?
- [ ] 애플리케이션이 정상 작동하는가?

---

## 자동화 도구 사용 시 주의사항

### find_unused_files.py 사용 시
1. 항상 `--dry-run` 모드로 먼저 실행하여 삭제 대상 확인
2. 카테고리별로 검토하여 필요한 파일이 포함되지 않았는지 확인
3. 삭제 전 사용자 확인 단계를 거치기

### 권장 워크플로우
```bash
# 1. Dry-run으로 검토
python find_unused_files.py <project-path> --dry-run

# 2. 특정 카테고리만 실행
python find_unused_files.py <project-path> --category temporary --dry-run

# 3. 확인 후 실행
python find_unused_files.py <project-path> --category temporary

# 4. 결과 저장
python find_unused_files.py <project-path> --output cleanup_report.json
```

---

## 추가 패턴 (프로젝트별 커스터마이징)

프로젝트 유형에 따라 추가해야 할 패턴:

### 웹 개발
- `*.map` - Source map (프로덕션에서는 불필요)
- `bundle.js.gz` - 압축된 번들

### 데이터 과학
- `*.ipynb_checkpoints/` - Jupyter 체크포인트
- `*.h5` - 임시 모델 파일

### 모바일 개발
- `*.apk`, `*.ipa` - 개발 빌드 (배포 버전 제외)
- `Pods/` - CocoaPods 의존성

### 게임 개발
- `*.cache` - 에셋 캐시
- `Library/` - Unity 라이브러리

---

## 참고 자료

- [GitHub .gitignore templates](https://github.com/github/gitignore)
- [CleanCode 원칙](https://www.cleancode.com/)
- 프로젝트별 빌드 도구 문서
