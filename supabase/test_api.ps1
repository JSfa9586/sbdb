# SBDB API 테스트 스크립트

$apiKey = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo"

$body = @{
    query = "연봉 인상"
    limit = 3
} | ConvertTo-Json

$headers = @{
    "Authorization" = "Bearer $apiKey"
    "Content-Type" = "application/json"
}

Write-Host "🔍 SBDB API 테스트 중..." -ForegroundColor Cyan
Write-Host "검색어: 연봉 인상" -ForegroundColor Yellow
Write-Host ""

try {
    $response = Invoke-RestMethod -Method Post `
        -Uri "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" `
        -Headers $headers `
        -Body $body

    Write-Host "✅ API 연결 성공!" -ForegroundColor Green
    Write-Host ""
    Write-Host "📊 결과:" -ForegroundColor Cyan
    Write-Host "  - 검색어: $($response.query)" -ForegroundColor White
    Write-Host "  - 문서 개수: $($response.count)" -ForegroundColor White
    Write-Host ""

    if ($response.count -gt 0) {
        Write-Host "📄 찾은 문서:" -ForegroundColor Cyan
        foreach ($doc in $response.results) {
            Write-Host "  - $($doc.title)" -ForegroundColor White
            Write-Host "    유사도: $([math]::Round($doc.similarity * 100, 1))%" -ForegroundColor Gray
        }
    }

    Write-Host ""
    Write-Host "🎉 테스트 완료! Claude 웹에서 사용 가능합니다." -ForegroundColor Green
} catch {
    Write-Host "❌ API 오류 발생:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
}
