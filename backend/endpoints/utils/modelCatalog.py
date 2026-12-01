#!/usr/bin/env python3
"""
modelCatalog.py — Catalogo de modelos por defecto de Kokoro.

Al crear la coleccion 'models' se registran las 54 voces stock de
hexgrad/Kokoro-82M con:
  - models_id + mascara (coleccion 'masks')
  - model_type="TTS", is_public=True, model_propietary=usuario admin
  - is_kokoro=True  -> la sintesis debe resolver la voz via HF (repo oficial)
  - file_tts_url    -> path HF ('voices/af_heart.pt')
  - lang            -> ISO 639-1 deducido del prefijo de la voz
  - name            -> nombre legible (ej. "Ingles americano - Mujer (Bella)")
"""

import hashlib
import uuid
from datetime import datetime, timezone

HF_REPO = "hexgrad/Kokoro-82M"

# ISO 639-1 -> nombre del idioma en espanol (sin tildes: los nombres de voz
# son ASCII y la busqueda del GET /models usa regex 'i' literal)
LANG_NAMES = {
    "a": "Ingles americano", "b": "Ingles britanico", "e": "Espanol",
    "f": "Frances", "h": "Hindi", "i": "Italiano", "j": "Japones",
    "o": "Portugues", "p": "Polaco", "r": "Ruso",
    "s": "Neerlandes", "z": "Chino", "d": "Aleman",
}

GENDER_NAMES = {"f": "Mujer", "m": "Hombre"}

# Variantes regionales: el prefijo exacto manda sobre el idioma generic
VOICE_REGION = {
    "am": "Ingles americano", "af": "Ingles americano",
    "bm": "Ingles britanico", "bf": "Ingles britanico",
}

# Nombres propios de las voces stock -> nombre legible en espanol
VOICE_LABELS = {
    "af_heart": "Corazon", "af_bella": "Bella", "af_nicole": "Nicole",
    "af_sarah": "Sarah", "af_nova": "Nova", "af_sky": "Sky",
    "af_alloy": "Alloy", "af_aoede": "Aoede", "af_jessica": "Jessica",
    "af_kore": "Kore", "af_river": "River",
    "am_adam": "Adam", "am_echo": "Echo", "am_eric": "Eric",
    "am_fenrir": "Fenrir", "am_liam": "Liam", "am_michael": "Michael",
    "am_onyx": "Onyx", "am_puck": "Puck", "am_santa": "Santa",
    "bf_alice": "Alice", "bf_emma": "Emma", "bf_isabella": "Isabella",
    "bf_lily": "Lily", "bm_daniel": "Daniel", "bm_fable": "Fable",
    "bm_george": "George", "bm_lewis": "Lewis",
    "ef_dora": "Dora", "em_alex": "Alex", "em_santa": "Santa",
    "ff_siwis": "Siwis",
    "hf_alpha": "Alpha", "hf_beta": "Beta", "hm_omega": "Omega",
    "hm_psi": "Psi", "if_sara": "Sara", "im_nicola": "Nicola",
    "jf_alpha": "Alpha", "jf_gongitsune": "Gongitsune", "jf_nezumi": "Nezumi",
    "jf_tebukuro": "Tebukuro", "jm_kumo": "Kumo",
    "pf_dora": "Dora", "pm_alex": "Alex", "pm_santa": "Santa",
    "zf_xiaobei": "Xiaobei", "zf_xiaoni": "Xiaoni", "zf_xiaoxiao": "Xiaoxiao",
    "zf_xiaoyi": "Xiaoyi", "zm_yunjian": "Yunjian", "zm_yunxi": "Yunxi",
    "zm_yunxia": "Yunxia", "zm_yunyang": "Yunyang",
}

# La API oficial de HF no siempre lista todas: fijamos el dataset conocido
STOCK_VOICES = tuple(VOICE_LABELS)


def lang_of(voice: str) -> str:
    return voice[0]


def name_of(voice: str) -> str:
    lang = VOICE_REGION.get(voice[:2], LANG_NAMES.get(lang_of(voice), voice[:2]))
    gender = GENDER_NAMES.get(voice[1:2], "")
    label = VOICE_LABELS.get(voice, voice.split("_", 1)[-1])
    return f"{lang} - {gender} ({label})" if gender else f"{lang} - {label}"


def default_models(admin_id: str) -> list[dict]:
    """Documentos 'models' de las voces stock de Kokoro."""
    now = datetime.now(timezone.utc)
    docs = []
    for voice in STOCK_VOICES:
        docs.append({
            "models_id": str(uuid.uuid4()),
            "name": name_of(voice),
            "model_type": "TTS",
            "model_propietary": admin_id,
            "file_tts_url": f"voices/{voice}.pt",
            "file_vc_model_url": None,
            "file_vc_index_url": None,
            "file_vc_train_index_url": None,
            "is_public": True,
            "is_kokoro": True,
            "lang": lang_of(voice),
            "status": "completed",
            "job_start_time": now,
            "job_end_time": now,
            "hf_repo": HF_REPO,
        })
    return docs


def ensure_default_models(db) -> int:
    """Registra las voces stock si faltan. Devuelve cuantas creo."""
    admin = db["users"].find_one({"name": "admin"})
    if not admin:
        print("[INIT] sin admin: no se crean modelos por defecto")
        return 0

    existing = {
        doc["file_tts_url"]
        for doc in db["models"].find({"is_kokoro": True}, {"file_tts_url": 1})
    }

    created = 0
    for doc in default_models(admin["users_id"]):
        if doc["file_tts_url"] in existing:
            continue
        result = db["models"].insert_one(doc)
        db["masks"].insert_one({
            "masks_id": str(uuid.uuid4()),
            "object_id": doc["models_id"],
        })
        created += 1
    if created:
        print(f"[INIT] modelos por defecto creados: {created}")
    return created
