"""Moteur LFI — orchestration async des phases.

Étape 2 : préparation du QCM. Étape 3 : recrutement des experts et choix
du workflow multi-agents dans la bibliothèque.
"""
from __future__ import annotations

import asyncio
import json

from . import agents, animation, config, images, tts, workflows, writer
from .db import db, log_event
from .dispatcher import dispatcher, extract_json


def start(run_id: int) -> None:
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_run(run_id))
    except RuntimeError:
        asyncio.run(_run(run_id))


async def _run(run_id: int) -> None:
    row = db().execute(
        "SELECT question, context, qcm, workflow, status FROM runs WHERE id = ?",
        (run_id,)).fetchone()
    if not row:
        return
    try:
        if row["status"] == "error":
            return
        if not row["qcm"]:
            _phase(run_id, "préparation du QCM", "queued")
            await _prepare_qcm(run_id, row["question"], row["context"])
        elif row["status"] == "queued" and not row["workflow"]:
            await _recruit(run_id, row["question"], row["context"])
            await writer.produce(run_id)
            await images.generate_for_run(run_id)
            await animation.generate_for_run(run_id)
            await tts.generate_for_run(run_id)
        elif row["status"] == "ready" and not row["article"]:
            await writer.produce(run_id)
            await images.generate_for_run(run_id)
            await animation.generate_for_run(run_id)
            await tts.generate_for_run(run_id)
        elif row["status"] == "article_ready" and not images.for_run(run_id):
            await images.generate_for_run(run_id)
            await animation.generate_for_run(run_id)
            await tts.generate_for_run(run_id)
        elif row["status"] in ("images_ready", "article_ready") and not row["animation"]:
            await animation.generate_for_run(run_id)
            await tts.generate_for_run(run_id)
        elif row["status"] == "anim_ready" and not tts.existing(run_id):
            await tts.generate_for_run(run_id)
    except Exception as exc:  # noqa: BLE001 — le run reste récupérable
        db().execute("UPDATE runs SET status = 'error' WHERE id = ?", (run_id,))
        db().commit()
        log_event(run_id, "LFI-MAÎTRE", f"Échec de la phase : {exc}", "error")


async def _prepare_qcm(run_id: int, question: str, context: str) -> None:
    prompt = agents.MAITRE_QCM.format(voix=config.VOIX_EDITORIALE,
                                      question=question[:6000],
                                      context=(context or "")[:8000] or "(aucun)")
    last_error: Exception | None = None
    for attempt in range(config.LLM_RETRIES):
        try:
            raw, _key = await dispatcher.call(
                [{"role": "system", "content": prompt},
                 {"role": "user", "content":
                  f"Compose le QCM pour : {question[:2000]}"}],
                max_tokens=2600, temperature=0.7)
            data = extract_json(raw)
            if not isinstance(data, dict) or not isinstance(data.get("questions"),
                                                            list):
                raise ValueError("JSON du QCM incomplet ou illisible")
            data = _sanitize(run_id, data)
            db().execute(
                "UPDATE runs SET qcm = ?, workflow = ?, status = 'qcm_ready',"
                " phase = 'QCM prêt — à toi de jouer' WHERE id = ?",
                (json.dumps(data, ensure_ascii=False),
                 str(data.get("workflow", ""))[:400], run_id))
            db().commit()
            log_event(run_id, "LFI-MAÎTRE",
                      f"QCM prêt : {len(data['questions'])} questions, "
                      f"{len(data.get('experts', []))} experts pressentis, "
                      f"workflow « {data.get('workflow', '')[:80]} »", "ok")
            return
        except Exception as exc:  # noqa: BLE001 — nouvelle tentative
            last_error = exc
            log_event(run_id, "LFI-MAÎTRE",
                      f"Tentative {attempt + 1}/{config.LLM_RETRIES} échouée : "
                      f"{exc}", "warn")
            await asyncio.sleep(config.RETRY_DELAY)
    raise last_error or RuntimeError("QCM impossible")


def _sanitize(run_id: int, data: dict) -> dict:
    """Normalise le JSON du modèle : 8 questions, options en liste, defaults valides."""
    questions = []
    for q in data.get("questions", [])[:config.QCM_QUESTIONS]:
        if not isinstance(q, dict):
            continue
        options = q.get("options")
        if isinstance(options, str):
            options = [o.strip() for o in options.split("|") if o.strip()]
        if not isinstance(options, list) or len(options) < 2:
            continue
        options = [str(o)[:300] for o in options][:12]
        kind = "multi" if str(q.get("kind", "")).startswith("multi") else "single"
        default = q.get("default")
        if kind == "multi":
            if isinstance(default, str):
                default = [default]
            if not isinstance(default, list):
                default = []
            default = [d for d in default if d in options][:len(options)]
        else:
            default = default if default in options else options[0]
        questions.append({"idx": int(q.get("idx", len(questions) + 1)),
                          "theme": str(q.get("theme", ""))[:40],
                          "kind": kind,
                          "question": str(q.get("question", ""))[:400],
                          "options": options, "default": default})
    if len(questions) < 3:
        raise ValueError(f"QCM trop pauvre : {len(questions)} question(s) valide(s)")
    experts = [e for e in (data.get("experts") or []) if isinstance(e, dict)][:12]
    return {"analyse": str(data.get("analyse", ""))[:2000],
            "workflow": str(data.get("workflow", ""))[:400],
            "experts": experts, "questions": questions}


def defaults(qcm: dict) -> dict[int, str]:
    out: dict[int, str] = {}
    for q in qcm.get("questions", []):
        d = q.get("default")
        out[q["idx"]] = " | ".join(d) if isinstance(d, list) else str(d or "")
    return out


def after_answers(run_id: int, autofill: bool) -> None:
    conn = db()
    conn.execute(
        "UPDATE runs SET status = 'queued', phase = 'recrutement des experts'"
        " WHERE id = ?", (run_id,))
    conn.commit()
    log_event(run_id, "UTILISATEUR",
              f"QCM répondu{' (tout par défaut)' if autofill else ''} — "
              "lancement du recrutement des experts")
    start(run_id)


async def _recruit(run_id: int, question: str, context: str) -> None:
    _phase(run_id, "recrutement des experts", "recruiting")
    answers_rows = db().execute(
        "SELECT idx, answer FROM answers WHERE run_id = ? ORDER BY idx",
        (run_id,)).fetchall()
    answers = "\n".join(f"Q{r['idx']} : {r['answer']}" for r in answers_rows)
    prompt = agents.MAITRE_RECRUTE.format(
        voix=config.VOIX_EDITORIALE, workflows=workflows.WORKFLOWS_PROMPT,
        question=question[:4000], answers=answers[:3000] or "(aucune)",
        context=(context or "")[:4000] or "(aucun)")
    last_error: Exception | None = None
    for attempt in range(config.LLM_RETRIES):
        try:
            raw, _key = await dispatcher.call(
                [{"role": "system", "content": prompt},
                 {"role": "user", "content":
                  f"Recrute l'équipe et choisis le workflow pour : {question[:1500]}"}],
                max_tokens=2200, temperature=0.6)
            data = extract_json(raw)
            if not isinstance(data, dict):
                raise ValueError("JSON de recrutement illisible")
            data = _sanitize_recruit(data)
            _save_recruit(run_id, data)
            log_event(run_id, "RECRUTEUR",
                      f"Équipe recrutée : {len(data['experts'])} experts, workflow "
                      f"« {data['workflow']} » — {data['raison_workflow'][:140]}", "ok")
            _phase(run_id, "prêt pour la production (article + émission)", "ready")
            return
        except Exception as exc:  # noqa: BLE001 — nouvelle tentative
            last_error = exc
            log_event(run_id, "RECRUTEUR",
                      f"Tentative {attempt + 1}/{config.LLM_RETRIES} échouée : "
                      f"{exc}", "warn")
            await asyncio.sleep(config.RETRY_DELAY)
    raise last_error or RuntimeError("recrutement impossible")


def _sanitize_recruit(data: dict) -> dict:
    experts = []
    for e in (data.get("experts") or [])[:8]:
        if not isinstance(e, dict) or not str(e.get("nom", "")).strip():
            continue
        experts.append({"nom": str(e["nom"])[:120],
                        "domaine": str(e.get("domaine", ""))[:160],
                        "angle": str(e.get("angle", ""))[:500],
                        "mission": str(e.get("mission", ""))[:500]})
    if len(experts) < 2:
        raise ValueError(f"équipe trop pauvre : {len(experts)} expert(s)")
    plan = [str(p)[:300] for p in (data.get("plan") or []) if str(p).strip()][:8]
    workflow = str(data.get("workflow", "")).strip()[:200]
    if not workflow:
        raise ValueError("workflow manquant")
    return {"workflow": workflow,
            "raison_workflow": str(data.get("raison_workflow", ""))[:600],
            "experts": experts, "plan": plan}


def _save_recruit(run_id: int, data: dict) -> None:
    conn = db()
    conn.execute("DELETE FROM experts WHERE run_id = ?", (run_id,))
    for e in data["experts"]:
        conn.execute(
            "INSERT INTO experts(run_id, nom, domaine, angle, mission)"
            " VALUES (?, ?, ?, ?, ?)",
            (run_id, e["nom"], e["domaine"], e["angle"], e["mission"]))
    conn.execute("UPDATE runs SET workflow = ?, plan = ? WHERE id = ?",
                 (data["workflow"],
                  json.dumps(data["plan"], ensure_ascii=False), run_id))
    conn.commit()


def recruited(run_id: int) -> list[dict]:
    rows = db().execute(
        "SELECT nom, domaine, angle, mission FROM experts WHERE run_id = ?"
        " ORDER BY id", (run_id,)).fetchall()
    return [dict(r) for r in rows]


def _phase(run_id: int, phase: str, status: str) -> None:
    db().execute("UPDATE runs SET phase = ?, status = ? WHERE id = ?",
                 (phase, status, run_id))
    db().commit()
