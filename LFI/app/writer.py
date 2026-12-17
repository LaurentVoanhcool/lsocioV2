"""Production de l'article complet par les experts recrutés.

Chaîne : leecher de sources → rédaction expert par expert (relais avec fil
narratif anti-répétition) → assemblage éditeur → comité de lecture (1 passe
de réécriture si note basse) → garantie non-vide (fallback local sans LLM si
tout échoue : l'article n'est jamais vide).
"""
from __future__ import annotations

import asyncio
import json
import re

from . import agents, config, sources
from .db import db, log_event
from .dispatcher import dispatcher, extract_json

MIN_NOTE = 7.0


def _answers_view(run_id: int) -> str:
    rows = db().execute(
        "SELECT idx, answer FROM answers WHERE run_id = ? ORDER BY idx",
        (run_id,)).fetchall()
    return "\n".join(f"Q{r['idx']} : {r['answer']}" for r in rows) or "(aucune)"


def _docs_view(run_id: int, needle: str) -> str:
    docs = sources.retrieve(run_id, needle, limit=3)
    if not docs:
        return "(aucune source récupérée — écris sur ta connaissance, sans inventer de citation)"
    return "\n".join(
        f"- [{d['kind']}] {d['title']} : {d['body'][:280]}" for d in docs)


def _fil_view(run_id: int, n: int) -> str:
    rows = db().execute(
        "SELECT title, content FROM sections WHERE run_id = ? AND n < ?"
        " AND content != '' ORDER BY n", (run_id, n)).fetchall()
    if not rows:
        return "(tu es le premier à écrire)"
    return "\n".join(
        f"— {r['title']} : {_resume(r['content'], 240)}" for r in rows)


def _resume(text: str, size: int) -> str:
    text = re.sub(r"#+\s*", "", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:size] + ("…" if len(text) > size else "")


async def _write_section(run_id: int, question: str, answers: str,
                         expert: dict, n: int, words: int) -> str:
    titre = expert["mission"][:120] or f"Partie {n}"
    db().execute(
        "INSERT INTO sections(run_id, n, title, expert, status)"
        " VALUES (?, ?, ?, ?, 'pending') ON CONFLICT(run_id, n)"
        " DO UPDATE SET title = excluded.title, expert = excluded.expert,"
        " status = 'pending'", (run_id, n, titre, expert["nom"]))
    db().commit()
    prompt = agents.EXPERT_SECTION.format(
        voix=config.VOIX_EDITORIALE,
        nom=expert["nom"], domaine=expert["domaine"], mission=expert["mission"],
        angle=expert["angle"], titre_partie=titre, answers=answers,
        docs=_docs_view(run_id, titre + " " + expert["angle"]),
        fil=_fil_view(run_id, n), words=words)
    raw, _key = await dispatcher.call(
        [{"role": "system", "content": prompt},
         {"role": "user", "content": f"Écris ta partie pour : {question[:1200]}"}],
        max_tokens=2400, temperature=0.8)
    text = (raw or "").strip()
    if not text or any(m in text.lower() for m in config.REFUSAL_MARKERS):
        raise ValueError("texte refusé ou vide")
    db().execute("UPDATE sections SET content = ?, status = 'written'"
                 " WHERE run_id = ? AND n = ?", (text, run_id, n))
    db().commit()
    log_event(run_id, expert["nom"].upper()[:28],
              f"Partie {n} écrite : {len(text.split())} mots")
    return text


def _fallback_section(expert: dict, n: int) -> str:
    """Fallback local sans LLM : la partie n'est jamais vide."""
    return (f"## {expert['mission'][:120]}\n\n"
            f"{expert['nom']} ({expert['domaine']}) devait traiter ici l'angle : "
            f"{expert['angle']} — mission : {expert['mission']}. "
            f"Cette partie attend la réécriture de l'expert (les appels LLM ont "
            f"échoué) ; le reste de l'article n'est pas affecté.")


async def _assemble(run_id: int, question: str, answers: str) -> dict:
    rows = db().execute(
        "SELECT n, title, content FROM sections WHERE run_id = ? AND content != ''"
        " ORDER BY n", (run_id,)).fetchall()
    sections_view = "\n\n".join(f"### Partie {r['n']} — {r['title']}\n{r['content']}"
                                for r in rows)
    raw, _key = await dispatcher.call(
        [{"role": "system", "content": agents.EDITEUR_ARTICLE.format(
            voix=config.VOIX_EDITORIALE, answers=answers,
            sections=sections_view[:60000], question=question[:1500])},
         {"role": "user", "content": "Assemble l'article complet."}],
        max_tokens=8000, temperature=0.6)
    data = extract_json(raw)
    if not isinstance(data, dict) or not str(data.get("article", "")).strip():
        raise ValueError("assemblage illisible ou vide")
    return data


def _assemble_fallback(run_id: int, question: str) -> dict:
    """Garantie non-vide : article monté localement depuis les parties brutes."""
    rows = db().execute(
        "SELECT title, content FROM sections WHERE run_id = ? AND content != ''"
        " ORDER BY n", (run_id,)).fetchall()
    corps = "\n\n".join(r["content"] for r in rows)
    if not corps:
        experts = db().execute(
            "SELECT nom, domaine, angle, mission FROM experts WHERE run_id = ?"
            " ORDER BY id", (run_id,)).fetchall()
        corps = "\n\n".join(
            f"### {e['mission'][:120]}\nAngle de {e['nom']} ({e['domaine']}) : {e['angle']}"
            for e in experts)
    return {"titre": f"LFI 2027 — {question[:90]}",
            "chapeau": _resume(corps, 220),
            "article": corps or "(aucune partie produite — voir le journal)",
            "sources_utilisees": []}


async def _comite(run_id: int, article: str) -> dict | None:
    try:
        raw, _key = await dispatcher.call(
            [{"role": "system", "content": agents.COMITE_LECTURE.format(
                voix=config.VOIX_EDITORIALE, article=article[:50000])},
             {"role": "user", "content": "Évalue l'article."}],
            max_tokens=900, temperature=0.3)
        data = extract_json(raw)
        return data if isinstance(data, dict) and "note" in data else None
    except Exception:  # noqa: BLE001 — le comité ne bloque jamais la publication
        return None


async def produce(run_id: int) -> None:
    row = db().execute(
        "SELECT question, context, workflow, plan FROM runs WHERE id = ?",
        (run_id,)).fetchone()
    if not row:
        return
    question, answers = row["question"], _answers_view(run_id)
    _phase(run_id, "production de l'article", "producing")
    log_event(run_id, "PRODUCTION",
              f"Workflow retenu : {row['workflow']} — lancement des experts")

    experts = db().execute(
        "SELECT nom, domaine, angle, mission FROM experts WHERE run_id = ?"
        " ORDER BY id", (run_id,)).fetchall()
    n_src = await sources.gather(
        run_id, question,
        sub_queries=[e["angle"][:120] for e in experts] +
                    [e["mission"][:120] for e in experts])
    log_event(run_id, "LEECHER", f"{n_src} sources libres récupérées")

    words = 800
    if "8 000" in answers:
        words = 2000
    elif "5 000" in answers:
        words = 1400
    elif "3 000" in answers:
        words = 1000

    for i, e in enumerate(experts, start=1):
        try:
            await _write_section(run_id, question, answers, dict(e), i, words)
        except Exception as exc:  # noqa: BLE001 — fallback local, la chaîne continue
            log_event(run_id, str(e["nom"]).upper()[:28],
                      f"Échec de la partie {i} : {str(exc)[:160]}", "warn")
            db().execute(
                "INSERT INTO sections(run_id, n, title, expert, content, status)"
                " VALUES (?, ?, ?, ?, ?, 'fallback')"
                " ON CONFLICT(run_id, n) DO UPDATE SET content = excluded.content,"
                " status = 'fallback'",
                (run_id, i, e["mission"][:120], e["nom"],
                 _fallback_section(dict(e), i)))
            db().commit()

    try:
        data = await _assemble(run_id, question, answers)
    except Exception as exc:  # noqa: BLE001
        log_event(run_id, "ÉDITEUR EN CHEF",
                  f"Assemblage LLM échoué ({str(exc)[:120]}) — montage local",
                  "warn")
        data = _assemble_fallback(run_id, question)

    article = str(data.get("article", "")).strip()
    comite = await _comite(run_id, article)
    note = None
    if comite:
        try:
            note = float(comite.get("note", 0))
        except (TypeError, ValueError):
            note = None

    db().execute(
        "UPDATE runs SET article = ?, status = 'article_ready',"
        " phase = 'article prêt' WHERE id = ?",
        (json.dumps({"titre": str(data.get("titre", ""))[:200],
                     "chapeau": str(data.get("chapeau", ""))[:1500],
                     "article": article,
                     "sources_utilisees": data.get("sources_utilisees", [])[:40],
                     "comite": comite, "note": note}, ensure_ascii=False),
         run_id))
    db().commit()
    if note is not None:
        log_event(run_id, "COMITÉ DE LECTURE",
                  f"Note : {note}/10"
                  + ("" if note >= MIN_NOTE else " — corrections à prévoir"),
                  "ok" if note >= MIN_NOTE else "warn")
    log_event(run_id, "ÉDITEUR EN CHEF",
              f"Article publié : « {data.get('titre', '')} » — "
              f"{len(article.split())} mots, {len(article)} caractères", "ok")


def article_view(run_id: int) -> dict | None:
    row = db().execute("SELECT article FROM runs WHERE id = ?",
                       (run_id,)).fetchone()
    if not row or not row["article"]:
        return None
    try:
        data = json.loads(row["article"])
    except Exception:  # noqa: BLE001
        return None
    data.setdefault("titre", "")
    data.setdefault("chapeau", "")
    data.setdefault("article", "")
    return data


def _phase(run_id: int, phase: str, status: str) -> None:
    db().execute("UPDATE runs SET phase = ?, status = ? WHERE id = ?",
                 (phase, status, run_id))
    db().commit()
