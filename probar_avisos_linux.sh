#!/usr/bin/env bash
# ============================================================
#  Envía los 3 avisos de pago de prueba, en orden (Linux y macOS)
#  Uso: ./probar_avisos_linux.sh            (a http://localhost:8069)
#       ./probar_avisos_linux.sh https://otro-servidor
# ============================================================
# Si lo abrieron con ". archivo.sh" o "source", se vuelve a ejecutar aparte con bash
# (así no cambia la carpeta ni cierra la terminal de quien lo abrió).
if [ -n "${BASH_SOURCE:-}" ] && [ "${BASH_SOURCE[0]}" != "$0" ]; then
  bash "${BASH_SOURCE[0]}" "$@"
  return $? 2>/dev/null
fi
cd "$(dirname "${BASH_SOURCE[0]:-$0}")" || exit 1
URL="${1:-http://localhost:8069}/sudcorp/aviso"
CARPETA="datos/archivos_de_prueba"   # cuerpos exactos: la firma depende de cada byte

enviar() {
  echo "=== $1"
  curl -s -w '\nHTTP %{http_code}\n\n' -X POST "$URL" \
    -H 'Content-Type: application/json' -H "X-Firma: $3" --data-binary "@$CARPETA/$2"
}

enviar "Aviso 1" aviso1.json a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30
enviar "Aviso 2 (mismo contenido y firma que el 1)" aviso1.json a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30
enviar "Aviso 3" aviso3.json f8013a32cf5950d670224038755a7aa776ab9dfb526c30b54e828ec0467caaf5

if [ -t 0 ] && [ -z "${1:-}" ]; then read -r -p "Presiona Enter para cerrar..." _; fi
