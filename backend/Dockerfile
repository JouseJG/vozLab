FROM python:3.12-slim

WORKDIR /app

COPY ./endpoints/ /app/endpoints
COPY ./tts_core/ /app/tts_core
COPY ./workers/ /app/workers
COPY ./main.py /app/main.py
COPY ./requirements.txt /app/requirements.txt

RUN apt-get update && apt-get install -y --no-install-recommends \
    espeak-ng libsndfile1 ffmpeg git \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir torch torchaudio --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir wget progressbar2 ftfy timm einops local-attention resampy pyworld \
    && pip install --no-cache-dir setuptools\<70 \
    && curl -LsSf https://hf.co/cli/install.sh | bash \
    && mkdir -p RVC-Core/logs/testModel/2b-f0nsf \
    && rm -rf RVC-Core/.cache/huggingface/download/logs/testModel/2b-f0nsf \
    && hf download jouseJG/RVC-Core --repo-type model --local-dir ./RVC-Core \
    && pip3 install -r RVC-Core/assets/requirements.txt \
    && hf download hexgrad/Kokoro-82M

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", 8000]
