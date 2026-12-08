FROM python:3.10-slim

WORKDIR /app

COPY ./endpoints/ /app/endpoints
COPY ./main.py /app/main.py
COPY ./requirements.txt /app/requirements.txt

# build-essential: requerido para compilar paquetes C en el build
# (webrtcvad via resemblyzer). Se purga al final para no hinchar la imagen.
RUN apt-get update && apt-get install -y --no-install-recommends \
    espeak-ng libsndfile1 ffmpeg build-essential \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.txt

# PIP_INDEX_URL a PyTorch CPU (no PyPI) + PIP_EXTRA_INDEX_URL a PyPI: el
# resolver de pip ve los builds "+cpu" primero, asi que torch nunca se
# re-baja con las nvidia_* de CUDA. PyPI sigue accesible como extra para todo
# lo demas (fastapi, pymongo, minio...). Al final purgamos build-essential.

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
