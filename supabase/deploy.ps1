# SBDB Edge Function 배포 스크립트
# PowerShell에서 실행: .\deploy.ps1

Write-Host "🚀 SBDB Edge Function 배포 시작..." -ForegroundColor Green

# 1. Supabase CLI 확인
Write-Host "`n1️⃣ Supabase CLI 확인 중..." -ForegroundColor Cyan
$supabaseCli = Get-Command supabase -ErrorAction SilentlyContinue
if (-not $supabaseCli) {
    Write-Host "❌ Supabase CLI가 설치되지 않았습니다." -ForegroundColor Red
    Write-Host "설치 방법: npm install -g supabase" -ForegroundColor Yellow
    exit 1
}
Write-Host "✅ Supabase CLI 설치됨" -ForegroundColor Green

# 2. 프로젝트 디렉토리 확인
Write-Host "`n2️⃣ 프로젝트 디렉토리 확인 중..." -ForegroundColor Cyan
$currentDir = Get-Location
Write-Host "현재 디렉토리: $currentDir" -ForegroundColor Gray

if (-not (Test-Path "supabase\functions\search\index.ts")) {
    Write-Host "❌ Edge Function 파일을 찾을 수 없습니다." -ForegroundColor Red
    Write-Host "C:\Users\hjj\.claude\skills\sbdb 디렉토리에서 실행하세요." -ForegroundColor Yellow
    exit 1
}
Write-Host "✅ Edge Function 파일 확인됨" -ForegroundColor Green

# 3. 벡터 검색 함수 생성 안내
Write-Host "`n3️⃣ Supabase 벡터 검색 함수 생성" -ForegroundColor Cyan
Write-Host "다음 단계를 먼저 완료해야 합니다:" -ForegroundColor Yellow
Write-Host "  1) https://supabase.com/dashboard/project/uouhocnkzepzsqdzvunn/sql/new" -ForegroundColor White
Write-Host "  2) setup_vector_search.sql 파일 내용을 복사" -ForegroundColor White
Write-Host "  3) SQL Editor에 붙여넣고 Run 클릭" -ForegroundColor White
Write-Host ""
$confirm = Read-Host "벡터 검색 함수를 이미 생성했습니까? (Y/N)"
if ($confirm -ne "Y" -and $confirm -ne "y") {
    Write-Host "❌ 먼저 벡터 검색 함수를 생성하세요." -ForegroundColor Red
    exit 1
}

# 4. Edge Function 배포
Write-Host "`n4️⃣ Edge Function 배포 중..." -ForegroundColor Cyan
Write-Host "명령어: supabase functions deploy search --project-ref uouhocnkzepzsqdzvunn" -ForegroundColor Gray

try {
    supabase functions deploy search --project-ref uouhocnkzepzsqdzvunn
    Write-Host "✅ Edge Function 배포 완료!" -ForegroundColor Green
} catch {
    Write-Host "❌ 배포 실패: $_" -ForegroundColor Red
    exit 1
}

# 5. 환경 변수 설정 안내
Write-Host "`n5️⃣ 환경 변수 설정" -ForegroundColor Cyan
Write-Host "OpenAI API 키를 설정해야 합니다:" -ForegroundColor Yellow
Write-Host ""
Write-Host "다음 명령어를 실행하세요:" -ForegroundColor White
Write-Host "supabase secrets set OPENAI_API_KEY=YOUR_KEY --project-ref uouhocnkzepzsqdzvunn" -ForegroundColor Gray
Write-Host ""
$setSecret = Read-Host "지금 OpenAI API 키를 설정하시겠습니까? (Y/N)"
if ($setSecret -eq "Y" -or $setSecret -eq "y") {
    $apiKey = Read-Host "OpenAI API 키를 입력하세요"
    if ($apiKey) {
        supabase secrets set OPENAI_API_KEY=$apiKey --project-ref uouhocnkzepzsqdzvunn
        Write-Host "✅ API 키 설정 완료!" -ForegroundColor Green
    }
}

# 6. 완료 메시지
Write-Host "`n🎉 배포 완료!" -ForegroundColor Green
Write-Host ""
Write-Host "Edge Function URL:" -ForegroundColor Cyan
Write-Host "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" -ForegroundColor White
Write-Host ""
Write-Host "테스트 방법:" -ForegroundColor Cyan
Write-Host '$body = @{ query = "연봉 인상"; limit = 5 } | ConvertTo-Json' -ForegroundColor Gray
Write-Host 'Invoke-RestMethod -Method Post -Uri "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" -Body $body -ContentType "application/json"' -ForegroundColor Gray
Write-Host ""
Write-Host "Claude 웹에서 사용:" -ForegroundColor Cyan
Write-Host "이 API로 노사협의회 회의록 검색해줘: https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" -ForegroundColor White
