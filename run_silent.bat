@echo off
chcp 65001 >nul
cd /d "%~dp0"
python digest.py >> digest.log 2>&1
