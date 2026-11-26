# VozLab Train — Documentación

Scripts offline para **entrenar voces** (finetune Kokoro) e **idiomas nuevos**
(KikiRi-TTS). Los artefactos resultantes (`voice.pt` o voice pack `.pt` + pesos)
se consumen luego desde `infer.py` / la API.

---

## 0. Pre-requisitos comunes

```bash
sudo apt-get install espeak-ng libsndfile1
```

GPU NVIDIA 10GB+ (recomendable). Python 3.10–3.12. `git`, `uv` (solo idioma).

---

## 1. `train_voice.py` — Finetune de voz

**Qué hace:** coge una carpeta de WAVs de una persona (sin transcribir),
prepara alineaciones (Whisper + misaki + forced-alignment) y entrena por
gradiente un *voice vector* Kokoro sobre un modelo base.

**Repo subyacente:** https://github.com/hidude562/kokoro-finetune
(se clona solo la primera vez en `./kokoro-finetune/`).

### Uso mínimo

```bash
python train_voice.py --wav-dir data/mi_voz --out runs/mi_voz
```

| Flag | Default | Descripción |
|------|---------|-------------|
| `--wav-dir` | — | carpeta con WAVs de la voz |
| `--out` | — | carpeta del run |
| `--repo` | `./kokoro-finetune` | ruta del repo clonado |
| `--init-voice` | `af_heart` | voz stock más parecida |
| `--steps` | 4000 | pasos de optimizador |
| `--grad-accum` | 8 | acumulación de gradientes (VRAM/velocidad) |
| `--max-frames` | 160 | frames por clip (8GB VRAM: 160) |
| `--f0-dir` | — | curva F0/N extraída (mejora calidad; opcional) |
| `--adv` | off | discriminador adversarial (anti-buzz) |
| `--speaker-check` | off | analiza voses y sugiere `--init-voice` |
| `--skip-prepare` | off | manifiesto ya generado |
| `--export RUN` | — | solo exporta voice pack de un run |

### Pipeline

1. `speaker_check.py` → `data/speaker_report.json` (voz stock más parecida).
2. `prepare_data.py` → `data/manifest.jsonl` (Whisper + IPA + alineación).
3. `train.py` → `runs/<voz>/` (checkpoint `ckpt_best.pt`).
4. `export_voice.py` → voice pack (con `--export`).

### Ejemplos

```bash
# recomendación inicial
python train_voice.py --wav-dir data/mi_voz --out runs/mi_voz --speaker-check

# entrenamiento recomendado (voz limpia + F0 + adversarial)
python train_voice.py --wav-dir data/mi_voz --out runs/mi_voz \
    --f0-dir runs/mi_voz/f0 --adv

# exportar voz para el API
python train_voice.py --export runs/mi_voz --export-dir export/

# solo ver comando sin ejecutar
python train_voice.py --wav-dir data/mi_voz --out runs/mi_voz --dry-run
```

**Trucos:**
- WAVs **limpios** (sin ruido de fondo): si hay hum, usa `denoise_wavs.py`
  del repo antes, o el resultado saldrá "buzz".
- Clips cortos (1-10s) y variados de fonemas → mejor.
- 20-30 min de audio ≈ 4000 pasos.
- `--init-voice`: deja `af_heart` si no sabes; el speaker-check te lo dice.

---

## 2. `train_language.py` — Entrenar idioma

**Qué hace:** añade un idioma nuevo a Kokoro usando KikiRi-TTS (finetune
StyleTTS2 de dos etapas con pesos de Kokoro). Resultado: voz con `language`
personalizado + pesos propios.

**Repo subyacente:** https://github.com/semidark/kikiri-tts
(clonado con submodulos en `./kikiri-tts/`).

### Uso mínimo

```bash
python train_language.py --lang es --lang-name espanol \
    --wav-dir data/es_wavs --text-file data/es_textos.txt \
    --base-weights pesos/kokoro-v1_0.pth
```

| Flag | Descripción |
|------|-------------|
| `--lang` | código espeak (2 letras: `de`, `fr`, `es`...) |
| `--lang-name` | nombre del run (`deutsch`, `espanol`...) |
| `--wav-dir` | WAVs mono 24kHz 16-bit (2-30s) |
| `--text-file` | 1 WAV = 1 línea (orden alfabético) |
| `--transcript` | lista `ruta\|IPA\|hablante` ya preparada |
| `--base-weights` | `kokoro-v1_0.pth` descargado de HF |
| `--repo` | ruta del repo (defecto `./kikiri-tts`) |
| `--setup-only` | solo preparación + smoke test |
| `--dry-run` | solo preparación |

### Pipeline

1. `ensure_repo()` + `uv sync` (submodulos de `kokoro/`, `StyleTTS2/`).
2. `--base-weights` → `kokoro_base.pth` (checkpoint StyleTTS2).
3. `prepare_filelist()` → `logs/<lang-name>.txt` (`ruta|IPA|hablante`).
4. `write_config()` → `configs/config_<lang-name>_ft.yml` (clon de la de alemán).
5. smoke test mapa de 178 símbolos Kokoro.
6. `train_first.py` + `train_second.py` (etapa 1 + etapa 2 GAN).
7. `extract_voicepack.py` → `voices/<lang>_<lang-name>.pt`.

**Importante:** las claves `batch_size`, `epochs_1st`, `save_freq`,
`pretrained_model` y `load_only_params` van al **top level** del YAML, no
dentro de `training:`. El script las genera pero conviene revisar la config.

### Ejemplos

```bash
# entrenamiento completo español
python train_language.py --lang es --lang-name espanol \
    --wav-dir data/es_wavs --text-file data/es_textos.txt \
    --base-weights pesos/kokoro-v1_0.pth

# solo setup (clonar, sync, filelist, config, smoke)
python train_language.py --lang de --lang-name deutsch \
    --wav-dir data/de --text-file data/de.txt --setup-only

# ya tengo filelist preparada (lista |IPA| sin fonemas)
python train_language.py --lang fr --lang-name francais \
    --transcript data/fr.txt --base-weights pesos/kokoro-v1_0.pth
```

**Trucos:**
- Corpus recomendado: 5-20h de audio nativo alineado con su transcripción exacta.
- WAVs mono 24kHz 16-bit, clips 2-30s.
- El mapa de símbolos es crítico: si el smoke test falla, revisa el repo upstream.
- Etapa 1 (reconstrucción) → 50-100 epoch; etapa 2 (GAN) → 20-40 epoch.

---

## 3. Cómo conectar con el API

El resultado de `train_voice.py --export` (voice pack) o de `train_language.py`
(voice pack `.pt` + `kokoro_base.pth`) es una **voice card**. Estructura:

```
export/<voz>/
  voice.pt          # tensor [510,1,256] o [510,256]
  voice.json        # {"language": "e", "weights": "export/kokoro-finetuned.pth"}
```

Puedes subirlo a storage y la API lo usa:

```python
from infer import synthesize

audio, sr = synthesize(
    text="Hola",
    voice=Path("/storage/voices/mi_voz"),
    speed=1.0,
)
```

Si la voz necesita pesos personalizados (kokoro-finetune), en el JSON:
`"weights": "/storage/weights/kokoro-finetuned.pth"` y el pipeline los carga
automáticamente con `KModel(config=..., model=...)`.

---

## 4. Troubleshooting rápido

| Síntoma | Solución |
|---------|----------|
| Buzz en resultado (voz) | audio de entrada con ruido → `denoise_wavs.py` + reentrenar |
| Mel loss > 2.0 en etapa 2 | mapa de símbolos mal (178) → revisar `kokoro_symbols.py` |
| `prepare_data.py` drop Clips | audio demasiado ruidoso → limpiar antes |
| `train_voice.py` OOM | bajar `--max-frames` 80/120 y `--grad-accum` 4 |
| `accelerate` no existe | `uv run accelerate ...` o `pip install accelerate` |
| WAV no alineable | revisar `dropped.jsonl` del repo para ver motivo |
