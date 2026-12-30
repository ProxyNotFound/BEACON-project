@echo off
cd /d "%~dp0\..\backend"
call "..\.venv\Scripts\activate.bat"
echo Menjalankan server Daphne BEACON di http://0.0.0.0:8000 ...
python -m daphne -b 0.0.0.0 -p 8000 config.asgi:application
