@echo off
chcp 65001 >nul
cd /d "%~dp0"

where node >nul 2>nul
if errorlevel 1 (
  echo Node.js가 설치되어 있지 않습니다.
  echo https://nodejs.org 에서 LTS 버전을 설치한 뒤 다시 실행하세요.
  pause
  exit /b 1
)

if not exist "node_modules\playwright" (
  echo [준비] 처음 한 번만 필요한 프로그램을 설치합니다. 1~2분 걸립니다...
  call npm install --no-audit --no-fund
  if errorlevel 1 (
    echo 설치에 실패했습니다. 인터넷 연결을 확인하고 다시 실행하세요.
    pause
    exit /b 1
  )
)

node capture.js
pause
