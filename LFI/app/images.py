"""Génération d'images via Agnes (endpoint images/generations, b64_json).

Règles : bascule sur une autre clé à chaque échec, plusieurs rounds si toutes
échouent, échec final silencieux — une image manquante ne bloque jamais le run.
Direction artistique IA SUPER TIME MAGAZINE : l'IA choisit d'abord comment TIME
aurait traité la question et quel artiste sait la traiter, puis génère la
couverture et les images intérieures dans cette fusion de styles. Garantie
non-vide : couverture SVG locale (flat design LFI) si aucune image n'aboutit.
"""
from __future__ import annotations

import base64
import asyncio
import json
import time
import uuid
from pathlib import Path

import httpx

from . import agents, config
from .db import db, log_event
from .dispatcher import dispatcher


def _normalize(path: str) -> str:
    """Compat anciennes lignes : 'media/images/…' -> 'images/…'."""
    return path[len("media/"):] if path.startswith("media/") else path


async def _one_image(http: httpx.AsyncClient, key, prompt: str) -> bytes | None:
    resp = await http.post(
        f"{config.AGNES_BASE}/images/generations",
        json={"model": config.IMAGE_MODEL, "prompt": prompt[:1000],
              "n": 1, "size": "1024x1024", "response_format": "b64_json"},
        headers={"Authorization": f"Bearer {key.api_key}"})
    if resp.status_code == 429:
        await asyncio.sleep(5)
        return None
    if resp.status_code >= 400:
        raise RuntimeError(f"HTTP {resp.status_code} : {(resp.text or '')[:150]}")
    b64 = (resp.json().get("data") or [{}])[0].get("b64_json", "")
    return base64.b64decode(b64) if b64 else None


async def generate(run_id: int, briefs: list[tuple[str, str]]) -> int:
    """briefs = [(section, prompt_image), ...]. Retourne le nombre d'images créées."""
    keys = await dispatcher.refresh()
    if not keys:
        log_event(run_id, "ILLUSTRATEUR", "Aucune clé API : images ignorées", "warn")
        return 0
    out_dir = Path(config.MEDIA_DIR) / "images" / f"run{run_id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    conn = db()
    n = 0
    async with httpx.AsyncClient(timeout=120.0) as http:
        for section, prompt in briefs:
            png = None
            for round_i in range(config.IMAGE_ROUNDS):
                if round_i:
                    await asyncio.sleep(config.CALL_ROUND_DELAY)
                for offset in range(len(keys)):
                    key = keys[(n + offset) % len(keys)]
                    try:
                        png = await _one_image(http, key, prompt)
                        break
                    except Exception as exc:  # noqa: BLE001 — clé suivante
                        log_event(run_id, "ILLUSTRATEUR",
                                  f"Clé {key.label or key.key_id} en échec pour"
                                  f" « {section} » : {str(exc)[:100]}", "warn")
                if png:
                    break
            if png:
                name = f"{section}_{int(time.time())}_{uuid.uuid4().hex[:6]}.png"
                (out_dir / name).write_bytes(png)
                rel = f"images/run{run_id}/{name}"
                conn.execute(
                    "INSERT INTO images(run_id, section, path, prompt)"
                    " VALUES (?, ?, ?, ?)",
                    (run_id, section, rel, prompt[:300]))
                conn.commit()
                n += 1
                log_event(run_id, "ILLUSTRATEUR",
                          f"Image générée pour « {section} »")
            else:
                log_event(run_id, "ILLUSTRATEUR",
                          f"Image « {section} » indisponible après"
                          f" {config.IMAGE_ROUNDS} rounds", "warn")
    return n


def for_run(run_id: int) -> dict[str, str]:
    """section -> chemin relatif (servi sous /media/)."""
    rows = db().execute(
        "SELECT section, path FROM images WHERE run_id = ? ORDER BY id",
        (run_id,)).fetchall()
    out: dict[str, str] = {}
    for r in rows:
        out.setdefault(r["section"], _normalize(r["path"]))
    return out


async def plan_images(run_id: int, question: str, article: str) -> dict:
    """La direction artistique répond aux deux questions : TIME ? quel artiste ?"""
    from .dispatcher import dispatcher, extract_json
    raw, _key = await dispatcher.call(
        [{"role": "system", "content": agents.MAITRE_IMAGES.format(
            voix=config.VOIX_EDITORIALE, question=question[:1500],
            article=article[:4000])},
         {"role": "user", "content": "Conçois la direction artistique."}],
        max_tokens=1200, temperature=0.7)
    data = extract_json(raw)
    if not isinstance(data, dict) or not str(data.get("couverture", {}).get("prompt", "")).strip():
        raise ValueError("plan images illisible ou sans couverture")
    imgs = []
    for im in (data.get("images") or [])[:3]:
        if isinstance(im, dict) and str(im.get("prompt", "")).strip():
            imgs.append({"section": str(im.get("section", ""))[:60] or "interieur",
                         "prompt": str(im["prompt"])[:900]})
    return {"artiste": str(data.get("artiste", ""))[:300],
            "traitement_time": str(data.get("traitement_time", ""))[:500],
            "couverture": {"kicker": str(data["couverture"].get("kicker", ""))[:60],
                           "titre": str(data["couverture"].get("titre", ""))[:160],
                           "prompt": str(data["couverture"]["prompt"])[:900]},
            "images": imgs}


def svg_cover(run_id: int, kicker: str, title: str, artist: str) -> str:
    """Couverture de secours 100 % locale : flat design LFI, codes TIME."""
    import html as _html
    from pathlib import Path as _Path
    kicker = _html.escape(kicker.upper()) or "LFI 2027"
    title = _html.escape(title) or "Sans titre"
    artist = _html.escape(artist[:70])
    svg = f"""<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 800'>
<rect width='800' height='800' fill='#FAF6EF'/>
<circle cx='620' cy='160' r='110' fill='#FFCC00'/>
<path d='M0 560c130-90 260-90 400 0s270 90 400 0v240H0z' fill='#E4032E'/>
<path d='M0 660c130-70 260-70 400 0s270 70 400 0v140H0z' fill='#12233D'/>
<rect x='60' y='70' width='200' height='52' rx='8' fill='#E4032E'/>
<text x='160' y='106' font-family='Arial Black,Arial' font-size='30' font-weight='900'
 fill='#FFFDF7' text-anchor='middle' letter-spacing='4'>{kicker}</text>
<text x='60' y='250' font-family='Georgia,serif' font-size='52' font-weight='700'
 fill='#12233D'>{title[:30]}</text>
<text x='60' y='310' font-family='Georgia,serif' font-size='52' font-weight='700'
 fill='#12233D'>{title[30:60]}</text>
<text x='60' y='370' font-family='Georgia,serif' font-size='52' font-weight='700'
 fill='#12233D'>{title[60:90]}</text>
<text x='60' y='440' font-family='Arial' font-size='22' fill='#5B5648'
 font-style='italic'>dans le style de {artist}</text>
<text x='60' y='760' font-family='Arial' font-size='20' fill='#FFFDF7'
 letter-spacing='3'>IA SUPER TIME MAGAZINE · LFI 2027</text>
</svg>"""
    out_dir = Path(config.MEDIA_DIR) / "images" / f"run{run_id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    name = "couverture_secours.svg"
    (out_dir / name).write_text(svg, encoding="utf-8")
    rel = f"images/run{run_id}/{name}"
    conn = db()
    exists = conn.execute("SELECT 1 FROM images WHERE run_id = ? AND section = 'couverture'",
                          (run_id,)).fetchone()
    if not exists:
        conn.execute(
            "INSERT INTO images(run_id, section, path, prompt) VALUES (?, ?, ?, ?)",
            (run_id, "couverture", rel, "couverture SVG locale (flat design LFI)"))
    conn.commit()
    return rel


async def generate_for_run(run_id: int) -> dict:
    """Plan de la direction artistique + génération multi-clés + garantie une."""
    row = db().execute("SELECT question, article FROM runs WHERE id = ?",
                       (run_id,)).fetchone()
    if not row:
        return {}
    question = row["question"]
    article = ""
    if row["article"]:
        try:
            art = json.loads(row["article"])
            article = f"{art.get('titre', '')}. {art.get('chapeau', '')}"
        except Exception:  # noqa: BLE001
            article = ""
    try:
        plan = await plan_images(run_id, question, article)
        log_event(run_id, "DIRECTION ARTISTIQUE",
                  f"Artiste choisi : {plan['artiste']} — {plan['traitement_time'][:160]}",
                  "ok")
    except Exception as exc:  # noqa: BLE001
        plan = {"artiste": "", "traitement_time": "", "images": [],
                "couverture": {"kicker": "LFI 2027", "titre": question[:120],
                               "prompt": ""}}
        log_event(run_id, "DIRECTION ARTISTIQUE",
                  f"Plan IA indisponible ({str(exc)[:120]}) — couverture de secours locale",
                  "warn")

    briefs = [("couverture", plan["couverture"]["prompt"])] + \
             [(im["section"], im["prompt"]) for im in plan["images"]]
    briefs = [(s, p) for s, p in briefs if p]
    n_png = await generate(run_id, briefs)

    conn = db()
    have = {r["section"] for r in conn.execute(
        "SELECT section FROM images WHERE run_id = ?", (run_id,)).fetchall()}
    if "couverture" not in have:
        svg_cover(run_id, plan["couverture"]["kicker"],
                  plan["couverture"]["titre"] or question, plan["artiste"])
        log_event(run_id, "ILLUSTRATEUR",
                  "Couverture SVG locale posée (garantie non-vide)", "warn")
    conn.execute(
        "UPDATE runs SET status = 'images_ready', phase = 'images prêtes'"
        " WHERE id = ?", (run_id,))
    conn.commit()
    log_event(run_id, "ILLUSTRATEUR",
              f"{n_png} image(s) IA générée(s) + couverture garantie", "ok")
    return for_run(run_id)
