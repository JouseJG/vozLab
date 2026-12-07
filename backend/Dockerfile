FROM python:3.10-slim

WORKDIR /app

COPY ./endpoints/ /app/endpoints
COPY ./tts_core/ /app/tts_core
COPY ./workers/ /app/workers
COPY ./main.py /app/main.py
COPY ./requirements.txt /app/requirements.txt

# build-essential: requerido para compilar paquetes C en el build
# (webrtcvad via resemblyzer). Se purga al final para no hinchar la imagen.
RUN apt-get update && apt-get install -y --no-install-recommends \
    espeak-ng libsndfile1 ffmpeg git build-essential \
    && rm -rf /var/lib/apt/lists/*

# PIP_INDEX_URL a PyTorch CPU (no PyPI) + PIP_EXTRA_INDEX_URL a PyPI: el
# resolver de pip ve los builds "+cpu" primero, asi que torch nunca se
# re-baja con las nvidia_* de CUDA. PyPI sigue accesible como extra para todo
# lo demas (fastapi, pymongo, minio...). Al final purgamos build-essential.
RUN export PIP_INDEX_URL=https://download.pytorch.org/whl/cpu \
    && export PIP_EXTRA_INDEX_URL=https://pypi.org/simple \
    && pip install --no-cache-dir torch torchaudio \
    && pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir wget progressbar2 ftfy timm einops local-attention resampy pyworld \
    && pip install --no-cache-dir setuptools\<70 \
    && curl -LsSf https://hf.co/cli/install.sh | bash \
    && mkdir -p RVC-Core/logs/testModel/2b-f0nsf \
    && rm -rf RVC-Core/.cache/huggingface/download/logs/testModel/2b-f0nsf \
    && hf download jouseJG/RVC-Core --repo-type model --local-dir ./RVC-Core \
    && pip3 install --no-cache-dir -r RVC-Core/assets/requirements.txt \
    && hf download hexgrad/Kokoro-82M \
    && apt-get purge -y build-essential \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/* /root/.cache/pip

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
