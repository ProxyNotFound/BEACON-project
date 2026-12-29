@echo off
cd /d "%~dp0"
call ".venv\Scripts\activate.bat"
echo Menjalankan server Daphne BEACON di http://127.0.0.1:8000 ...
python -m daphne -b 127.0.0.1 -p 8000 beacon_project.asgi:application
