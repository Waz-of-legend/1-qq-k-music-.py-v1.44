@echo off
chcp 65001 > nul
setlocal enabledelayedexpansion

:: ==========================================
:: 관리자 권한 확인 및 자동 요청
:: ==========================================
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo 관리자 권한이 필요합니다. 관리자 권한으로 다시 실행합니다...
    powershell -Command "Start-Process cmd -ArgumentList '/k """%~dpnx0"""' -Verb RunAs"
    exit /b
)

cd /d "%~dp0"

echo.
echo ========================================================
echo   음악 플레이어 자동 설치 프로그램
echo ========================================================
echo.

:: ==========================================
:: 1. 파이썬 실행 명령어 감지 (py 또는 python)
:: ==========================================
echo [1/4] 파이썬 설치 확인 중...

:: 1-1. 'py' 런처 확인 (가장 안전함)
set PYTHON_CMD=
py --version >nul 2>&1
if !errorlevel! equ 0 (
    set PYTHON_CMD=py
    echo 'py' 런처가 감지되었습니다.
    goto :VENV_CHECK
)

:: 1-2. 'python' 명령어 확인 (스토어 앱 별칭 주의)
:: 'where' 명령어로 경로를 먼저 확인합니다.
echo 'py' 런처가 없습니다. 'python' 명령어를 확인합니다...
where python > python_path.txt 2>&1
set /p PYTHON_PATH=<python_path.txt
del python_path.txt

:: 경로에 WindowsApps가 포함되어 있으면 "가짜" 파이썬일 확률이 높음
echo 감지된 경로: !PYTHON_PATH!
echo !PYTHON_PATH! | findstr /C:"WindowsApps" >nul
if !errorlevel! equ 0 (
    echo.
    echo [주의] 윈도우 스토어 버전의 '가짜' 파이썬(앱 실행 별칭)이 감지되었습니다.
    echo 이 상태로 실행하면 멈추거나 스토어가 열릴 수 있습니다.
    echo 안전하게 파이썬을 새로 설치하는 것을 권장합니다.
    goto :INSTALL_PYTHON
)

:: 실제 실행 테스트 (멈춤 방지를 위해 타임아웃/입력 없이 실행)
python --version
if !errorlevel! equ 0 (
    set PYTHON_CMD=python
    echo 'python' 명령어가 정상 작동합니다.
    goto :VENV_CHECK
)

:: ==========================================
:: 파이썬 자동 설치 진입
:: ==========================================
:INSTALL_PYTHON
echo.
echo [알림] 정상적인 파이썬이 발견되지 않았습니다.
echo 윈도우 패키지 관리자(winget)를 통해 파이썬 3.11을 자동으로 설치합니다...
echo (설치 창이 뜨면 '예'를 눌러주세요)

winget install Python.Python.3.11 -e --silent --accept-package-agreements --accept-source-agreements --scope machine

if !errorlevel! neq 0 (
    echo.
    echo [오류] 파이썬 자동 설치에 실패했습니다.
    echo 인터넷 연결을 확인하거나, 아래 주소에서 파이썬을 수동으로 설치해주세요.
    echo https://www.python.org/downloads/
    echo.
    echo 설치 후 이 프로그램을 다시 실행해주세요.
    pause
    exit /b
)

echo.
echo 파이썬 설치가 완료되었습니다!
echo 환경 변수 갱신을 위해 **반드시** 이 창을 닫고 다시 실행해야 합니다.
python --version >nul 2>&1
if !errorlevel! neq 0 (
    echo (아직 경로 인식이 안 될 수 있습니다. 재실행해주세요.)
)
pause
exit /b


:: ==========================================
:: 2. 가상환경(venv) 생성
:: ==========================================
:VENV_CHECK
echo.
echo [2/4] 가상환경(venv) 생성... (사용 도구: !PYTHON_CMD!)
if exist "venv" (
    echo 이미 가상환경 폴더가 존재합니다.
) else (
    echo 가상환경을 생성합니다... (잠시만 기다려주세요)
    !PYTHON_CMD! -m venv venv
    if !errorlevel! neq 0 (
        echo [오류] 가상환경 생성에 실패했습니다.
        echo 파이썬 설치 상태를 확인해주세요.
        pause
        exit /b
    )
)

:: ==========================================
:: 3. 필수 라이브러리 설치
:: ==========================================
echo.
echo [3/4] 필요한 라이브러리 설치 중...
call venv\Scripts\activate.bat
if !errorlevel! neq 0 (
    echo [오류] 가상환경 진입에 실패했습니다. venv 폴더를 삭제하고 다시 시도해보세요.
    pause
    exit /b
)

echo pip를 최신 버전으로 업데이트합니다...
python -m pip install --upgrade pip

echo requirements.txt의 라이브러리를 설치합니다...
pip install -r requirements.txt
if !errorlevel! neq 0 (
    echo.
    echo [오류] 라이브러리 설치 중 문제가 발생했습니다.
    echo 인터넷 연결을 확인해주세요.
    pause
    exit /b
)

:: ==========================================
:: 4. 실행 파일(실행.bat) 생성
:: ==========================================
echo.
echo [4/4] 실행 파일(실행.bat) 생성 중...

(
echo @echo off
echo chcp 65001 ^> nul
echo cd /d "%%~dp0"
echo.
echo echo 프로그램을 시작합니다...
echo call venv\Scripts\activate.bat
echo if %%errorlevel%% neq 0 ^(
echo     echo [오류] 가상환경을 찾을 수 없습니다. install.bat를 먼저 실행해주세요.
echo     pause
echo     exit /b
echo ^)
echo.
echo echo main.py를 실행합니다...
echo python main.py
echo.
echo if %%errorlevel%% neq 0 ^(
echo     echo.
echo     echo [오류] 프로그램 실행 중 에러가 발생했습니다.
echo     echo 위 에러 메시지를 확인해주세요.
echo     pause
echo ^)
) > 실행.bat

if %errorlevel% neq 0 (
    echo [오류] 실행.bat 파일 생성에 실패했습니다.
    pause
    exit /b
)

echo.
echo ========================================================
echo  모든 설치가 설정되었습니다!
echo  생성된 '실행.bat' 파일을 실행하면 프로그램이 켜집니다.
echo ========================================================
echo.
pause
