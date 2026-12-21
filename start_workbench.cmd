@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "WORKBENCH_PYTHON=.venv\Scripts\python.exe"
if not exist "%WORKBENCH_PYTHON%" (
    echo Python environment missing: %WORKBENCH_PYTHON%
    pause
    exit /b 1
)

if /i "%~1"=="bot" goto bot_only
if /i "%~1"=="staff" goto staff_only
if /i "%~1"=="admin" goto admin_only
if not "%~1"=="" exit /b 2

call :bot
call :staff
call :admin
exit /b

:bot_only
call :bot
exit /b
:staff_only
call :staff
exit /b
:admin_only
call :admin
exit /b

:bot
start "QQ Bot" "%WORKBENCH_PYTHON%" -u qq_onebot.py
exit /b
:staff
start "Volunteer Workbench" "%WORKBENCH_PYTHON%" -m streamlit run app.py --server.port=8501 --server.headless=true
exit /b
:admin
start "Admin Workbench" "%WORKBENCH_PYTHON%" -m streamlit run admin.py --server.address=127.0.0.1 --server.port=8502 --server.headless=true
exit /b
