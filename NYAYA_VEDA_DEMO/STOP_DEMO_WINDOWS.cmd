@echo off
title NYAYA VEDA AI - Stop Local Demo Servers
echo Stopping only NYAYA-DEMO-BACKEND and NYAYA-DEMO-FRONTEND windows...
taskkill /FI "WINDOWTITLE eq NYAYA-DEMO-BACKEND*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq NYAYA-DEMO-FRONTEND*" /T /F >nul 2>&1
echo Done. No unrelated processes were touched.
