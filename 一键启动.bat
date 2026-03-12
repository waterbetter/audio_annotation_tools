@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ==============================
echo   Audio Annotation Tool
echo ==============================
echo.

:: ---- Find a valid Python (official install, not MSYS2/MinGW/Cygwin) ----
set PYTHON_EXE=

:: Priority 1: py launcher (installed by official Python installer, most reliable)
py -3 --version >nul 2>&1
if not errorlevel 1 (
    for /f "tokens=*" %%i in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
        set "_p=%%i"
        echo !_p! | findstr /i "msys mingw cygwin WindowsApps" >nul
        if errorlevel 1 set PYTHON_EXE=%%i
    )
)

:: Priority 2: search standard python.org install paths directly
if "!PYTHON_EXE!"=="" (
    for %%p in (
        "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
        "%LOCALAPPDATA%\Programs\Python\Python39\python.exe"
        "%ProgramFiles%\Python313\python.exe"
        "%ProgramFiles%\Python312\python.exe"
        "%ProgramFiles%\Python311\python.exe"
        "%ProgramFiles%\Python310\python.exe"
    ) do (
        if exist %%p if "!PYTHON_EXE!"=="" set PYTHON_EXE=%%p
    )
)

:: Priority 3: where python, but skip MSYS2/MinGW/Cygwin paths
if "!PYTHON_EXE!"=="" (
    for /f "tokens=*" %%i in ('where python 2^>nul') do (
        if "!PYTHON_EXE!"=="" (
            set "_p=%%i"
            echo !_p! | findstr /i "msys mingw cygwin WindowsApps" >nul
            if errorlevel 1 set PYTHON_EXE=%%i
        )
    )
)

if not "!PYTHON_EXE!"=="" goto python_found

:: ---- No suitable Python found: download and install automatically ----
echo [INFO] No suitable Python found. Downloading Python 3.11...
echo [INFO] This may take a few minutes. Please wait.
echo.

powershell -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://mirrors.tuna.tsinghua.edu.cn/python/3.11.9/python-3.11.9-amd64.exe' -OutFile '%TEMP%\python_installer.exe'"

if not exist "%TEMP%\python_installer.exe" (
    echo.
    echo [ERROR] Download failed. Please check your internet connection.
    echo         Or manually install Python from https://www.python.org
    echo         Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

echo [INFO] Installing Python 3.11 (this may take 1-2 minutes, please wait)...
"%TEMP%\python_installer.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_pip=1
del "%TEMP%\python_installer.exe"
echo [INFO] Installation complete. Locating Python...

:: Locate freshly installed Python by absolute path
for %%p in (
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
) do (
    if exist %%p if "!PYTHON_EXE!"=="" set PYTHON_EXE=%%p
)

:: Also try py launcher after install
if "!PYTHON_EXE!"=="" (
    py -3 --version >nul 2>&1
    if not errorlevel 1 (
        for /f "tokens=*" %%i in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set PYTHON_EXE=%%i
    )
)

if "!PYTHON_EXE!"=="" (
    echo.
    echo [WARN] Python was installed but cannot be located in this session.
    echo        Please close this window and double-click the launcher again.
    pause
    exit /b 0
)

echo [OK] Python installed successfully.

:python_found
for /f "tokens=*" %%i in ('"!PYTHON_EXE!" --version 2^>^&1') do echo [OK] %%i detected
echo       path: !PYTHON_EXE!
echo.

:: Ensure pip is available
"!PYTHON_EXE!" -m pip --version >nul 2>&1
if errorlevel 1 (
    echo [INFO] pip not found. Bootstrapping via ensurepip...
    "!PYTHON_EXE!" -m ensurepip --upgrade
    if errorlevel 1 (
        echo [INFO] ensurepip failed. Downloading get-pip.py...
        powershell -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile '%TEMP%\get-pip.py'"
        "!PYTHON_EXE!" "%TEMP%\get-pip.py"
        del "%TEMP%\get-pip.py" >nul 2>&1
    )
)

echo [INFO] Installing / checking dependencies...
echo [INFO] This may take 1-3 minutes on first run.
echo.

"!PYTHON_EXE!" -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com --default-timeout=100

if errorlevel 1 (
    echo.
    echo [ERROR] Dependency installation failed.
    echo         Please check your internet connection and try again.
    pause
    exit /b 1
)

echo.
echo [OK] All dependencies ready. Starting tool...
echo.
"!PYTHON_EXE!" main.py
pause
