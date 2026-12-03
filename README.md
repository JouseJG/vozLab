# VozLab

Backend de TTS / Voice Conversion con cola FIFO en MongoDB y workers aislados.

## Desplegar (un comando)

```bash
./deploy.sh              # mongo + minio + backend + workers
./deploy.sh --with-mail  # anade el servidor de correo (ver mail/README.md)
./deploy.sh --reset      # down -v (VACIA las bases de datos)
```

El script crea el `.env` la primera vez con secretos aleatorios (`MONGO_INITDB_ROOT_PASSWORD`,
`JWT_SECRET`, `ADMIN_PASSWORD`), construye las imagenes y sube todo. En el primer
arranque imprime la api key del admin bootstrap por log (y la vuelve a reproducir aqui).

Si quieres el correo pero aun no tienes dominio/SMTP, el servicio `mail` esta
detrás de la profile `mail` y no levanta hasta que pongas `SMTP_HOST` en el `.env`
(o pases `--with-mail`). Mas detalles en `mail/README.md`.

## Arquitectura

- **API** (`backend/main.py`): FastAPI. Encola jobs en la colección `infers` (`status=pending`) y expone su estado.
- **MongoDB**: cola FIFO. Orden por `job_start_time`. Estados: `pending -> processing -> completed | error`.
- **MinIO**: almacena los `.wav` generados y los pesos subidos.
- **Workers** (`backend/workers/`): procesos separados que consumen la cola, sintetizan y suben el audio.

## Arranque rápido (Docker)

```bash
docker compose up -d mongo minio backend
docker compose up -d --build worker-tts   # <-- no olvidar
```

El worker **no** levanta solo al hacer `up` si no se especifica. Si solo arrancas `mongo minio backend`, los jobs se encolan (`pending`) pero nadie los consume: verás muchos `pending` y ningún `processing`.

Puedes escalar réplicas:

```bash
docker compose up -d --scale worker-tts=2 worker-tts
```

## Arranque local (sin Docker para el worker)

Requiere Mongo y MinIO accesibles (p.ej. en Docker) y el `backend/.venv`:

```bash
cd backend
.venv/bin/python -m workers.tts_worker
```

Para Voice Conversion (worker VC, requiere deps RVC + ffmpeg):

```bash
.venv/bin/python -m workers.vc_worker
```

> El worker VC necesita las dependencias de `RVC-core/assets/requirements.txt`
> (faiss-cpu, noisereduce, audio_upscaler, torchcrepe, ffmpeg-python...) y el
> binario `ffmpeg` del sistema.

## Verificar la cola

```bash
# pendientes
curl -H "x-api-key: <KEY>" "http://localhost:8000/inference?status=pending"
# en curso
curl -H "x-api-key: <KEY>" "http://localhost:8000/inference?status=processing"
# una tarea concreta (por su máscara)
curl -H "x-api-key: <KEY>" "http://localhost:8000/inference/<mask_id>"
```

`status=error` deja el motivo en `file_url` (`"error: ..."`). Si un worker muere a mitad, `reclaim_stale` reintegra el job a `pending` tras `WORKER_STALE_SECONDS` (600s por defecto).

## Tests

```bash
cd backend && .venv/bin/python -m pytest test/ -q
```
