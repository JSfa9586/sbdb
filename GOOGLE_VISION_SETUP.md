# Google Cloud Vision API OCR 설정 가이드

## ✅ 완료된 작업
- [x] Google Cloud Vision Python 패키지 설치 완료
- [x] OCR 스크립트 생성 완료 (`ocr_google_vision_to_sbdb.py`)

## 📋 남은 작업 (순서대로 진행)

### 1단계: Poppler 설치 (PDF 변환 도구)

**옵션 A: 수동 다운로드 (추천)**
1. https://github.com/oschwartz10612/poppler-windows/releases/ 접속
2. 최신 Release의 `Release-XX.XX.X-X.zip` 다운로드
3. 압축 해제 (예: `C:\Program Files\poppler-XX.XX.X`)
4. 시스템 환경변수 PATH에 `bin` 폴더 추가
   - `C:\Program Files\poppler-XX.XX.X\Library\bin`
   - Windows 검색 → "환경 변수" → "시스템 환경 변수 편집" → Path 편집

**옵션 B: Chocolatey 사용**
```bash
choco install poppler
```

**설치 확인**
```bash
pdftoppm -v
```

---

### 2단계: Google Cloud 프로젝트 설정

#### 2-1. Google Cloud Console 접속
https://console.cloud.google.com/

#### 2-2. 새 프로젝트 생성
1. 상단 프로젝트 선택 드롭다운 → "새 프로젝트"
2. 프로젝트 이름 입력 (예: "pdf-ocr-project")
3. "만들기" 클릭

#### 2-3. Vision API 활성화
1. https://console.cloud.google.com/apis/library/vision.googleapis.com 접속
2. "사용 설정" 클릭
3. 활성화 완료 대기 (~1분)

#### 2-4. 서비스 계정 생성 및 키 다운로드
1. https://console.cloud.google.com/iam-admin/serviceaccounts 접속
2. "서비스 계정 만들기" 클릭
3. 서비스 계정 이름 입력 (예: "pdf-ocr-service")
4. "만들기 및 계속하기" 클릭
5. 역할 선택: "Cloud Vision API 사용자" 또는 "소유자" 선택
6. "완료" 클릭
7. 생성된 서비스 계정 클릭
8. "키" 탭 → "키 추가" → "새 키 만들기"
9. 키 유형: JSON 선택
10. "만들기" 클릭
11. **JSON 키 파일 다운로드됨** → 안전한 곳에 저장
    - 예: `C:\AI\놀이터\google-vision-key.json`

---

### 3단계: OCR 스크립트 실행

```bash
cd C:\AI\놀이터
python ocr_google_vision_to_sbdb.py
```

스크립트가 JSON 키 파일 경로를 물어보면 입력:
```
C:\AI\놀이터\google-vision-key.json
```

---

## 💰 비용 정보

### 무료 할당량
- **월 1,000건 무료**
- 현재 처리할 파일: 20페이지 (6 + 14)
- **비용: 무료** ✅

### 유료 요금 (1,000건 초과 시)
- $1.50 per 1,000 units
- 1 unit = 1 이미지 (1 페이지)

---

## 🚨 문제 해결

### Poppler 오류
```
Unable to get page count. Is poppler installed and in PATH?
```
**해결**: 1단계 Poppler 설치 확인

### Google 인증 오류
```
google.auth.exceptions.DefaultCredentialsError
```
**해결**: JSON 키 파일 경로 확인

### API 비활성화 오류
```
API has not been used in project before or it is disabled
```
**해결**: 2-3단계 Vision API 활성화 확인

---

## 📞 문의사항

설정 중 문제가 발생하면:
1. 에러 메시지 전체 복사
2. 어느 단계에서 막혔는지 알려주세요

준비되면 다음 명령어로 실행:
```bash
python C:\AI\놀이터\ocr_google_vision_to_sbdb.py
```
