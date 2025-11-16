# SBDB API 테스트 스크립트 (낮은 임계값)

$apiKey = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo"

$body = @{
    query = "노사협의회"
    limit = 5
    match_threshold = 0.1
} | ConvertTo-Json

$headers = @{
    "Authorization" = "Bearer $apiKey"
    "Content-Type" = "application/json"
}

Write-Host "🔍 SBDB API 테스트 중 (낮은 임계값)..." -ForegroundColor Cyan
Write-Host "검색어: 노사협의회" -ForegroundColor Yellow
Write-Host "임계값: 0.1 (매우 낮음)" -ForegroundColor Yellow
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
            Write-Host "    생성일: $($doc.created_at)" -ForegroundColor Gray
            Write-Host ""
        }
    } else {
        Write-Host "⚠️ 결과가 없습니다. 임베딩이나 데이터 문제일 수 있습니다." -ForegroundColor Yellow
    }

    Write-Host "🎉 테스트 완료!" -ForegroundColor Green
} catch {
    Write-Host "❌ API 오류 발생:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
}
