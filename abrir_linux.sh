#!/usr/bin/env bash
# ============================================================
#  Abre la aplicación de Conciliación Sudcorp (Linux y macOS)
#  Uso: en una terminal, dentro de esta carpeta:  ./abrir_linux.sh
# ============================================================
# Si lo abrieron con ". archivo.sh" o "source", se vuelve a ejecutar aparte con bash
# (así no cambia la carpeta ni cierra la terminal de quien lo abrió).
if [ -n "${BASH_SOURCE:-}" ] && [ "${BASH_SOURCE[0]}" != "$0" ]; then
  bash "${BASH_SOURCE[0]}" "$@"
  return $? 2>/dev/null
fi
set -u
cd "$(dirname "${BASH_SOURCE[0]:-$0}")" || exit 1
URL="http://localhost:8069"
COMPOSE_FILE="infraestructura/docker-compose.yml"

rojo() { printf '\033[31m%s\033[0m\n' "$1"; }
verde() { printf '\033[32m%s\033[0m\n' "$1"; }
salir() { echo; read -r -p "Presiona Enter para cerrar..." _; exit "$1"; }

echo "== Conciliación Sudcorp =="

SISTEMA="$(uname -s)"   # Darwin = macOS, Linux = Linux
# En macOS, si Docker Desktop está instalado pero nunca se abrió, el comando "docker"
# todavía no está en el PATH: se usa el que viene dentro de la aplicación.
if [ "$SISTEMA" = "Darwin" ] && [ -d "/Applications/Docker.app/Contents/Resources/bin" ]; then
  PATH="$PATH:/Applications/Docker.app/Contents/Resources/bin"
fi
SUDO=""

preguntar() { read -r -p "$1 [S/n] " r; [ -z "$r" ] || [ "$r" = "s" ] || [ "$r" = "S" ]; }

# 1. ¿Está Docker instalado? Si no, se ofrece instalarlo.
if ! command -v docker >/dev/null 2>&1; then
  rojo "Docker no está instalado. La aplicación lo necesita (es gratis)."
  if [ "$SISTEMA" = "Darwin" ] && command -v brew >/dev/null 2>&1 && preguntar "¿Lo instalo ahora con Homebrew?"; then
    brew install --cask docker || salir 1
  elif [ "$SISTEMA" = "Linux" ] && command -v apt-get >/dev/null 2>&1 && preguntar "¿Lo instalo ahora? (pedirá tu clave de administrador)"; then
    sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 || salir 1
  else
    echo "Instálalo desde https://www.docker.com/products/docker-desktop/ y vuelve a abrir este archivo."
    (command -v open >/dev/null && open "https://www.docker.com/products/docker-desktop/") || true
    salir 1
  fi
fi

# 2. ¿Está encendido? Si no, se enciende solo.
if ! docker info >/dev/null 2>&1; then
  if [ "$SISTEMA" = "Darwin" ]; then
    echo "Encendiendo Docker Desktop (la primera vez muestra su acuerdo de uso: acéptalo en su ventana)..."
    open -a Docker || { rojo "No se pudo abrir Docker Desktop."; salir 1; }
  else
    echo "Encendiendo Docker (puede pedir tu clave de administrador)..."
    sudo systemctl start docker 2>/dev/null || sudo service docker start 2>/dev/null || true
    # Si tu usuario no está en el grupo "docker", se usa sudo
    docker info >/dev/null 2>&1 || { sudo docker info >/dev/null 2>&1 && SUDO="sudo"; }
  fi
  printf "Esperando a que Docker esté listo"
  for _ in $(seq 1 100); do
    $SUDO docker info >/dev/null 2>&1 && break
    printf "."; sleep 3
  done
  echo
  $SUDO docker info >/dev/null 2>&1 || { rojo "Docker no terminó de arrancar. Revisa Docker Desktop y vuelve a intentar."; salir 1; }
fi

# 3. docker compose (v2) o docker-compose (v1)
if $SUDO docker compose version >/dev/null 2>&1; then
  COMPOSE="$SUDO docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE="$SUDO docker-compose"
else
  rojo "Falta Docker Compose. Linux: sudo apt install docker-compose-v2"
  salir 1
fi

# 4. Levantar
echo "Levantando Odoo 19 + PostgreSQL (la primera vez descarga ~1 GB, ten paciencia)..."
$COMPOSE -f "$COMPOSE_FILE" up -d || { rojo "No se pudo levantar. Revisa el mensaje de arriba (¿el puerto 8069 está ocupado?)."; salir 1; }

# 5. Esperar a que Odoo responda (la primera vez instala el módulo: 1-3 minutos)
printf "Esperando a que la aplicación esté lista"
for _ in $(seq 1 120); do
  if curl -s -o /dev/null -w '%{http_code}' "$URL/web/login" 2>/dev/null | grep -q 200; then
    echo
    verde "¡Listo!  Abre $URL   usuario: admin   clave: admin"
    echo "  - Sube los archivos en el menú 'Cargar archivos' (ejemplos en datos/archivos_de_prueba/)"
    echo "  - Para enviar los 3 avisos de prueba usa el archivo probar_avisos_linux.sh (o _mac)"
    echo "  - Para apagar la aplicación:  $COMPOSE -f $COMPOSE_FILE down"
    (command -v xdg-open >/dev/null && xdg-open "$URL/web/login" >/dev/null 2>&1) || \
      (command -v open >/dev/null && open "$URL/web/login") || true
    salir 0
  fi
  printf "."
  sleep 3
done
echo
rojo "La aplicación no respondió en 6 minutos. Revisa los mensajes con:  $COMPOSE -f $COMPOSE_FILE logs odoo"
salir 1
