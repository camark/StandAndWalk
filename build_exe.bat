@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m PyInstaller --noconfirm --onefile --windowed --name "起来走走" --icon "%~dp0app.ico" --distpath dist --workpath build --specpath build walk_reminder.py
if errorlevel 1 (
    pause
    exit /b 1
)
exit /b 0
