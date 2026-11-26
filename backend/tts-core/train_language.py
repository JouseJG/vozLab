#!/usr/bin/env python3
"""Entrena un idioma nuevo para Kokoro con KikiRi-TTS (semidark/kikiri-tts).

Uso:
    python train_language.py --lang de --lang-name deutsch \
        --wav-dir data/de --text-file data/de.txt --base-weights pesos/kokoro-v1_0.pth
    python train_language.py --lang de --lang-name deutsch --setup-only
"""

import argparse
import subprocess
import sys
from pathlib import Path

# del TRAINING_GUIDE.md: pesos HF -> checkpoint StyleTTS2
CONVERT = """
import torch
raw = torch.load({src!r}, map_location="cpu", weights_only=False)
strip = lambda sd: {{k.replace("module.", ""): v for k, v in sd.items()}}
torch.save({{"net": {{p: strip(raw[p]) for p in
    ("bert", "bert_encoder", "predictor", "text_encoder", "decoder")}}}}, {dst!r})
"""

SMOKE = """
from kokoro_symbols import symbols, dicts
assert len(symbols) == 178
assert dicts["\\u00e7"] == 78 and dicts["\\u02a6"] == 20 and dicts["\\u02d0"] == 158
"""

FILELIST = """
from pathlib import Path
from misaki import espeak
g2p = espeak.EspeakG2P(language={lang!r})
wavs = sorted(Path({wav_dir!r}).rglob("*.wav"))
texts = [t for t in Path({text_file!r}).read_text(encoding="utf-8").splitlines() if t.strip()]
assert len(wavs) == len(texts), f'{{len(wavs)}} WAVs vs {{len(texts)}} textos'
with open({out!r}, "w", encoding="utf-8") as f:
    for wav, text in zip(wavs, texts):
        ph, _ = g2p(text)
        f.write(f"{{wav.resolve()}}|{{ph.replace(chr(0x28e), 'y')}}|default\\n")
"""


def sh(cmd: list[str], cwd: Path) -> None:
    print("  $", " ".join(str(c) for c in cmd))
    if subprocess.run(cmd, cwd=cwd).returncode != 0:
        sys.exit(f"[ERROR] fallo: {' '.join(str(c) for c in cmd)}")


def ensure_repo(repo: Path) -> Path:
    if not (repo / "pyproject.toml").exists():
        subprocess.run(["git", "clone", "--recurse-submodules", "--depth", "1",
                        "https://github.com/semidark/kikiri-tts", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "submodule", "update", "--init", "--recursive"], check=True)
    return repo


def convert_base(repo: Path, weights: Path) -> None:
    base = repo / "kokoro_base.pth"
    if not base.exists():
        (repo / "_convert.py").write_text(CONVERT.format(src=str(weights.resolve()), dst=str(base)))
        sh(["uv", "run", "python", "_convert.py"], repo)


def prepare_filelist(repo: Path, lang: str, wav_dir: Path, text_file: Path, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    (repo / "_filelist.py").write_text(
        FILELIST.format(lang=lang, wav_dir=str(wav_dir), text_file=str(text_file), out=str(out)))
    sh(["uv", "run", "python", "_filelist.py"], repo)


def write_config(repo: Path, lang_name: str) -> Path:
    """Clon de config_german_ft.yml renombrado. Revisa claves top-level."""
    config = repo / "configs" / f"config_{lang_name}_ft.yml"
    if not config.exists():
        src = repo / "configs" / "config_german_ft.yml"
        config.write_text(src.read_text().replace("deutsch", lang_name))
        print(f"[WARN] config generada: {config}")
        print("[WARN] revisa claves top-level: batch_size, epochs_1st, save_freq, "
              "pretrained_model, load_only_params")
    return config


def build_alignment(repo: Path) -> None:
    ext = repo / "StyleTTS2" / "monotonic_align"
    if not list(ext.glob("*.so")):
        subprocess.run(["git", "clone", "https://github.com/resemble-ai/monotonic_align.git", str(ext)], check=True)
        sh(["python", "setup.py", "build_ext", "--inplace"], ext)


def train_stages(repo: Path, config: Path) -> None:
    style = repo / "StyleTTS2"
    sh(["uv", "run", "accelerate", "launch", "train_first.py", "--config_path", str(config)], style)
    sh(["uv", "run", "accelerate", "launch", "train_second.py", "--config_path", str(config)], style)
    return style


def extract_voicepack(repo: Path, style: Path, lang: str, lang_name: str, wav_dir: Path | None) -> None:
    ckpts = sorted((style / "logs" / lang_name).glob("epoch_2nd_*.pth"))
    if not ckpts:
        sys.exit("[ERROR] no hay checkpoint de etapa 2")
    pack = repo / "voices" / f"{lang}_{lang_name}.pt"
    pack.parent.mkdir(exist_ok=True)
    sh(["uv", "run", "python", "scripts/extract_voicepack.py",
        "--model", str(ckpts[-1]), "--audio-dir", str(wav_dir or Path(".")), "--output", str(pack)], repo)
    print(f"\n[OK] idioma '{lang}' entrenado")
    print(f"[INFO] voicepack: {pack}")


def setup(repo: Path, args) -> Path:
    """Pasos 1-4 del guia: clonar, sync, pesos base, filelist, config, smoke test."""
    sh(["uv", "sync"], repo)

    if args.base_weights:
        convert_base(repo, args.base_weights)

    filelist = args.transcript or repo / "logs" / f"{args.lang_name}.txt"
    if not args.transcript and args.wav_dir and args.text_file:
        prepare_filelist(repo, args.lang, args.wav_dir, args.text_file, filelist)
    elif not filelist.exists():
        sys.exit("[ERROR] indica --wav-dir + --text-file (o --transcript)")

    config = write_config(repo, args.lang_name)

    (repo / "_smoke.py").write_text(SMOKE)
    sh(["uv", "run", "python", "_smoke.py"], repo)
    print("[OK] smoke test: 178 simbolos Kokoro")
    return config


def main() -> None:
    p = argparse.ArgumentParser(description="Entrenar idioma Kokoro (KikiRi-TTS)")
    p.add_argument("--lang", required=True, help="codigo espeak (de, fr, es...)")
    p.add_argument("--lang-name", required=True, help="nombre del run (deutsch, espanol...)")
    p.add_argument("--wav-dir", type=Path, help="WAVs mono 24kHz 16-bit (2-30s)")
    p.add_argument("--text-file", type=Path, help="corpus: 1 linea por WAV")
    p.add_argument("--transcript", type=Path, help="lista |IPA| ya preparada")
    p.add_argument("--base-weights", type=Path, help="kokoro-v1_0.pth de HF")
    p.add_argument("--repo", type=Path, default=Path("kikiri-tts"))
    p.add_argument("--setup-only", action="store_true", help="solo pasos 1-4")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    repo = ensure_repo(args.repo)
    config = setup(repo, args)

    if args.setup_only or args.dry_run:
        print("[OK] setup completado")
        return

    build_alignment(repo)
    style = train_stages(repo, config)
    extract_voicepack(repo, style, args.lang, args.lang_name, args.wav_dir)


if __name__ == "__main__":
    main()
