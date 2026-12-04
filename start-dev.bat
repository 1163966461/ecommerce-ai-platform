@echo off
setlocal
rem =====================================================
rem  Ecommerce AI Platform - Start Backend + Frontend
rem  Backend : FastAPI  http://localhost:8000  (/docs)
rem  Frontend: Vite     http://localhost:3000
rem  Close the service window to stop that service.
rem =====================================================

rem Warn if ports are already in use
for %%p in (8000 3000) do (
  netstat -ano | findstr "LISTENING" | findstr ":%%p " >nul 2>&1
  if not errorlevel 1 (
    echo [WARN] Port %%p is already in use - service may already be running.
  )
)

cd /d "%~dp0"

echo [1/2] Starting backend FastAPI on :8000 ...
start "ecom-backend" cmd /k "cd /d %~dp0backend && python -m uvicorn app.main:app --reload --port 8000"

echo [2/2] Starting frontend Vite on :3000 ...
start "ecom-frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo Both services started in separate windows:
echo   API docs : http://localhost:8000/docs
echo   Frontend : http://localhost:3000
echo.
echo Close the corresponding window to stop a service.
pause