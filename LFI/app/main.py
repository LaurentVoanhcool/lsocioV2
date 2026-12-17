from __future__ import annotations

import json

import uvicorn
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import animation, config, engine, images, tts, writer
from . import md as markdown
from .db import db, log_event
from .dispatcher import dispatcher

app = FastAPI(title="LFI — multi-agents universel")
templates = Jinja2Templates(directory=str(config.BASE_DIR / "templates"))
templates.env.globals["markdown"] = markdown
app.mount("/static", StaticFiles(directory=str(config.BASE_DIR / "static")), name="static")
app.mount("/media", StaticFiles(directory=str(config.MEDIA_DIR)), name="media")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    runs = db().execute(
        "SELECT id, question, status, phase, created_at FROM runs"
        " ORDER BY id DESC LIMIT 30").fetchall()
    keys = await dispatcher.rpm_view()
    return templates.TemplateResponse(request, "index.html",
                                      {"runs": runs, "keys": keys,
                                       "qcm_questions": config.QCM_QUESTIONS})


@app.post("/run/new")
async def new_run(question: str = Form(...), context: str = Form("")):
    question = question.strip()
    if not question:
        return RedirectResponse("/", status_code=303)
    conn = db()
    cur = conn.execute(
        "INSERT INTO runs(question, context, status, phase) VALUES (?, ?, 'queued',"
        " 'préparation du QCM')", (question[:8000], context.strip()[:200000]))
    conn.commit()
    run_id = cur.lastrowid
    log_event(run_id, "LFI-MAÎTRE",
              f"Nouvelle question reçue : « {question[:120]} »"
              f" (contexte {len(context or '')} caractères)")
    engine.start(run_id)
    return RedirectResponse(f"/run/{run_id}", status_code=303)


@app.get("/run/{run_id}", response_class=HTMLResponse)
async def run_page(request: Request, run_id: int):
    run = db().execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if not run:
        return RedirectResponse("/", status_code=303)
    events = db().execute(
        "SELECT ts, agent, level, message FROM events WHERE run_id = ?"
        " ORDER BY id DESC LIMIT 50", (run_id,)).fetchall()
    qcm = None
    if run["qcm"]:
        try:
            qcm = json.loads(run["qcm"])
        except Exception:  # noqa: BLE001
            qcm = None
    plan = []
    if run["plan"]:
        try:
            plan = json.loads(run["plan"])
        except Exception:  # noqa: BLE001
            plan = []
    return templates.TemplateResponse(
        request, "run.html",
        {"run": run, "events": events, "qcm": qcm, "plan": plan,
         "experts": engine.recruited(run_id),
         "article": writer.article_view(run_id),
         "imgs": images.for_run(run_id)})


@app.get("/run/{run_id}/article", response_class=HTMLResponse)
async def article_page(request: Request, run_id: int):
    run = db().execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if not run:
        return RedirectResponse("/", status_code=303)
    data = writer.article_view(run_id)
    if not data:
        return RedirectResponse(f"/run/{run_id}", status_code=303)
    sources_rows = db().execute(
        "SELECT kind, title, url FROM sources WHERE run_id = ? AND title != ''"
        " ORDER BY kind, id LIMIT 60", (run_id,)).fetchall()
    sections = db().execute(
        "SELECT n, title, expert, status FROM sections WHERE run_id = ?"
        " ORDER BY n", (run_id,)).fetchall()
    return templates.TemplateResponse(
        request, "article.html",
        {"run": run, "a": data, "html_article": markdown.render(data["article"]),
         "sources": sources_rows, "sections": sections,
         "imgs": images.for_run(run_id)})


@app.post("/run/{run_id}/qcm")
async def answer_qcm(run_id: int, request: Request):
    run = db().execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if not run:
        return RedirectResponse("/", status_code=303)
    if not run["qcm"]:
        return RedirectResponse(f"/run/{run_id}", status_code=303)
    try:
        qcm = json.loads(run["qcm"])
    except Exception:  # noqa: BLE001
        return RedirectResponse(f"/run/{run_id}", status_code=303)
    form = await request.form()
    autofill = bool(form.get("autofill"))
    conn = db()
    answered: dict[int, str] = {}
    for q in qcm.get("questions", []):
        idx = q["idx"]
        if autofill:
            d = q.get("default")
            ans = " | ".join(d) if isinstance(d, list) else str(d or q["options"][0])
        elif q["kind"] == "multi":
            vals = [str(v)[:300] for v in form.getlist(f"answer_{idx}") if v]
            ans = " | ".join(vals) if vals else " | ".join(
                q.get("default") or [q["options"][0]])
        else:
            ans = str(form.get(f"answer_{idx}", "") or q["options"][0])[:300]
        conn.execute(
            "INSERT INTO answers(run_id, idx, answer) VALUES (?, ?, ?)"
            " ON CONFLICT(run_id, idx) DO UPDATE SET answer = excluded.answer",
            (run_id, idx, ans))
        answered[idx] = ans
    conn.commit()
    log_event(run_id, "UTILISATEUR", "QCM répondu : " + json.dumps(
        {f"Q{k}": v for k, v in sorted(answered.items())}, ensure_ascii=False)[:1500])
    engine.after_answers(run_id, autofill)
    return RedirectResponse(f"/run/{run_id}", status_code=303)


@app.get("/api/run/{run_id}/state")
async def run_state(run_id: int):
    row = db().execute(
        "SELECT status, phase, qcm, workflow FROM runs WHERE id = ?",
        (run_id,)).fetchone()
    if not row:
        return JSONResponse({"error": "run introuvable"}, status_code=404)
    return {"status": row["status"], "phase": row["phase"],
            "qcm_ready": bool(row["qcm"]), "workflow": row["workflow"]}


@app.get("/run/{run_id}/animation", response_class=HTMLResponse)
async def animation_page(request: Request, run_id: int):
    run = db().execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if not run:
        return RedirectResponse("/", status_code=303)
    scenario = animation.scenario_of(run_id)
    if not scenario:
        return RedirectResponse(f"/run/{run_id}", status_code=303)
    imgs = images.for_run(run_id)
    audio = tts.existing(run_id) or {}
    return templates.TemplateResponse(
        request, "animation.html",
        {"run": run, "scenario": scenario, "imgs": imgs, "audio": audio})


@app.get("/keys", response_class=HTMLResponse)
async def keys_page(request: Request):
    rows = db().execute(
        "SELECT k.*, COALESCE(s.requests_ok, 0) AS ok, COALESCE(s.requests_fail, 0) AS fails"
        " FROM api_keys k LEFT JOIN key_stats s ON s.key_id = k.id"
        " ORDER BY k.id").fetchall()
    rpm = await dispatcher.rpm_view()
    states = {r["key_id"]: r for r in rpm}
    keys = []
    for r in rows:
        d = dict(r)
        live = states.get(r["id"], {})
        d["paused"] = bool(live.get("quarantined"))
        d["rpm_used"] = live.get("rpm_used", 0)
        d["in_flight"] = live.get("in_flight", 0)
        keys.append(d)
    return templates.TemplateResponse(request, "keys.html", {"keys": keys})


@app.post("/keys/add")
async def keys_add(label: str = Form(""), rpm_limit: int = Form(10),
                   api_key: str = Form(...)):
    rpm = max(1, min(120, rpm_limit or config.DEFAULT_RPM_PER_KEY))
    conn = db()
    added = 0
    for raw in api_key.replace(",", "\n").replace(";", "\n").splitlines():
        key = raw.strip()
        if len(key) >= 8 and not key.startswith("#"):
            conn.execute(
                "INSERT INTO api_keys(api_key, label, rpm_limit) VALUES (?, ?, ?)",
                (key, label.strip()[:80], rpm))
            added += 1
    conn.commit()
    await dispatcher.refresh()
    return RedirectResponse("/keys", status_code=303)


@app.post("/keys/{key_id}/toggle")
async def keys_toggle(key_id: int):
    db().execute("UPDATE api_keys SET active = 1 - active WHERE id = ?", (key_id,))
    db().commit()
    await dispatcher.refresh()
    return RedirectResponse("/keys", status_code=303)


@app.post("/keys/{key_id}/delete")
async def keys_delete(key_id: int):
    db().execute("DELETE FROM api_keys WHERE id = ?", (key_id,))
    db().execute("DELETE FROM key_stats WHERE key_id = ?", (key_id,))
    db().commit()
    await dispatcher.refresh()
    return RedirectResponse("/keys", status_code=303)


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8602)
