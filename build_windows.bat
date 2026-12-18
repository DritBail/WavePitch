@echo off
setlocal
cd /d "%~dp0"
echo === WavePitch: compilacion para Windows ===

if not exist .venv (
    py -3.11 -m venv .venv || py -3.10 -m venv .venv
    if errorlevel 1 (
        echo No se encontro Python 3.10 u 3.11. Instalalo desde python.org y vuelve a intentar.
        pause & exit /b 1
    )
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
if errorlevel 1 ( echo Fallo la instalacion de dependencias. & pause & exit /b 1 )

rem  --onedir + --noupx: reduce mucho los falsos positivos del antivirus.
rem  Quita --windowed si quieres ver una consola con errores para depurar.
set "ICONO="
if exist "recursos\icono.ico" set "ICONO=--icon recursos\icono.ico"
if not exist "recursos\icono.ico" echo [aviso] No hay recursos\icono.ico: el .exe usara el icono por defecto.
pyinstaller --noconfirm --clean --onedir --windowed --noupx --name WavePitch %ICONO% ^
  --collect-all basic_pitch ^
  --add-data "idiomas;idiomas" --add-data "recursos;recursos" --add-data "acerca_de.json;." ^
  --collect-data librosa --collect-data resampy --collect-data pretty_midi ^
  app.py
if errorlevel 1 ( echo Fallo la compilacion. & pause & exit /b 1 )

rem  Copia editable junto al .exe: idiomas, imagen de bienvenida y datos de contacto.
xcopy /E /I /Y idiomas dist\WavePitch\idiomas >nul
xcopy /E /I /Y recursos dist\WavePitch\recursos >nul
copy /Y acerca_de.json dist\WavePitch\ >nul


rem ============================================================
rem  Acceso directo junto a este .bat (se crea siempre, sin preguntar)
rem ============================================================
set "WP_DIR=%~dp0dist\WavePitch"
set "WP_EXE=%WP_DIR%\WavePitch.exe"
set "WP_LNK=%~dp0WavePitch.lnk"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:WP_LNK); $s.TargetPath=$env:WP_EXE; $s.WorkingDirectory=$env:WP_DIR; $s.IconLocation=$env:WP_EXE+',0'; $s.Description='WavePitch'; $s.Save()"
if errorlevel 1 echo [aviso] No se pudo crear el acceso directo WavePitch.lnk.

echo.
echo Listo.
echo Programa portable:  dist\WavePitch\WavePitch.exe
echo Acceso directo:     WavePitch.lnk  ^(en esta misma carpeta^)
echo Para mover el programa copia la carpeta COMPLETA dist\WavePitch.
pause
