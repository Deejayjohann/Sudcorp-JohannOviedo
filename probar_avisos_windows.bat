@echo off
REM ============================================================
REM  Envia los 3 avisos de pago de prueba, en orden (Windows 10/11)
REM  Uso: doble clic, o desde la consola: probar_avisos_windows.bat https://ecuaself.com
REM  Usa curl.exe (viene con Windows). Los cuerpos estan en datos\archivos_de_prueba\
REM  con los bytes exactos, porque la firma HMAC depende de cada byte.
REM ============================================================
setlocal
cd /d "%~dp0"
set "BASE=%~1"
if not "%BASE%"=="" goto enviar
echo A donde envio los 3 avisos de prueba?
echo   1) A esta computadora      (http://localhost:8069)
echo   2) Al servidor en la nube  (https://ecuaself.com)
choice /C 12 /M "Elige 1 o 2"
if errorlevel 2 (set "BASE=https://ecuaself.com") else (set "BASE=http://localhost:8069")
:enviar
echo Enviando a %BASE%/sudcorp/aviso
echo.
set CARPETA=datos\archivos_de_prueba

echo === Aviso 1
curl.exe -s -w "\nHTTP %%{http_code}\n\n" -X POST "%BASE%/sudcorp/aviso" -H "Content-Type: application/json" -H "X-Firma: a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30" --data-binary "@%CARPETA%\aviso1.json"
echo === Aviso 2 (mismo contenido y firma que el 1)
curl.exe -s -w "\nHTTP %%{http_code}\n\n" -X POST "%BASE%/sudcorp/aviso" -H "Content-Type: application/json" -H "X-Firma: a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30" --data-binary "@%CARPETA%\aviso1.json"
echo === Aviso 3
curl.exe -s -w "\nHTTP %%{http_code}\n\n" -X POST "%BASE%/sudcorp/aviso" -H "Content-Type: application/json" -H "X-Firma: f8013a32cf5950d670224038755a7aa776ab9dfb526c30b54e828ec0467caaf5" --data-binary "@%CARPETA%\aviso3.json"
pause
