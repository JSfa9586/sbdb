# SBDB API 테스트 스크립트 - 다양한 검색어

$apiKey = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo"

$headers = @{
    "Authorization" = "Bearer $apiKey"
    "Content-Type" = "application/json"
}

$queries = @(
    @{ text = "2025"; threshold = 0.3 },
    @{ text = "meeting"; threshold = 0.3 },
    @{ text = "council"; threshold = 0.3 }
)

foreach ($q in $queries) {
    $body = @{
        query = $q.text
        limit = 3
        match_threshold = $q.threshold
    } | ConvertTo-Json

    Write-Host "`n========================================" -ForegroundColor Cyan
    Write-Host "Search: '$($q.text)' (threshold: $($q.threshold))" -ForegroundColor Yellow
    Write-Host "========================================" -ForegroundColor Cyan

    try {
        $response = Invoke-RestMethod -Method Post `
            -Uri "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" `
            -Headers $headers `
            -Body $body

        Write-Host "Count: $($response.count)" -ForegroundColor White

        if ($response.count -gt 0) {
            foreach ($doc in $response.results) {
                Write-Host "  - $($doc.title)" -ForegroundColor Green
                Write-Host "    Similarity: $([math]::Round($doc.similarity * 100, 1))%" -ForegroundColor Gray
            }
        } else {
            Write-Host "  No results found" -ForegroundColor Red
        }
    } catch {
        Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
    }
}

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "Test Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
