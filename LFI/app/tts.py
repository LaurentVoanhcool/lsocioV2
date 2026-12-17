"""Émission audio 10 minutes — TTS 100 % local avec Piper.

Zéro clé, zéro cloud : Piper (piper-tts, pip) + voix françaises téléchargées
une fois par le lfi.bat dans tts/voices/. LÉO = voix masculine (upmc),
MANON = voix féminine (siwis). Chaque scène du scénario est synthétisée en
WAV ; le player joue le son de la scène et la garde à l'écran tant que la
voix parle. Garantie de chaîne : sans Piper ni voix, l'émission est sautée
proprement (événement journalisé), l'animation reste utilisable.
"""
from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

from . import config
from .db import db, log_event

VOICE_DIR = Path(config.BASE_DIR) / "tts" / "voices"
VOICES = {"LÉO": "fr_FR-upmc-medium",      # Pierre — voix masculine
          "MANON": "fr_FR-siwis-medium",   # Siwis — voix féminine
          "NARRATEUR": "fr_FR-upmc-medium"}
GAP_S = 0.8

sys_exec = Path(sys.executable)


def piper_available() -> bool:
    try:
        import piper  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def voice_for(speaker: str) -> str:
    return VOICES.get(speaker, VOICES["NARRATEUR"])


def voice_file(speaker: str) -> Path | None:
    name = voice_for(speaker)
    p = VOICE_DIR / f"{name}.onnx"
    return p if p.exists() else None


def spoken_text(scene: dict) -> str:
    t = scene.get("type", "")
    if t == "hero":
        txt = " ".join(filter(None, [scene.get("kicker", ""),
                                     scene.get("titre", ""),
                                     scene.get("sous_titre", "")]))
    elif t == "chiffre":
        txt = scene.get("legende", "")
    elif t == "dialogue":
        txt = scene.get("texte", "")
    elif t == "citation":
        txt = " ".join(filter(None, [scene.get("citation", ""),
                                     f"de {scene['auteur']}" if scene.get("auteur") else ""]))
    elif t == "image":
        txt = scene.get("titre", "")
    else:
        txt = scene.get("texte", "")
    txt = re.sub(r"#+\s*", "", txt or "")
    txt = re.sub(r"[*_`\[\]]", "", txt)
    return re.sub(r"\s+", " ", txt).strip()


def _synthesize_sync(text: str, speaker: str, out: Path) -> bool:
    model = voice_file(speaker)
    if not model or not text:
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            [str(sys_exec), "-m", "piper", "--model", str(model),
             "--output_file", str(out)],
            input=text.encode("utf-8"), capture_output=True, timeout=120)
        return proc.returncode == 0 and out.exists() and out.stat().st_size > 1000
    except Exception:  # noqa: BLE001
        return False


async def synthesize(text: str, speaker: str, out: Path) -> bool:
    return await asyncio.to_thread(_synthesize_sync, text, speaker, out)


def duration_of(wav: Path) -> float:
    try:
        with wave.open(str(wav), "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:  # noqa: BLE001
        return 0.0


def existing(run_id: int) -> dict | None:
    row = db().execute("SELECT audio_path FROM runs WHERE id = ?",
                       (run_id,)).fetchone()
    if not row or not row["audio_path"]:
        return None
    try:
        data = json.loads(row["audio_path"])
    except Exception:  # noqa: BLE001
        return None
    return data if isinstance(data, dict) and data.get("scenes") else None


async def generate_for_run(run_id: int) -> dict | None:
    if existing(run_id):
        return existing(run_id)
    row = db().execute("SELECT animation FROM runs WHERE id = ?",
                       (run_id,)).fetchone()
    if not row or not row["animation"]:
        return None
    scenario = json.loads(row["animation"])
    scenes = scenario.get("scenes", [])

    if not piper_available():
        log_event(run_id, "RÉGIE SON",
                  "Piper non installé — émission audio sautée (relance lfi.bat "
                  "pour l'installer automatiquement)", "warn")
        return None
    missing = [v for v in VOICES.values() if not (VOICE_DIR / f"{v}.onnx").exists()]
    if missing:
        log_event(run_id, "RÉGIE SON",
                  f"Voix manquantes : {', '.join(missing)} — relance lfi.bat "
                  "(téléchargement local automatique, sans clé)", "warn")
        return None

    out_dir = Path(config.MEDIA_DIR) / "audio" / f"run{run_id}"
    entries = []
    for i, scene in enumerate(scenes):
        text = spoken_text(scene)
        if not text:
            continue
        speaker = scene.get("orateur", "NARRATEUR")
        out = out_dir / f"scene_{i:03d}.wav"
        ok = await synthesize(text, speaker, out)
        if ok:
            entries.append({"i": i, "path": f"audio/run{run_id}/{out.name}",
                            "speaker": speaker, "dur": round(duration_of(out), 2),
                            "texte": text[:300]})
            log_event(run_id, "RÉGIE SON",
                      f"Scène {i + 1} enregistrée ({speaker}, "
                      f"{duration_of(out):.1f} s)")
        else:
            log_event(run_id, "RÉGIE SON",
                      f"Scène {i + 1} non synthétisée — continuons sans elle", "warn")
    if not entries:
        log_event(run_id, "RÉGIE SON", "Aucune scène synthétisée", "warn")
        return None
    total = round(sum(e["dur"] + GAP_S for e in entries), 1)
    data = {"tts": "piper local", "gap_s": GAP_S, "total": total, "scenes": entries}
    db().execute(
        "UPDATE runs SET audio_path = ?, status = 'audio_ready',"
        " phase = 'émission prête' WHERE id = ?",
        (json.dumps(data, ensure_ascii=False), run_id))
    db().commit()
    log_event(run_id, "RÉGIE SON",
              f"Émission prête : {len(entries)} scènes sonorisées, "
              f"~{int(total // 60)} min {int(total % 60)} s", "ok")
    return data
