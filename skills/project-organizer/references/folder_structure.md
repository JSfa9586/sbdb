# Folder Structure Reference

프로젝트 유형별 표준 폴더 구조 가이드입니다.

---

## 범용 프로젝트 구조

대부분의 프로젝트에 적용할 수 있는 기본 구조입니다.

```
project/
├── src/              # 소스 코드
├── lib/              # 라이브러리 및 유틸리티
├── app/              # 애플리케이션 코드
├── public/           # 퍼블릭 애셋
├── docs/             # 문서
├── scripts/          # 유틸리티 스크립트
├── tests/            # 테스트 파일
├── archive/          # 구버전/미사용 파일 보관
│   ├── YYYY-MM-DD/   # 날짜별 스냅샷
│   └── backup/       # 일반 백업
├── temp/             # 임시 작업 (gitignored)
├── .github/          # GitHub Actions 등
├── .vscode/          # VS Code 설정 (선택)
├── node_modules/     # 의존성 (gitignored)
├── package.json      # 프로젝트 메타데이터
├── .gitignore        # Git 제외 패턴
└── README.md         # 프로젝트 문서
```

### 폴더 설명

- **src/**: 핵심 소스 코드. 애플리케이션 로직이 위치
- **lib/**: 재사용 가능한 라이브러리, 유틸리티 함수
- **app/**: 애플리케이션별 코드 (Next.js, Rails 등)
- **public/**: 정적 애셋 (이미지, 폰트, 파비콘 등)
- **docs/**: 기술 문서, API 문서, 가이드
- **scripts/**: 빌드, 배포, 유지보수 스크립트
- **tests/**: 단위 테스트, 통합 테스트
- **archive/**: 삭제하기 애매한 파일 보관 (나중에 참조 가능)
- **temp/**: 임시 작업 공간 (절대 커밋하지 않음)

---

## 1. Web Application (Next.js/React)

```
nextjs-project/
├── app/                    # Next.js 14 App Router
│   ├── (routes)/           # Route groups
│   ├── api/                # API routes
│   ├── layout.tsx          # Root layout
│   └── page.tsx            # Home page
├── components/             # React 컴포넌트
│   ├── ui/                 # UI 컴포넌트 (shadcn/ui 등)
│   ├── forms/              # 폼 컴포넌트
│   └── layouts/            # 레이아웃 컴포넌트
├── lib/                    # 유틸리티 함수
│   ├── api/                # API 클라이언트
│   ├── utils/              # 헬퍼 함수
│   └── hooks/              # 커스텀 React Hooks
├── public/                 # 정적 파일
│   ├── images/
│   ├── fonts/
│   └── favicon.ico
├── styles/                 # 스타일 파일
│   ├── globals.css
│   └── themes/
├── types/                  # TypeScript 타입 정의
├── tests/                  # 테스트
│   ├── unit/
│   ├── integration/
│   └── e2e/
├── .next/                  # 빌드 출력 (gitignored)
├── node_modules/           # 의존성 (gitignored)
├── package.json
├── tsconfig.json
├── next.config.js
└── README.md
```

### 권장 사항
- 컴포넌트는 기능별로 그룹화 (`components/auth/`, `components/dashboard/`)
- API 관련 코드는 `lib/api/`에 집중
- 환경 변수는 `.env.local` 사용 (gitignored)

---

## 2. Backend API (Node.js/Express)

```
backend-api/
├── src/
│   ├── controllers/        # 요청 핸들러
│   ├── models/             # 데이터 모델
│   ├── routes/             # 라우트 정의
│   ├── middlewares/        # 미들웨어
│   ├── services/           # 비즈니스 로직
│   ├── utils/              # 유틸리티
│   ├── config/             # 설정 파일
│   └── app.js              # Express 앱
├── tests/
│   ├── unit/
│   ├── integration/
│   └── fixtures/           # 테스트 데이터
├── scripts/
│   ├── seed.js             # DB 시드
│   └── migrate.js          # 마이그레이션
├── docs/
│   ├── api/                # API 문서
│   └── deployment/         # 배포 가이드
├── logs/                   # 로그 (gitignored)
├── .env.example            # 환경 변수 예시
├── package.json
└── README.md
```

### 권장 사항
- MVC 패턴 유지: Model-View-Controller 분리
- 비즈니스 로직은 `services/`에 작성
- 데이터베이스 마이그레이션은 `scripts/`에 관리

---

## 3. Python/Data Science

```
data-science-project/
├── data/                   # 데이터 파일
│   ├── raw/                # 원본 데이터
│   ├── processed/          # 전처리된 데이터
│   └── external/           # 외부 데이터
├── notebooks/              # Jupyter 노트북
│   ├── exploration/        # 탐색적 분석
│   ├── modeling/           # 모델링
│   └── visualization/      # 시각화
├── src/                    # 소스 코드
│   ├── data/               # 데이터 처리
│   ├── features/           # 특성 엔지니어링
│   ├── models/             # 모델 정의
│   └── visualization/      # 시각화 함수
├── models/                 # 저장된 모델 (gitignored)
├── reports/                # 분석 리포트
│   ├── figures/            # 그래프/차트
│   └── presentations/      # 프레젠테이션
├── tests/
├── requirements.txt        # Python 의존성
├── setup.py                # 패키지 설정
└── README.md
```

### 권장 사항
- 원본 데이터는 절대 수정하지 않기
- 노트북은 탐색용, 프로덕션 코드는 `src/`에 작성
- 큰 데이터 파일은 Git LFS 또는 외부 스토리지 사용

---

## 4. Mobile App (React Native)

```
mobile-app/
├── src/
│   ├── components/         # React 컴포넌트
│   ├── screens/            # 화면
│   ├── navigation/         # 네비게이션 설정
│   ├── services/           # API, Storage 등
│   ├── hooks/              # 커스텀 훅
│   ├── utils/              # 유틸리티
│   └── styles/             # 스타일
├── assets/
│   ├── images/
│   ├── fonts/
│   └── animations/
├── android/                # Android 네이티브 코드
├── ios/                    # iOS 네이티브 코드
├── __tests__/              # 테스트
├── .expo/                  # Expo 설정 (gitignored)
├── package.json
└── README.md
```

### 권장 사항
- 플랫폼별 코드는 최소화
- 스타일은 재사용 가능하게 작성
- 애셋 최적화 (이미지 압축 등)

---

## 5. Monorepo (Multiple Projects)

```
monorepo/
├── packages/
│   ├── frontend/           # 프론트엔드 앱
│   │   ├── src/
│   │   └── package.json
│   ├── backend/            # 백엔드 API
│   │   ├── src/
│   │   └── package.json
│   ├── shared/             # 공유 코드
│   │   ├── types/
│   │   ├── utils/
│   │   └── package.json
│   └── mobile/             # 모바일 앱
│       ├── src/
│       └── package.json
├── docs/                   # 통합 문서
├── scripts/                # 빌드/배포 스크립트
├── .github/
│   └── workflows/          # CI/CD
├── package.json            # 루트 설정
├── pnpm-workspace.yaml     # Workspace 설정
└── README.md
```

### 권장 사항
- pnpm, yarn workspaces, Nx 사용
- 공유 코드는 `packages/shared/`에 집중
- 루트에 통합 스크립트 작성

---

## Archive 폴더 구조

구버전 파일을 체계적으로 관리하기 위한 아카이브 구조입니다.

```
archive/
├── 2024-01-15/             # 날짜별 스냅샷
│   ├── old-feature/
│   ├── deprecated-api/
│   └── notes.md            # 아카이브 사유 기록
├── 2024-02-20/
│   └── legacy-components/
├── backup/                 # 일반 백업
│   ├── configs/
│   └── data/
└── README.md               # 아카이브 인덱스
```

### 아카이브 규칙
1. **날짜 형식**: YYYY-MM-DD
2. **notes.md 포함**: 왜 아카이브했는지 기록
3. **정기 정리**: 1년 이상 된 아카이브는 삭제 검토
4. **Git 히스토리 확인**: Git에 있다면 아카이브 불필요

---

## .gitignore 권장 패턴

프로젝트 유형별로 .gitignore에 추가할 패턴입니다.

### 모든 프로젝트
```gitignore
# 의존성
node_modules/
venv/
env/
.venv/

# 빌드 출력
dist/
build/
out/
.next/

# 로그
*.log
logs/

# 환경 변수
.env
.env.local

# IDE
.vscode/
.idea/
*.swp
.DS_Store
Thumbs.db

# 임시 파일
temp/
tmp/
*.tmp
*.bak
```

### Python 추가
```gitignore
__pycache__/
*.pyc
*.pyo
.pytest_cache/
*.egg-info/
.ipynb_checkpoints/
```

### JavaScript 추가
```gitignore
npm-debug.log
yarn-error.log
.eslintcache
coverage/
```

---

## 폴더 마이그레이션 체크리스트

기존 프로젝트를 표준 구조로 마이그레이션할 때:

### 1. 준비 단계
- [ ] 현재 구조 문서화
- [ ] Git 커밋 생성 (백업용)
- [ ] 팀원들에게 공지

### 2. 마이그레이션 실행
- [ ] 표준 폴더 생성
- [ ] 파일 이동 (한 번에 하나씩)
- [ ] import 경로 수정
- [ ] 빌드/테스트 확인

### 3. 정리
- [ ] 빈 폴더 삭제
- [ ] .gitignore 업데이트
- [ ] README 업데이트
- [ ] 팀원들에게 완료 공지

---

## 자주 묻는 질문

### Q1: src/ vs lib/ 차이는?
- **src/**: 애플리케이션별 코드 (프로젝트 고유)
- **lib/**: 재사용 가능한 유틸리티 (프로젝트 독립적)

### Q2: components/ 폴더가 너무 커지면?
기능별 하위 폴더 생성:
```
components/
├── auth/
├── dashboard/
├── profile/
└── common/
```

### Q3: 테스트는 어디에?
- **Option 1**: 루트에 `tests/` 폴더 (권장)
- **Option 2**: 소스 파일 옆에 `*.test.js` (Jest 스타일)

### Q4: 설정 파일은?
- 루트에 배치: `package.json`, `tsconfig.json`, `.eslintrc` 등
- 복잡한 설정은 `config/` 폴더에 분리

---

## 참고 자료

- [Next.js Project Structure](https://nextjs.org/docs/app/getting-started/project-structure)
- [Flask Project Layout](https://flask.palletsprojects.com/en/2.3.x/tutorial/layout/)
- [Cookiecutter Data Science](https://drivendata.github.io/cookiecutter-data-science/)
- [Monorepo Guide](https://monorepo.tools/)
