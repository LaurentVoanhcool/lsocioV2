async function poll() {
  try {
    const r = await fetch(`/api/mission/${window.MISSION_ID}`);
    if (!r.ok) return;
    const s = await r.json();
    render(s);
  } catch (e) { /* réseau local : on retentera */ }
}

function render(s) {
  const m = s.mission;
  const loader = document.getElementById("loader");
  const loaderText = document.getElementById("loader-text");
  if (m.status === "done" || m.status === "error") {
    loader.classList.add("hidden");
  } else {
    loaderText.textContent = `Phase : ${m.phase} — le comité travaille…`;
  }

  const masterView = document.getElementById("master-view");
  if (s.master && s.master.maitre) {
    document.getElementById("master-block").classList.remove("hidden");
    masterView.innerHTML =
      `<div><b>${esc(s.master.maitre)}</b></div>` +
      `<div>Type de contenu : ${esc(s.master.type_contenu || "—")}</div>` +
      `<div>Public : ${esc(s.master.public || "—")}</div>` +
      `<div>Stratégie : ${esc(s.master.strategie || "—")}</div>` +
      `<div>Workflow : <b>${esc(m.workflow || "—")}</b></div>`;
  }

  document.getElementById("agents-list").innerHTML = (s.agents || []).map(a =>
    `<div class="agent"><b>${esc(a.name)}</b> <span class="meta">(${esc(a.domain)})</span>` +
    `<div>${esc(a.angle)}</div></div>`).join("") || '<div class="meta">recrutement en cours…</div>';

  document.getElementById("parts-list").innerHTML = (s.parts || []).map(p =>
    `<div class="part">n°${p.n} — ${esc(p.title)} <span class="meta">· ${esc(p.agent)}</span>` +
    ` <span class="status-${esc(p.status)}">${esc(p.status)}</span>` +
    (p.score != null ? ` <span class="meta">${p.score}/10</span>` : "") + `</div>`).join("")
    || '<div class="meta">plan en préparation…</div>';

  document.getElementById("rpm-list").innerHTML = (s.rpm || []).map(k =>
    `<div class="agent">${esc(k.label)} — ${k.rpm_used}/${k.rpm_limit} rpm` +
    (k.quarantined ? ` <b class="warn">en pause</b>` : "") + `</div>`).join("")
    || '<div class="meta">aucune clé configurée</div>';

  document.getElementById("event-feed").innerHTML = (s.events || []).map(e =>
    `<div class="${esc(e.kind)}">[${esc(e.ts)}] <b>${esc(e.who)}</b> — ${esc(e.msg)}</div>`).join("");
}

function esc(x) {
  return String(x ?? "").replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

poll();
setInterval(poll, 3000);
