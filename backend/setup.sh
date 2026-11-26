#!/usr/bin/env bash
# Instala dependencias y clona los repos de entrenamiento.
set -e

sudo apt-get install -y espeak-ng libsndfile1
pip3 install -r requirements.txt
pip3 install uv


git clone --depth 1 https://github.com/hidude562/kokoro-finetune
git clone --recurse-submodules --depth 1 https://github.com/semidark/kikiri-tts
mv kikiri-tts tts-core/kikiri-tts/
mv kokoro-finetune tts-core/kokoro-finetune/
cd tts-core/kikiri-tts && uv sync

curl -LsSf https://hf.co/cli/install.sh | bash
hf download hexgrad/Kokoro-82M