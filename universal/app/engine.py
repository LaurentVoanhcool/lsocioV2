"""Moteur UNIVERSAL : question → IA maître → production en bulk par les
agents → comité de lecture → réécriture → assemblage article + rapport.
Le rapport ne peut jamais rester vide : repli rule-based si l'IA échoue."""
from __future__ import annotations

import asyncio
import json

from . import agents, config, master, typo
from .db import db, log_event
from .dispatcher import dispatcher, extract_json

RUNNING: dict[int, asyncio.Task] = {}


def _set(mission_id: int, **fields) -> None:
    sets = ", ".join(f"{k} = ?" for k in fields)
    db().execute(f"UPDATE missions SET {sets} WHERE id = ?",
                 (*fields.values(), mission_id))
    db().commit()


def _camp(mission_id: int) -> dict:
    return dict(db().execute("SELECT * FROM missions WHERE id = ?",
                             (mission_id,)).fetchone())


async def _llm(mission_id: int, who: str, messages: list[dict], **kw) -> str:
    text, _ = await dispatcher.call(messages, **kw)
    log_event(mission_id, who, "réponse reçue")
    return text


async def _produce_one(mission_id: int, part: dict, agent: dict,
                       mview: dict) -> None:
    conn = db()
    conn.execute("UPDATE parts SET status = 'writing' WHERE id = ?",
                 (part["id"],))
    conn.commit()
    log_event(mission_id, agent["name"], f"Écrit : {part['title']}")
    content = await _llm(mission_id, agent["name"], [
        {"role": "system", "content": agents.EXPERT.format(
            name=agent["name"], domain=agent["domain"], angle=agent["angle"],
            question=_camp(mission_id)["question"],
            context=_camp(mission_id)["context"] or "(aucun)",
            type_contenu=mview.get("type_contenu", "article de fond"),
            public=mview.get("public", "lecteur curieux"),
            strategie=mview.get("strategie", ""),
            n=part["n"], title=part["title"], angle_section=part["title"],
            section_type=part["section_type"], min_words=config.MIN_WORDS,
            style=config.STYLE_LINE, editorial=config.EDITORIAL_LINE)}],
        max_tokens=2600, temperature=0.8)
    content = typo.fix(content)
    conn.execute("UPDATE parts SET content = ?, status = 'written' WHERE id = ?",
                 (content, part["id"]))
    conn.commit()


async def _review_one(mission_id: int, part: dict, mview: dict) -> None:
    camp = _camp(mission_id)
    raw = await _llm(mission_id, "COMITÉ DE LECTURE", [
        {"role": "system", "content": agents.CRITIQUE.format(
            question=camp["question"], title=part["title"],
            agent=part["agent"], texte=(part["content"] or "")[:8000],
            style_ref=config.STYLE_LINE,
            public=mview.get("public", "lecteur curieux"))}],
        max_tokens=900, temperature=0.4)
    data = extract_json(raw)
    scores = data.get("scores", {}) if isinstance(data, dict) else {}
    try:
        moyenne = float(data.get("moyenne") or sum(
            v for v in scores.values() if isinstance(v, (int, float)))
            / max(1, len(scores)))
    except (TypeError, ValueError, ZeroDivisionError):
        moyenne = 7.0
    conn = db()
    if moyenne < config.REWRITE_THRESHOLD:
        consignes = str(data.get("consignes") or data.get("raisons") or "")
        agent = dict(conn.execute(
            "SELECT * FROM agents WHERE mission_id = ? AND name = ?",
            (mission_id, part["agent"])).fetchone() or
            {"name": part["agent"], "domain": "expert"})
        log_event(mission_id, "COMITÉ DE LECTURE",
                  f"« {part['title']} » : {moyenne}/10 → réécriture", "warn")
        content = await _llm(mission_id, part["agent"], [
            {"role": "system", "content": agents.REWRITE.format(
                name=agent["name"], domain=agent["domain"],
                title=part["title"], moyenne=moyenne, consignes=consignes,
                texte=part["content"] or "", min_words=config.MIN_WORDS,
                style=config.STYLE_LINE)}],
            max_tokens=2600, temperature=0.8)
        content = typo.fix(content)
        conn.execute(
            "UPDATE parts SET content = ?, score = ?, status = 'rewritten',"
            " note = ? WHERE id = ?",
            (content, moyenne, consignes[:300], part["id"]))
    else:
        conn.execute(
            "UPDATE parts SET score = ?, status = 'validated', note = ?"
            " WHERE id = ?",
            (moyenne, str(data.get("raisons", ""))[:300] if isinstance(data, dict) else "",
             part["id"]))
        log_event(mission_id, "COMITÉ DE LECTURE",
                  f"« {part['title']} » : {moyenne}/10 validé", "ok")
    conn.commit()


def _rapport_rule_based(camp: dict, parts: list[dict], mview: dict) -> str:
    lignes = [f"Rapport du comité — mission n°{camp['id']} : {camp['question']}", ""]
    lignes.append(f"Type de contenu : {mview.get('type_contenu', '—')} · "
                  f"Public : {mview.get('public', '—')} · "
                  f"Workflow : {camp['workflow'] or '—'}")
    lignes.append(f"Maître : {mview.get('maitre', '—')} · "
                  f"Stratégie : {mview.get('strategie', '—')}")
    lignes.append("")
    for p in parts:
        note = f"{p['score']}/10" if p["score"] is not None else "non noté"
        lignes.append(f"n°{p['n']} — {p['title']} · {p['agent']} · {note} · {p['status']}")
    if not parts:
        lignes.append("Aucune section produite : voir journal de la mission.")
    return "\n".join(lignes)


async def _assemble(mission_id: int, mview: dict) -> None:
    conn = db()
    parts = [dict(r) for r in conn.execute(
        "SELECT * FROM parts WHERE mission_id = ? AND content IS NOT NULL"
        " ORDER BY n", (mission_id,)).fetchall()]
    camp = _camp(mission_id)
    section_types = []
    for p in parts:
        if p["section_type"] not in section_types:
            section_types.append(p["section_type"])
    data: dict = {}
    try:
        raw = await _llm(mission_id, "ÉDITEUR", [
            {"role": "system", "content": agents.EDITEUR.format(
                done=len(parts), question=camp["question"],
                type_contenu=mview.get("type_contenu", ""),
                public=mview.get("public", ""),
                workflow=camp["workflow"] or "",
                sections=" ; ".join(f"n°{p['n']} {p['title']}" for p in parts),
                s1=section_types[0] if section_types else "constat",
                s2=section_types[1] if len(section_types) > 1 else "mécanisme")}],
            max_tokens=1600, temperature=0.6)
        parsed = extract_json(raw)
        if isinstance(parsed, dict) and (parsed.get("edito") or parsed.get("titre")):
            data = parsed
    except Exception as exc:  # noqa: BLE001 — l'assemblage ne doit jamais échouer
        log_event(mission_id, "ÉDITEUR", f"Appel échoué : {str(exc)[:150]}", "warn")
    if not data:
        log_event(mission_id, "ÉDITEUR",
                  "Repli rule-based : édito assemblé depuis les sections", "warn")
        data = {
            "titre": camp["question"][:200],
            "chapo": f"{len(parts)} sections produites par le comité multi-agents.",
            "edito": "Ce dossier a été produit par un comité d'experts recrutés "
                     f"spécifiquement pour la question « {camp['question']} ».",
            "conclusion": "",
            "sections_intro": {s: "" for s in section_types},
        }

    article_html_parts = [f"<h1>{data.get('titre', camp['question'])}</h1>",
                          f"<p class=chapo>{data.get('chapo', '')}</p>",
                          f"<div class=edito>{data.get('edito', '')}</div>"]
    for s in section_types:
        intro = (data.get("sections_intro") or {}).get(s, "")
        article_html_parts.append(f"<h2>{s}</h2>")
        if intro:
            article_html_parts.append(f"<p class=chapo>{intro}</p>")
        for p in [x for x in parts if x["section_type"] == s]:
            paras = "".join(f"<p>{q}</p>"
                            for q in (p["content"] or "").split("\n\n") if q.strip())
            article_html_parts.append(
                f"<article><h3>{p['n']}. {p['title']}</h3>"
                f"<p class=meta>{p['agent']}"
                + (f" — {p['score']}/10" if p["score"] is not None else "")
                + f"</p>{paras}</article>")
    if data.get("conclusion"):
        article_html_parts.append(f"<h2>Conclusion</h2><p>{data['conclusion']}</p>")
    article_html = "\n".join(article_html_parts)
    article_md = "\n\n".join(
        [f"# {data.get('titre', camp['question'])}", data.get("chapo", ""),
         data.get("edito", "")]
        + [p["content"] or "" for p in parts]
        + ([f"## Conclusion", data["conclusion"]] if data.get("conclusion") else []))

    rapport = _rapport_rule_based(camp, parts, mview)
    db().execute(
        "UPDATE missions SET article = ?, article_html = ?, rapport = ?,"
        " status = 'done', phase = 'terminée', finished_at = datetime('now')"
        " WHERE id = ?",
        (article_md, article_html, rapport, mission_id))
    db().commit()
    log_event(mission_id, "ÉDITEUR",
              f"Article et rapport publiés : {len(parts)} sections", "ok")


async def _run_impl(mission_id: int) -> None:
    _set(mission_id, status="running")
    mview = master.view(mission_id)
    if not mview:
        mview = await master.plan(mission_id, _llm)
    conn = db()
    parts = [dict(r) for r in conn.execute(
        "SELECT * FROM parts WHERE mission_id = ? AND content IS NULL"
        " ORDER BY n", (mission_id,)).fetchall()]
    agents_rows = {a["name"]: dict(a) for a in conn.execute(
        "SELECT * FROM agents WHERE mission_id = ?", (mission_id,)).fetchall()}
    for part in parts:
        agent = agents_rows.get(part["agent"]) or {
            "name": part["agent"] or "Expert", "domain": "expert",
            "angle": part["title"]}
        await _produce_one(mission_id, part, agent, mview)
    reviewed = [dict(r) for r in conn.execute(
        "SELECT * FROM parts WHERE mission_id = ? AND score IS NULL"
        " AND content IS NOT NULL ORDER BY n", (mission_id,)).fetchall()]
    for part in reviewed:
        await _review_one(mission_id, part, mview)
    await _assemble(mission_id, mview)


async def _run(mission_id: int) -> None:
    try:
        await _run_impl(mission_id)
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001
        log_event(mission_id, "DISPATCHEUR",
                  f"Mission arrêtée : {str(exc)[:200]}", "error")
        _set(mission_id, status="error", phase=f"erreur : {str(exc)[:150]}")


def start(mission_id: int) -> bool:
    if mission_id in RUNNING and not RUNNING[mission_id].done():
        return False
    RUNNING[mission_id] = asyncio.get_event_loop().create_task(_run(mission_id))
    return True


def cancel(mission_id: int) -> None:
    task = RUNNING.get(mission_id)
    if task and not task.done():
        task.cancel()
    log_event(mission_id, "DISPATCHEUR", "Mission annulée par l'utilisateur", "warn")
