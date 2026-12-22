@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1 || (echo Install Python 3.12 with the Windows Python launcher. & goto fail)
where npm >nul 2>&1 || (echo Install Node.js 22.14 or newer with npm. & goto fail)
cd backend
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv || goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements.lock || goto fail
if not exist .env (
  .venv\Scripts\python.exe scripts\setup_local.py || goto fail
)
findstr /I /C:"ENVIRONMENT=production" /C:"ENVIRONMENT='production'" .env >nul && (echo This launcher is for a local demo only. & goto fail)
cd ..\frontend
call npm ci || goto fail
cd ..\backend
echo For My Legal Knowledge, register a Senior Lawyer and open Dashboard.
start "Nyaya Veda API" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
cd ..\frontend
call npm run dev -- --host 127.0.0.1 --strictPort
exit /b %errorlevel%
:fail
echo Setup stopped. Review the message above.
pause
exit /b 1
