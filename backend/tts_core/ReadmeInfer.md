# VozLab Infer — Documentación

Librería + CLI de síntesis de voz Kokoro. Base de la API de inferencia:
los clientes consumen **voces** (stock o entrenadas) y **ajustes** por petición.

## 1. Instalación

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
sudo apt-get install espeak-ng libsndfile1     # G2P + WAV I/O
```

GPU opcional (inferencia en ~0.3x realtime en CPU, más rápido en CUDA).

## 2. Uso básico (CLI)

```bash
# texto -> wav con una voz stock
python infer.py -t "Hola, esto es VozLab" -v af_heart -o saludo.wav

# voz británica, más lenta
python infer.py -t "Good morning" -v bf_sara --speed 0.9 -o out/

# varias voces a la vez (batch)
python infer.py -t "Prueba" -v af_heart,bf_emma -o out/

# con voz entrenada por ti (voice card)
python infer.py -t "Hola" -v export/mi_voz -o hola.wav
```

## 3. Uso como librería (API)

```python
from infer import synthesize, synth_many

audio, sr = synthesize(
    "Hola mundo",
    voice="export/mi_voz",   # str o Path
    speed=1.0,
    split="+p",
    vektor=None,             # np.ndarray/tensor [510,256] o lista plana
    phonemes=None,           # "hˈelo ˈmundo" (IPA, sin corchetes)
    pitch_shift=0.0,         # semitonos, float
)
# audio: float32 mono 24 kHz -> grabar con soundfile / devolver bytes en la API
```

### Voces admitidas

| Tipo | Ejemplo | Notas |
|------|---------|-------|
| Stock | `af_heart`, `bf_emma`, `af_heart` | idioma deducido del prefijo |
| Voice card | `export/mi_voz/` | carpeta con `voice.pt` + `voice.json` |
| `.pt` suelto | `runs/x/spk0.pt` | idioma `a` por defecto |

**voice.json**:
```json
{ "language": "e", "weights": "export/kokoro-finetuned.pth" }
```
`weights` es solo para voces entrenadas con pesos modificados
(kokoro-finetune / kikiri-tts). Sin él, usa el Kokoro oficial.

### Prefijos de idioma (para `language` y para frontend)

| Código | Idioma | Voz stock tipo |
|--------|------------------------|----------------|
| `a` | Inglés (EE.UU.) | `af_heart` |
| `b` | Inglés (británico) | `bf_voira` |
| `e` | Español | — (entrenada) |
| `f` | Francés | `ff_sara` |
| `h` | Hindi | `hf_...` |
| `i` | Italiano | `if_...` |
| `j` | Japonés | `jf_...` |
| `o` | Portugués | `of_...` |
| `p` | Polaco | `pf_...` |
| `r` | Ruso | `rf_...` |
| `s` | Neerlandés | `sf_...` |
| `z` | Chino (mandarín) | `zf_...` |

`d` = alemán (solo vía kikiri-tts). Formato voz stock:
`[idioma][género]_[nombre]` → `a`f_heart = american, female.

## 4. Ajustes por petición (mapear a frontend)

### speed — velocidad
- Rango: `0.5`–`2.0`, default `1.0`
- UI: slider (lento ⇆ rápido) o chips `0.8 / 1.0 / 1.2`
- Nota: <0.7 suena artificial; >1.5 se atropella.

### split — segmentación
- `""` → todo en una pasada (mas rapido, prosodia mas plana en textos largos)
- `"+p"` → por parrafos (`\n+`) **default recomendado**
- `"+punc"` → por puntuacion fuerte (`.!?;:`) — audiolibro, locucion continua
- `"+|"` / `"+p|"` → pausas finas donde pongas `|` en el texto
- UI: `select` con las 4 opciones + ayuda
- Regla: textos >~400 palabras → `"+punc"` o `"+p"`; respuestas cortas → `"+p"`.

### vektor — estilo fino (solo CLI / uso local de la librería)
- **No forma parte de la API** (`POST /inference_tts`): no se expone a clientes.
- Tensor/lista `[510, 256]` (float). Sustituye el voicepack de la voz.
- Nota: en Kokoro oficial "estilo" y "voz" son el mismo tensor; esto permite
  partir de una voz y mutarla (o vectors generados por IA).
- UI: normalmente **oculto**. Opcional: boton "avanzado" que suba un `.pt`.

### phonemes — bypass del G2P
- IPA ya fonemizado: `"bˈoxo tehsˈt"` → pronuncia exacta.
- Para: nombres propios, siglas, homófonos, forzar acento.
- UI: campo opcional `text-input` con placeholder IPA; si viene relleno,
  `text` se ignora para el modelo (sigue siendo necesario para validación).
- En CLI: `--phonemes "hˈelo ˈmundo"`.
- En librería: `synthesize(..., phonemes="hˈelo ˈmundo")`.

### pitch_shift — tono
- Semitonos: `-5`–`+5`, default `0`. Post-proceso (librosa).
- UI: slider con 0 centrado, paso 0.5, etiquetas "más grave / más agudo".
- Nota: +3/-3 suena natural, >4 introduce artefactos.
- En CLI: `--pitch 2.5`.

## 5. Combinaciones (recetas)

| Resultado | Parámetros |
|-----------|------------|
| Voz stock "normal" | `-v af_heart` |
| Más dramática/lenta | `--speed 0.85 --pitch -1.5` |
| Noticiar (agudo-rápido) | `--speed 1.1 --pitch 1.0 --split "+punc"` |
| Audiolibro | `--split "+punc"` + voz `b*` + `speed 0.95` |
| Cuento infantil | `--pitch +2 --speed 1.15` |
| Pronunciar "Tesla" raro | `--phonemes "tˈesla"` |
| Clon entrenado "más grave" | voz entrenada + `--vektor grave.pt` |
| Largar respuesta bien | `--split "+p"` (default) |
| Mismo texto 3 voces | `-v af_heart,bf_emma,jf_...` `-o out/` |

## 6. API (POST /inference_tts)

```
POST /inference_tts
{
  "text": "...",
  "model_id": "mask-uuid",    // mascara del modelo (coleccion models)
  "speed": 1.0,               // 0.5-2.0 (opcional)
  "split": "+p",              // opcional
  "phonemes": null,           // opcional: IPA bypass G2P
  "pitch_shift": 0.0          // opcional: -5..+5
}
-> { "infers_id": "mask-uuid", "status": "pending", ... }
```

- `vektor` **NO** es parámetro de la API: es solo del CLI/librería local.
- El frontend lista voces via `GET /models` (`name`, `lang`, `model_type`).
- Descarga: `GET /inference/{infers_id}` devuelve `file_url` (presigned, 5h).

## 7. Notas de producción

- Carga única de pesos por idioma: `_PIPELINES` cachea (no reinicies proceso).
- `weights` custom en `voice.json` → mismo proceso, distinto `.pth`.
- CPU ~0.3-0.5x realtime; CUDA 12GB+ >10x realtime.
- Errores comunes: `.pt` corrupto (`weights_only`), `language` inválido,
  `weights` sin `config.json` junto.

## 8. Pruebas rápidas

```bash
python infer.py -t "Prueba de sintesis" -v af_heart -o out/prueba.wav
python infer.py -t "Prueba" -v af_heart --pitch 2 --speed 1.1 -o out/p2s11.wav
python infer.py -t "" -v af_heart --phonemes "pɾˈueba" -o out/fonemos.wav
python infer.py -t "Linea 1\n\nLinea 2" -v af_heart --split "+p" -o out/split_p.wav
```
