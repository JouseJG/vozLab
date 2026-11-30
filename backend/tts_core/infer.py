#!/usr/bin/env python3
"""
Sintesis de voz Kokoro (libreria + CLI).

Uso como libreria:
    from infer import synthesize
    audio, sr = synthesize("Hola mundo", voice="export/es_mi_voz")
    sf.write("fuente.wav", audio, sr)

CLI: ver argparse de abajo.
"""

from pathlib import Path

import numpy as np

SAMPLE_RATE = 24000

# Prefijos ISO 639-1 de las voces stock de Kokoro
ISO_LANGS = "abefhijoprsvzdg"

_PIPELINES: dict[str, object] = {}


def load_voice(voice: str | Path) -> tuple[object, str, str | None]:
    """Carga una voz: nombre stock, .pt suelto o voice card (carpeta).

    Devuelve (voz, idioma, pesos_finetuned | None).
    La voice card es una carpeta con voice.pt + voice.json:
        {"language": "e", "weights": "kokoro-finetuned.pth"}
    """
    pack = Path(str(voice))
    if pack.is_dir():
        import json

        meta = json.loads((pack / "voice.json").read_text(encoding="utf-8"))
        import torch

        tensor = torch.load(pack / "voice.pt", map_location="cpu", weights_only=True)
        return tensor, meta["language"], meta.get("weights")
    if pack.suffix == ".pt" and pack.is_file():
        import torch

        return torch.load(pack, map_location="cpu", weights_only=True), "a", None
    return str(pack), str(pack)[0], None


def _get_pipeline(lang: str, weights: str | None, repo_id: str = "hexgrad/Kokoro-82M") -> object:
    key = f"{lang}:{repo_id}" if weights is None else f"{lang}:{weights}"
    if key not in _PIPELINES:
        from kokoro import KModel, KPipeline

        if weights:
            w = Path(weights)
            model = KModel(config=str(w.parent / "config.json"), model=str(w))
        else:
            model = KModel(repo_id=repo_id)
        _PIPELINES[key] = KPipeline(lang_code=lang, model=model, repo_id=repo_id)
    return _PIPELINES[key]


def _split_pattern(split: str) -> str | None:
    """Traduce el 'split' de la API al regex split_pattern de KPipeline."""
    return {
        "": None,           # no partir nada
        "+p": r"\n+",       # por parrafos
        "+punc": r"[.!?;:]+",  # por puntuacion fuerte
        "+|": r"\|",        # por barras del texto
        "+p|": r"\n+|\|",   # parrafos + barras
    }.get(split, r"\n+")


def synthesize(
    text: str,
    voice: str | Path,
    speed: float = 1.0,
    split: str = "+p",
    vektor=None,
    phonemes: str | None = None,
    pitch_shift: float = 0.0,
    lang: str | None = None,
    weights: str | None = None,
    repo_id: str = "hexgrad/Kokoro-82M",
) -> tuple[np.ndarray, int]:
    """Genera audio (float32 mono) + sample rate.

    voice puede ser:
      - nombre stock Kokoro (ej. "af_heart")
      - .pt de voicepack entrenado
      - carpeta voice card (voice.json + voice.pt [+ kokoro-finetuned.pth])
      - tensor torch con el voicepack (la API lo baja de MinIO)

    lang/weights/repo_id: forzar idioma, pesos finetuneados o repo HF.
    Si voice es un path a una voice card, se leen de ahi.

    Ajustes:
      - speed: velocidad de locucion (0.5 - 2.0)
      - split: como parte el texto ("", "+p", "+punc", "+|", "+p|")
      - vektor: tensor/vecor de estilo custom [510,256] que sustituye a la voz
      - phonemes: IPA ya fonemizado -> bypass del G2P (generate_from_tokens)
      - pitch_shift: semitonos (-5..+5), post-proceso con librosa
    """
    if lang is None or weights is None:
        voz, guessed_lang, guessed_weights = load_voice(voice)
        lang = lang or guessed_lang
        weights = weights if weights is not None else guessed_weights
    else:
        voz = voice

    pipe = _get_pipeline(lang, weights, repo_id)

    if vektor is not None:
        import torch

        tensor = vektor if hasattr(vektor, "shape") else torch.tensor(vektor, dtype=torch.float32)
        voz = tensor.to(getattr(pipe.model, "device", "cpu"))

    if phonemes:
        results = pipe.generate_from_tokens(phonemes, voice=voz, speed=speed)
    else:
        results = pipe(text, voice=voz, speed=speed, split_pattern=_split_pattern(split))

    chunks = []
    for r in results:
        audio = getattr(r, "audio", None)
        if audio is not None:
            chunks.append(audio.detach().cpu().numpy())
    audio = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)

    if audio.size == 0:
        return audio, SAMPLE_RATE
    if pitch_shift:
        import librosa

        audio = librosa.effects.pitch_shift(audio.astype(np.float32), sr=SAMPLE_RATE, n_steps=pitch_shift)
    return audio, SAMPLE_RATE


def _split_pattern(split: str) -> str | None:
    """Traduce el 'split' de la API al regex split_pattern de KPipeline."""
    return {
        "": None,
        "+p": r"\n+",
        "+punc": r"[.!?;:]+",
        "+|": r"\|",
        "+p|": r"\n+|\|",
    }.get(split, r"\n+")


def synth_many(
    text: str,
    voices: list[str],
    out_dir: Path,
    speed: float = 1.0,
    split: str = "+p",
    vektor: list[float] | None = None,
    phonemes: str | None = None,
    pitch_shift: float = 0.0,
) -> list[Path]:
    """Genera un wav por voz dentro de out_dir. Devuelve rutas."""
    import soundfile as sf

    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, v in enumerate(voices):
        audio, sr = synthesize(text, v, speed=speed, split=split, vektor=vektor,
                               phonemes=phonemes, pitch_shift=pitch_shift)
        if audio.size == 0:
            continue
        path = out_dir / f"{v.replace('/', '_')}_{i:03d}.wav"
        sf.write(path, audio, sr)
        paths.append(path)
    return paths


if __name__ == "__main__":
    import argparse
    import soundfile as sf

    p = argparse.ArgumentParser(description="Inferencia Kokoro")
    p.add_argument("-t", "--text")
    p.add_argument("--text-file", type=Path)
    p.add_argument("-v", "--voices", default="af_sara", help="voz o lista separada por comas")
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--split", default="+p", help="division: (nada), +p, +punc, +|, +p|")
    p.add_argument("--vektor", type=Path, help=".pt con vector de estilo custom")
    p.add_argument("--phonemes", help="IPA ya fonemizado (bypass G2P; max 510 chars)")
    p.add_argument("--pitch", type=float, default=0.0, help="semotonos (-5..+5)")
    p.add_argument("-o", "--output", type=Path, default=Path("output.wav"))
    args = p.parse_args()

    if not args.text and not args.text_file and not args.phonemes:
        p.error("indica -t, --text-file o --phonemes")
    if args.text_file:
        args.text = args.text_file.read_text(encoding="utf-8").strip()

    vektor = None
    if args.vektor:
        import torch

        vektor = torch.load(args.vektor, map_location="cpu", weights_only=True)

    voices = [v.strip() for v in args.voices.split(",") if v.strip()]
    kwargs = dict(speed=args.speed, split=args.split, vektor=vektor,
                  phonemes=args.phonemes, pitch_shift=args.pitch)
    if len(voices) > 1 or args.output.is_dir() or args.output.suffix == "":
        for path in synth_many(args.text, voices, args.output, **kwargs):
            print(f"[OK] {path}")
    else:
        audio, sr = synthesize(args.text or "", voices[0], **kwargs)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        sf.write(args.output, audio, sr)
        print(f"[OK] {args.output}  ({len(audio) / sr:.2f}s)")
