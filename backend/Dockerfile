FROM python:3.12-slim

WORKDIR /app

COPY ./endpoints/ /app/endpoints
COPY ./tts_core/ /app/tts_core
COPY ./main.py /app/main.py
COPY ./requirements.txt /app/requirements.txt

RUN apt-get update && apt-get install -y --no-install-recommends \
    espeak-ng libsndfile1 ffmpeg git \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 https://github.com/JouseJG/RVC-core \
    && git clone --depth 1 https://github.com/hidude562/kokoro-finetune \
    && git clone --recurse-submodules --depth 1 https://github.com/semidark/kikiri-tts \
    && pip install --no-cache-dir espeak-ng libsndfile1 torch torchaudio --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir -r RVC-core/assets/requirements.txt \
    && pip install uv \
    && mv kikiri-tts tts-core/kikiri-tts/ \
    && mv kokoro-finetune tts-core/kokoro-finetune/ \
    && cd tts-core/kikiri-tts && uv sync \
    && curl -LsSf https://hf.co/cli/install.sh | bash \
    && hf download hexgrad/Kokoro-82M

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
