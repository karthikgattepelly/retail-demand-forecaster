@echo off
title Retail Demand Forecasting & Stockout Risk Application
echo ===============================================================================
echo Starting Retail Demand Forecaster & Stockout Risk Analyzer
echo ===============================================================================
echo.

set SDC_ROOT=%~dp0
cd /d "%SDC_ROOT%"

echo Starting FastAPI backend and vanilla-JavaScript frontend on http://localhost:8000 ...
start "Retail Forecaster (FastAPI + UI)" cmd /k "cd /d \"%SDC_ROOT%backend\" && python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

echo.
echo Application started!
echo Frontend UI : http://localhost:8000
echo Backend API : http://localhost:8000/api/health
echo API Docs    : http://localhost:8000/docs
echo.
echo Press any key to exit this launcher window...
pause >nul
