#!/usr/bin/env bash
#
# deploy.sh — Despliegue de VozLab de un solo comando.
#
#   ./deploy.sh            -> levanta todo (mongo, minio, backend, workers)
#   ./deploy.sh --with-mail-> incluye el servicio de correo (mail)
#   ./deploy.sh --reset     -> baja TODO y borra volumenes (DESTRUYE DATOS)
#
# Genera el .env (con secretos aleatorios) la primera vez. Si ya existe,
# rellena solo los secretos que esten vacios o sin cambiar.
set -Eeuo pipefail
cd "$(dirname "$0")"

ENV_FILE=".env"
WITH_MAIL=false
RESET=false

for arg in "$@"; do
  case "$arg" in
    --with-mail) WITH_MAIL=true ;;
    --reset) RESET=true ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "opcion desconocida: $arg"; exit 1 ;;
  esac
done

log() { echo "[deploy] $*"; }

# ------------------------------------------------------------------ .env
if [[ ! -f "$ENV_FILE" ]]; then
  [[ -f ".env.example" ]] || { log "no hay .env ni .env.example"; exit 1; }
  cp .env.example "$ENV_FILE"
  log ".env creado desde .env.example"
fi

# rellena una clave solo si esta vacia o con el placeholder 'cambia_esto'
asegurar_secreto() {
  local clave="$1"
  local actual
  actual=$(grep -E "^${clave}=" "$ENV_FILE" | tail -1 | cut -d= -f2- || true)
  # vacio o cualquier placeholder 'cambia_esto' / 'cambia_esto_tambien'
  if [[ -z "$actual" || "$actual" == cambia_esto* ]]; then
    local nuevo
    nuevo=$(openssl rand -hex 24)
    if grep -qE "^${clave}=" "$ENV_FILE"; then
      sed -i.bak -E "s|^${clave}=.*|${clave}=${nuevo}|" "$ENV_FILE" && rm -f "${ENV_FILE}.bak"
    else
      printf '%s=%s\n' "$clave" "$nuevo" >> "$ENV_FILE"
    fi
    log "secreto generado para ${clave}"
  fi
}

asegurar_secreto MONGO_INITDB_ROOT_PASSWORD
asegurar_secreto MINIO_ROOT_PASSWORD
asegurar_secreto JWT_SECRET
asegurar_secreto ADMIN_PASSWORD
asegurar_secreto SMTP_PASS

# Enlaces publicos de MinIO. Se derivan del dominio si no existen en el .env.
DOMINIO_VAL=$(grep -E '^DOMINIO=' "$ENV_FILE" | tail -1 | cut -d= -f2- | tr -d '\r' || true)
DOMINIO_VAL=${DOMINIO_VAL:-localhost}
asegurar_url_publica() {
  local clave="$1"
  local valor="$2"
  if grep -qE "^${clave}=.*" "$ENV_FILE"; then
    local actual
    actual=$(grep -E "^${clave}=.*" "$ENV_FILE" | tail -1 | cut -d= -f2- || true)
    if [[ -z "$actual" || "$actual" == *"tudominio.com"* || "$actual" == *"localhost"* ]]; then
      sed -i.bak -E "s|^${clave}=.*|${clave}=${valor}|" "$ENV_FILE" && rm -f "${ENV_FILE}.bak"
    fi
  else
    printf '\n%s=%s\n' "$clave" "$valor" >> "$ENV_FILE"
  fi
}
asegurar_url_publica MINIO_SERVER_URL "https://storage.${DOMINIO_VAL}"
asegurar_url_publica MINIO_BROWSER_REDIRECT_URL "https://storage-console.${DOMINIO_VAL}"
asegurar_url_publica MINIO_PUBLIC_ENDPOINT "storage.${DOMINIO_VAL}"
if ! grep -qE '^MINIO_PUBLIC_SECURE=' "$ENV_FILE"; then
  printf '\nMINIO_PUBLIC_SECURE=true\n' >> "$ENV_FILE"
fi

# activamos el profile 'mail' si SMTP_HOST tiene valor o se pidio explicitamente
SMTP_HOST_VAL=$(grep -E '^SMTP_HOST=' "$ENV_FILE" | tail -1 | cut -d= -f2- || true)
[[ "$SMTP_HOST_VAL" == "mail" ]] && WITH_MAIL=true
PROFILES=()
$WITH_MAIL && PROFILES=(--profile mail)

log "perfil mail: $WITH_MAIL"

# ------------------------------------------------------------------ reset
if $RESET; then
  log "RESET: docker compose down -v (se pierden datos)"
  docker compose "${PROFILES[@]}" down -v --remove-orphans
fi

# ------------------------------------------------------------------ levantar
log "construyendo imagenes (backend)..."
docker compose "${PROFILES[@]}" build

log "arrancando servicios..."
docker compose "${PROFILES[@]}" up -d

# ------------------------------------------------------------------ espera backend
log "esperando a que el backend responda..."
ok=false
for _ in $(seq 1 30); do
  if curl -fsS http://localhost:8000/openapi.json >/dev/null 2>&1; then ok=true; break; fi
  sleep 2
done

if ! $ok; then
  log "el backend no respondio; revisa: docker compose logs backend"
  exit 1
fi

log "backend arriba."
# la api key del admin inicial se muestra por log la primera vez que se crea la coleccion
apikey=$(docker compose logs backend 2>/dev/null | grep -oE 'apikey: voz_[a-f0-9]+' | tail -1 || true)
if [[ -n "$apikey" ]]; then
  log "ADMIN -> admin@vozlab.local  ${apikey#apikey: }"
  log "(esa clave de bootstrap solo aparece en el arranque que creo la coleccion users)"
fi

log "estado actual:"
docker compose ps

log "listo."
