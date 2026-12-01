#!/usr/bin/env bash
# Instala dependencias y clona los repos de entrenamiento.
set -e

sudo apt-get install -y espeak-ng libsndfile1
pip3 install -r requirements.txt
pip3 install uv

curl -LsSf https://hf.co/cli/install.sh | bash

# Por el momento no se clonan los repos de entrenamiento.
# git clone --depth 1 https://github.com/hidude562/kokoro-finetune
# git clone --recurse-submodules --depth 1 https://github.com/semidark/kikiri-tts
# mv kikiri-tts tts_core/kikiri-tts/
# mv kokoro-finetune tts_core/kokoro-finetune/
# cd tts_core/kikiri-tts && uv sync

# install RVC-Core
mkdir -p RVC-Core/logs/testModel/2b-f0nsf
rm -rf RVC-Core/.cache/huggingface/download/logs/testModel/2b-f0nsf
hf download jouseJG/RVC-Core --repo-type model --local-dir ./RVC-Core
pip3 install -r RVC-core/assets/requirements.txt

# install Kokoro-82M
hf download hexgrad/Kokoro-82M