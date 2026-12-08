@echo off
cd /d "%~dp0"
python "python\gui\app.py" "sample_data\explosives\expl_003_Explosives.csv"
if errorlevel 1 (
    echo.
    echo [Gagal] Pastikan Python 3.10+ dan paket di requirements.txt sudah terpasang:
    echo   pip install -r requirements.txt
    pause
)
