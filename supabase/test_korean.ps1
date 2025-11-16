# -*- coding: utf-8 -*-
# SBDB API 한글 검색 테스트

$apiKey = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InVvdWhvY25remVwenNxZHp2dW5uIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5MjgwNzQsImV4cCI6MjA3ODUwNDA3NH0.scc_50PfeKB6_JERab_beYwBQGKC-U0cf5XAxNzFaAo"

$headers = @{
    "Authorization" = "Bearer $apiKey"
    "Content-Type" = "application/json; charset=utf-8"
}

# UTF-8 인코딩 설정
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$PSDefaultParameterValues['*:Encoding'] = 'utf8'

$body = @{
    query = "salary increase"
    limit = 5
    match_threshold = 0.25
} | ConvertTo-Json -Depth 10

Write-Host "Testing SBDB API with lower threshold..." -ForegroundColor Cyan
Write-Host "Query: salary increase" -ForegroundColor Yellow
Write-Host "Threshold: 0.25" -ForegroundColor Yellow
Write-Host ""

try {
    $response = Invoke-RestMethod -Method Post `
        -Uri "https://uouhocnkzepzsqdzvunn.supabase.co/functions/v1/search" `
        -Headers $headers `
        -Body $body `
        -ContentType "application/json; charset=utf-8"

    Write-Host "SUCCESS! Found $($response.count) documents" -ForegroundColor Green
    Write-Host ""

    if ($response.count -gt 0) {
        Write-Host "Results:" -ForegroundColor Cyan
        foreach ($doc in $response.results) {
            $similarity = [math]::Round($doc.similarity * 100, 1)
            Write-Host "  [$similarity%] $($doc.title)" -ForegroundColor White
            Write-Host "    Created: $($doc.created_at)" -ForegroundColor Gray
        }
    }
} catch {
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
}
