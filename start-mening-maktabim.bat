@echo off
setlocal
title Mening Maktabim - Ishga Tushirish

set "PROJECT_ROOT=C:\Users\User\.gemini\antigravity\scratch\mening-maktabim"
set "BACKEND_DIR=%PROJECT_ROOT%\backend"
set "FRONTEND_DIR=%PROJECT_ROOT%\frontend"

echo ====================================================================
echo   MENING MAKTABIM - Smart School OS ishga tushirilmoqda...
echo ====================================================================
echo.

if not exist "%BACKEND_DIR%\.venv\Scripts\python.exe" goto :NO_VENV

echo [0/3] Baza ulanishi va boshlang'ich ma'lumotlar tekshirilmoqda...
pushd "%BACKEND_DIR%"
"%BACKEND_DIR%\.venv\Scripts\python.exe" seed.py
popd

:START_SERVERS
echo [1/3] Backend serveri ishga tushirilmoqda - http://127.0.0.1:8000
start "Mening Maktabim Backend" /D "%BACKEND_DIR%" cmd /k .venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000

timeout /t 3 /nobreak >nul

echo [2/3] Frontend serveri ishga tushirilmoqda - http://localhost:3000
start "Mening Maktabim Frontend" /D "%FRONTEND_DIR%" cmd /k npm.cmd run dev

timeout /t 5 /nobreak >nul

echo [3/3] Brauzerda ochilmoqda: http://localhost:3000
start "" "http://localhost:3000"

echo.
echo Tayyor! Backend 8000 va Frontend 3000 alohida oynalarda ishga tushdi.
echo Brauzerda http://localhost:3000 manzilini oching.
echo.
pause
goto :EOF

:NO_VENV
echo [XATO] Backend virtual muhiti topilmadi: %BACKEND_DIR%\.venv
pause
exit /b 1
