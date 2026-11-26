#!/usr/bin/env python3
"""Entrena una voz Kokoro a partir de un modelo base (hidude562/kokoro-finetune).

Uso:
    python train_voice.py --wav-dir data/mi_voz --out runs/mi_voz
    python train_voice.py --export runs/mi_voz
"""

import argparse
import subprocess
import sys
from pathlib import Path


def sh(cmd: list[str], cwd: Path) -> None:
    print("  $", " ".join(cmd))
    if subprocess.run(cmd, cwd=cwd).returncode != 0:
        sys.exit(f"[ERROR] fallo: {' '.join(cmd)}")


def ensure_repo(repo: Path) -> Path:
    if not (repo / "train.py").exists():
        subprocess.run(["git", "clone", "--depth", "1",
                        "https://github.com/hidude562/kokoro-finetune", str(repo)], check=True)
    return repo


def export_voice(repo: Path, run: Path, out: Path, lang: str = "a") -> None:
    ckpt = sorted(run.glob("ckpt_best.pt")) or sorted(run.glob("*.pt"))
    if not ckpt:
        sys.exit(f"[ERROR] no hay checkpoint en {run}")
    pack = out / run.name
    sh(["python", "export_voice.py", "--ckpt", str(ckpt[0]), "--out", str(pack)], repo)
    import json

    (pack / "voice.json").write_text(json.dumps(
        {"language": lang, "weights": str(pack / "kokoro-finetuned.pth")}))
    (pack / "config.json").write_text('{"sample_rate": 24000}')
    print(f"[OK] voice card en {pack}")


def prepare(repo: Path, wav_dir: Path, data: Path, f0_dir: Path | None = None) -> None:
    wavs = list(wav_dir.rglob("*.wav"))
    if not wavs:
        sys.exit(f"[ERROR] no hay WAVs en {wav_dir}")
    print(f"[INFO] {len(wavs)} WAVs")
    sh(["python", "prepare_data.py", "--wav-dir", str(wav_dir), "--out", str(data), "--stage", "all"], repo)
    if f0_dir:
        sh(["python", "extract_pitch.py", "--manifest", str(data / "manifest.jsonl"),
            "--wav-dir", str(wav_dir), "--out", str(f0_dir)], repo)


def train(repo: Path, args) -> None:
    data = args.out / "data"
    data.mkdir(parents=True, exist_ok=True)

    if args.speaker_check:
        sh(["python", "speaker_check.py", "--wav-dir", str(args.wav_dir), "--out", str(data)], repo)
        print("[INFO] revisa data/speaker_report.json para elegir --init-voice")

    if not args.skip_prepare:
        prepare(repo, args.wav_dir, data, args.f0_dir)

    cmd = ["python", "train.py",
           "--manifest", str(data / "manifest.jsonl"),
           "--wav-dir", str(args.wav_dir),
           "--out", str(args.out),
           "--init-voice", args.init_voice,
           "--steps", str(args.steps),
           "--grad-accum", str(args.grad_accum),
           "--max-frames", str(args.max_frames)]
    if args.f0_dir:
        cmd += ["--f0-dir", str(args.f0_dir)]
    if args.adv:
        cmd.append("--adv")
    if args.dry_run:
        print("[DRY-RUN]", " ".join(cmd))
        return
    sh(cmd, repo)
    print(f"\n[OK] voz entrenada en {args.out}")
    print("[INFO] exporta: python train_voice.py --export", args.out)


def main() -> None:
    p = argparse.ArgumentParser(description="Finetune Kokoro (voz custom)")
    p.add_argument("--wav-dir", type=Path, help="carpeta con WAVs de la voz")
    p.add_argument("--out", type=Path, help="carpeta del run")
    p.add_argument("--repo", type=Path, default=Path("kokoro-finetune"))
    p.add_argument("--init-voice", default="af_heart", help="voz stock de partida")
    p.add_argument("--steps", type=int, default=4000)
    p.add_argument("--grad-accum", type=int, default=8)
    p.add_argument("--max-frames", type=int, default=160, help="limite VRAM (8GB: 160)")
    p.add_argument("--f0-dir", type=Path, help="carpeta F0/N (mejora calidad)")
    p.add_argument("--adv", action="store_true", help="discriminador adversarial")
    p.add_argument("--speaker-check", action="store_true", help="analizar voz antes")
    p.add_argument("--skip-prepare", action="store_true", help="manifest ya generado")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--export", type=Path, help="solo exportar voicepack de un run")
    p.add_argument("--export-dir", type=Path, default=Path("export"))
    p.add_argument("--lang", default="a", help="idioma de la voice card (prefijo ISO)")
    args = p.parse_args()

    repo = ensure_repo(args.repo)
    if args.export:
        export_voice(repo, args.export, args.export_dir, args.lang)
    elif args.wav_dir and args.out:
        train(repo, args)
    else:
        p.error("--wav-dir + --out (o --export RUN)")


if __name__ == "__main__":
    main()
