@echo off
title NYAYA VEDA AI - Isolated Local Demo Launcher
echo Starting NYAYA VEDA AI isolated LOCAL DEMO (SQLite only - NEVER touches Neon)...
echo.
start "NYAYA-DEMO-BACKEND" cmd /k "cd /d "%~dp0..\backend" && .venv\Scripts\python.exe scripts\demo_server.py"
timeout /t 3 /nobreak >nul
start "NYAYA-DEMO-FRONTEND" cmd /k "cd /d "%~dp0..\frontend" && npm run dev -- --host 127.0.0.1 --port 5173 --strictPort"
echo.
echo Demo Backend : http://127.0.0.1:8000 (SQLite: demo_data\nyaya_demo.db)
echo Demo Frontend: http://127.0.0.1:5173
echo.
echo Close this window or run STOP_DEMO_WINDOWS.cmd to stop only the demo servers.
