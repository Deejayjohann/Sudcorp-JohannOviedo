@echo off
REM ============================================================
REM  Abre la aplicacion de Conciliacion Sudcorp en Windows 10/11
REM  Uso: doble clic en este archivo.
REM  Hace todo solo: instala Docker Desktop si falta (con su permiso),
REM  lo enciende, levanta la aplicacion y abre el navegador.
REM ============================================================
setlocal
cd /d "%~dp0"
set "URL=http://localhost:8069"
set "COMPOSE_FILE=infraestructura\docker-compose.yml"
set "DOCKER_BIN=%ProgramFiles%\Docker\Docker\resources\bin"
set "DOCKER_APP=%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
if exist "%DOCKER_BIN%\docker.exe" set "PATH=%PATH%;%DOCKER_BIN%"

echo ==============================================
echo   Conciliacion Sudcorp - abriendo la aplicacion
echo ==============================================
echo.

REM ---------- 1. Docker instalado? ----------
where docker >nul 2>&1
if not errorlevel 1 goto docker_instalado

echo Docker Desktop no esta instalado. La aplicacion lo necesita (es gratis).
where winget >nul 2>&1
if errorlevel 1 goto instalar_manual

choice /C SN /M "Quieres que lo instale ahora automaticamente"
if errorlevel 2 goto instalar_manual

echo.
echo Instalando Docker Desktop... Windows pedira permiso de administrador: acepta.
echo (Puede tardar varios minutos.)
winget install -e --id Docker.DockerDesktop --accept-source-agreements
if not exist "%DOCKER_APP%" goto instalar_manual
set "PATH=%PATH%;%DOCKER_BIN%"
echo.
echo Docker Desktop quedo instalado.
echo Si Windows pide REINICIAR, reinicia y vuelve a hacer doble clic en este archivo.
echo.

:docker_instalado
REM ---------- 2. Docker encendido? Si no, se enciende solo ----------
docker info >nul 2>&1
if not errorlevel 1 goto docker_listo

echo Encendiendo Docker Desktop...
if exist "%DOCKER_APP%" start "" "%DOCKER_APP%"
echo La primera vez, Docker Desktop muestra su acuerdo de uso: aceptalo en su ventana.
echo Esperando a que Docker este listo (hasta 5 minutos)...
powershell -NoProfile -Command "for($i=0;$i -lt 100;$i++){ docker info *> $null; if($LASTEXITCODE -eq 0){ exit 0 }; Write-Host -NoNewline '.'; Start-Sleep 3 }; exit 1"
if errorlevel 1 goto docker_no_arranca
echo.

:docker_listo
REM ---------- 3. Levantar la aplicacion ----------
echo Levantando Odoo 19 + PostgreSQL (la primera vez descarga ~1 GB, ten paciencia)...
docker compose -f "%COMPOSE_FILE%" up -d
if errorlevel 1 goto error_compose

REM ---------- 4. Esperar a que responda (la primera vez instala el modulo: 1-3 minutos) ----------
echo Esperando a que la aplicacion este lista...
powershell -NoProfile -Command "for($i=0;$i -lt 120;$i++){ try { $r=Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 '%URL%/web/login'; if($r.StatusCode -eq 200){ exit 0 } } catch {}; Write-Host -NoNewline '.'; Start-Sleep 3 }; exit 1"
if errorlevel 1 goto error_espera
echo.

REM ---------- 5. Abrir el navegador ----------
echo.
echo ==============================================
echo   LISTO. Se abrio el navegador en %URL%
echo   Usuario: admin      Clave: admin
echo ==============================================
echo  - Sube los archivos en el menu "Cargar archivos"
echo    (ejemplos en la carpeta datos\archivos_de_prueba\)
echo  - Para enviar los 3 avisos de prueba: doble clic en probar_avisos_windows.bat
echo  - Para apagar la aplicacion: docker compose -f %COMPOSE_FILE% down
start "" "%URL%/web/login"
echo.
pause
exit /b 0

REM ---------- Mensajes de error ----------
:instalar_manual
echo.
echo Instala Docker Desktop manualmente desde:
echo   https://www.docker.com/products/docker-desktop/
echo y luego vuelve a hacer doble clic en este archivo.
start "" "https://www.docker.com/products/docker-desktop/"
pause
exit /b 1

:docker_no_arranca
echo Docker Desktop no termino de arrancar.
echo Revisa su ventana (puede pedir aceptar el acuerdo, activar WSL o reiniciar Windows)
echo y vuelve a hacer doble clic en este archivo.
pause
exit /b 1

:error_compose
echo No se pudo levantar la aplicacion. Revisa el mensaje de arriba
echo (el puerto 8069 puede estar ocupado por otro programa).
pause
exit /b 1

:error_espera
echo La aplicacion no respondio en 6 minutos.
echo Revisa con: docker compose -f %COMPOSE_FILE% logs odoo
pause
exit /b 1
