"""Moteur LFI — orchestration async des phases. Étape 2 : préparation du QCM."""
from __future__ import annotations

import asyncio
import json

from . import agents, config
from .db import db, log_event
from .dispatcher import dispatcher, extract_json


def start(run_id: int) -> None:
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_run(run_id))
    except RuntimeError:
        asyncio.run(_run(run_id))


async def _run(run_id: int) -> None:
    row = db().execute("SELECT question, context, qcm FROM runs WHERE id = ?",
                       (run_id,)).fetchone()
    if not row or row["qcm"]:
        return
    _phase(run_id, "préparation du QCM", "queued")
    try:
        await _prepare_qcm(run_id, row["question"], row["context"])
    except Exception as exc:  # noqa: BLE001 — le run reste récupérable
        db().execute("UPDATE runs SET status = 'error' WHERE id = ?", (run_id,))
        db().commit()
        log_event(run_id, "LFI-MAÎTRE", f"Échec de la préparation : {exc}", "error")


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
        "UPDATE runs SET options = ?, status = 'queued',"
        " phase = 'recrutement des experts' WHERE id = ?",
        (json.dumps({"autofill": autofill}, ensure_ascii=False), run_id))
    conn.commit()
    log_event(run_id, "UTILISATEUR",
              f"QCM répondu{' (tout par défaut)' if autofill else ''} — "
              "lancement du recrutement des experts")


def _phase(run_id: int, phase: str, status: str) -> None:
    db().execute("UPDATE runs SET phase = ?, status = ? WHERE id = ?",
                 (phase, status, run_id))
    db().commit()
