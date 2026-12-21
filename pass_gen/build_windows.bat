@echo off
setlocal
cd /d "%~dp0"

python -m pip install -r requirements.txt
if errorlevel 1 goto :fail

python -m PyInstaller --noconfirm --clean --onefile --windowed --name PassGen ^
  --hidden-import openpyxl ^
  --collect-submodules openpyxl ^
  main.py
if errorlevel 1 goto :fail

echo.
echo Готово: dist\PassGen.exe
echo Файл данных passwords_data.json появится рядом с exe после первого запуска.
exit /b 0

:fail
echo Сборка не удалась.
exit /b 1
