@echo off
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo 未检测到 Python。请先安装 Python 3.11 或更高版本：
  echo   https://www.python.org/downloads/
  echo 安装时务必勾选 "Add python.exe to PATH"，装完重开本窗口。
  echo.
  pause
  exit /b 1
)

echo 正在安装依赖（只需联网一次）...
python -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo.
  echo 依赖安装失败，请检查网络后重试。
  pause
  exit /b 1
)

python setup.py
pause
