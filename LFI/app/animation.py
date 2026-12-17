"""Scénario d'animation SVG — la réponse de l'IA en diaporama.

L'IA scénariste découpe l'article en 14-20 scènes (hero, chiffre, dialogue,
citation, image, fin) calibrées pour ~10 minutes. Garantie non-vide : si le
scénario LLM échoue, un scénario local est monté depuis l'article et ses
sections — l'animation n'est jamais vide.
"""
from __future__ import annotations

import json
import re

from . import agents, config
from .db import db, log_event
from .dispatcher import dispatcher, extract_json

DUREE_CIBLE = config.ANIMATION_SECONDS
TYPES = ("hero", "chiffre", "dialogue", "citation", "image", "fin")


def _first_sentences(text: str, n: int, size: int = 220) -> str:
    parts = re.split(r"(?<=[.!?])\s+", re.sub(r"[#*\[\]]", "", text or ""))
    return " ".join(p for p in parts if p.strip())[:size]


async def _scenario_llm(run_id: int, question: str, article: str) -> dict:
    raw, _key = await dispatcher.call(
        [{"role": "system", "content": agents.MAITRE_ANIM.format(
            voix=config.VOIX_EDITORIALE, question=question[:1200],
            article=article[:30000])},
         {"role": "user", "content": "Écris le scénario de l'animation."}],
        max_tokens=3500, temperature=0.7)
    data = extract_json(raw)
    if not isinstance(data, dict) or not isinstance(data.get("scenes"), list):
        raise ValueError("scénario illisible ou sans scènes")
    return _sanitize(data)


def _sanitize(data: dict) -> dict:
    scenes = []
    total = 0
    for s in data.get("scenes", [])[:config.ANIMATION_SCENES_MIN * 2]:
        if not isinstance(s, dict):
            continue
        typ = str(s.get("type", "")).strip().lower()
        if typ not in TYPES:
            continue
        try:
            duree = max(8, min(60, int(s.get("duree", 20))))
        except (TypeError, ValueError):
            duree = 20
        scene = {"type": typ, "duree": duree}
        for field in ("kicker", "titre", "sous_titre", "chiffre", "legende",
                      "orateur", "texte", "citation", "auteur", "image"):
            if s.get(field):
                scene[field] = str(s[field])[:400]
        if typ == "dialogue":
            scene["orateur"] = "MANON" if str(s.get("orateur", "")).upper().startswith("M") else "LÉO"
        scenes.append(scene)
        total += duree
    if len(scenes) < 3:
        raise ValueError(f"scénario trop pauvre : {len(scenes)} scène(s)")
    factor = DUREE_CIBLE / total if total else 1.0
    if 0.5 <= factor <= 2.0:
        for s in scenes:
            s["duree"] = max(8, round(s["duree"] * factor))
    return {"titre": str(data.get("titre", ""))[:200], "scenes": scenes}


def _scenario_fallback(run_id: int) -> dict:
    """Montage local : l'animation n'est jamais vide, même sans LLM."""
    run = db().execute("SELECT question, article FROM runs WHERE id = ?",
                       (run_id,)).fetchone()
    question = run["question"]
    titre, chapeau, corps = question, "", ""
    if run["article"]:
        try:
            art = json.loads(run["article"])
            titre = art.get("titre") or titre
            chapeau = art.get("chapeau", "")
            corps = art.get("article", "")
        except Exception:  # noqa: BLE001
            corps = run["article"] or ""
    sections = db().execute(
        "SELECT title, content FROM sections WHERE run_id = ? AND content != ''"
        " ORDER BY n", (run_id,)).fetchall()
    scenes: list[dict] = [
        {"type": "hero", "kicker": "LFI 2027", "titre": titre[:120],
         "sous_titre": _first_sentences(chapeau, 2) or question[:160], "duree": 25}]
    for i, sec in enumerate(sections):
        if i % 2 == 0:
            scenes.append({"type": "dialogue", "orateur": "LÉO" if i % 4 == 0 else "MANON",
                           "texte": _first_sentences(sec["content"], 2), "duree": 20})
        else:
            scenes.append({"type": "citation",
                           "citation": _first_sentences(sec["content"], 1, 180),
                           "auteur": sec["title"][:60], "duree": 20})
    if not sections:
        scenes.append({"type": "dialogue", "orateur": "LÉO",
                       "texte": _first_sentences(corps, 2) or question, "duree": 20})
    scenes.append({"type": "fin", "texte": "LFI 2027 — intelligence multi-agents",
                   "duree": 15})
    return _sanitize({"titre": titre, "scenes": scenes})


async def generate_for_run(run_id: int) -> dict:
    run = db().execute("SELECT question, article FROM runs WHERE id = ?",
                       (run_id,)).fetchone()
    if not run:
        return {}
    article = ""
    if run["article"]:
        try:
            art = json.loads(run["article"])
            article = art.get("article", "")
        except Exception:  # noqa: BLE001
            article = run["article"]
    try:
        scenario = await _scenario_llm(run_id, run["question"], article)
        source = "IA scénariste"
    except Exception as exc:  # noqa: BLE001
        scenario = _scenario_fallback(run_id)
        source = f"montage local ({str(exc)[:100]})"
        log_event(run_id, "SCÉNARISTE", f"Scénario LLM indisponible — {source}", "warn")
    total = sum(s["duree"] for s in scenario["scenes"])
    db().execute(
        "UPDATE runs SET animation = ?, status = 'anim_ready',"
        " phase = 'animation prête' WHERE id = ?",
        (json.dumps(scenario, ensure_ascii=False), run_id))
    db().commit()
    log_event(run_id, "SCÉNARISTE",
              f"Animation : {len(scenario['scenes'])} scènes, ~{total // 60} min "
              f"{total % 60} s — {source}", "ok")
    return scenario


def scenario_of(run_id: int) -> dict | None:
    row = db().execute("SELECT animation FROM runs WHERE id = ?",
                       (run_id,)).fetchone()
    if not row or not row["animation"]:
        return None
    try:
        data = json.loads(row["animation"])
    except Exception:  # noqa: BLE001
        return None
    return data if isinstance(data, dict) and data.get("scenes") else None
