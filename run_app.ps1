# Retail Demand Forecasting & Stockout Risk Analyzer Launcher
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host " Retail Demand Forecaster & Stockout Risk Analyzer" -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan

Write-Host "`nStarting FastAPI backend and vanilla-JavaScript frontend on http://localhost:8000..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\backend'; python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "`nApplication launched successfully!" -ForegroundColor Green
Write-Host "Frontend URL : http://localhost:8000" -ForegroundColor White
Write-Host "Backend API  : http://localhost:8000/api/health" -ForegroundColor White
Write-Host "Swagger Docs : http://localhost:8000/docs`n" -ForegroundColor White
