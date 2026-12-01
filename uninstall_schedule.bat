@echo off
chcp 65001 >nul
schtasks /Delete /TN "PaperDigestWeekly" /F
echo.
pause
