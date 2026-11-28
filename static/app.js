"use strict";
/* Redline front end - vanilla JS single page app talking to the Flask JSON API */

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const state = { user: null, config: {}, tailor: null, file: null };

const ROUTES = {
  dashboard: ["Welcome back", "Here is where your resume stands today."],
  analyze: ["Analyze a resume", "Upload your resume and, optionally, the job you are targeting."],
  analysis: ["Analysis report", "Score, skills and what to fix."],
  history: ["History", "Every version you have analyzed."],
  jobs: ["Job matches", "Roles that fit your resume, ranked by match."],
  settings: ["Settings", "Manage your profile and preferences."],
};

/* ---------------------------------------------------------------- helpers */
async function api(path, opts = {}) {
  const o = { credentials: "same-origin", ...opts };
  if (o.json !== undefined) {
    o.method = o.method || "POST";
    o.headers = { "Content-Type": "application/json" };
    o.body = JSON.stringify(o.json);
    delete o.json;
  }
  const res = await fetch(path, o);
  let data = {};
  try { data = await res.json(); } catch (e) { /* non-JSON error page */ }
  if (res.status === 401 && state.user) { state.user = null; render(); }
  if (!res.ok) throw new Error(data.error || "Something went wrong. Please try again.");
  return data;
}

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.remove("hide");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => t.classList.add("hide"), 2600);
}

const tone = (n) => (n >= 75 ? "g" : n >= 60 ? "w" : "b");
const pill = (n) => `<span class="pill ${tone(n)}">${n} / 100</span>`;
const tcolor = (n) => (n >= 75 ? "var(--good)" : n >= 60 ? "var(--warn)" : "var(--bad)");
const loading = () => '<div class="loading"><span class="spinner"></span>Loading…</div>';

function ring(score, label) {
  return `<div class="ring" style="background:conic-gradient(${tcolor(score)} ${score * 3.6}deg,var(--line) 0)"><div>${score}</div></div>` +
    (label ? `<p class="muted" style="text-align:center;margin:0">${esc(label)}</p>` : "");
}

function bars(breakdown) {
  return breakdown.map((b) => {
    const pct = Math.round((b.points / b.max) * 100);
    return `<div class="row small"><b>${esc(b.label)}</b><span class="muted">${b.points} / ${b.max}</span></div>
      <div class="bar ${tone(pct)}"><span style="width:${pct}%"></span></div>
      <div class="muted small" style="margin:-8px 0 12px">${esc(b.note)}</div>`;
  }).join("");
}

function lineChart(points) {
  if (!points.length) return "";
  const W = 560, H = 230, L = 34, R = 26, T = 14, B = 34;
  const x = (i) => (points.length === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (points.length - 1));
  const y = (v) => T + (1 - v / 100) * (H - T - B);
  const grid = [0, 25, 50, 75, 100].map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join("");
  const path = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.score).toFixed(1)}`).join(" ");
  const step = Math.ceil(points.length / 6);
  const dots = points.map((p, i) => `<a href="#analysis/${p.id}"><circle cx="${x(i)}" cy="${y(p.score)}" r="5" fill="${tcolor(p.score)}" stroke="var(--surface)" stroke-width="2"><title>${esc(p.date)}: ${p.score}/100</title></circle></a>` +
    (i % step === 0 || i === points.length - 1 ? `<text x="${x(i)}" y="${H - 10}" text-anchor="middle">${esc(p.date.slice(0, 6))}</text>` : "")).join("");
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Resume score over time"><g class="grid">${grid}</g>
    <path d="${path}" fill="none" stroke="var(--acc)" stroke-width="2.5" stroke-linejoin="round"/>${dots}</svg>`;
}

function chips(list, cls) { return list.map((k) => `<span class="kw ${cls || ""}">${esc(k)}</span>`).join(""); }

function jobCard(j) {
  const eligible = j.eligible ? '<span class="pill g">Eligible</span>' : "";
  return `<div class="card job"><div class="row"><h3>${esc(j.title)}</h3><span class="score" style="color:${tcolor(j.score)}">${j.score}%</span></div>
    <div class="meta">${esc(j.company)} · ${esc(j.location)} · ${esc(j.type)} · ${esc(j.salary)}</div>
    <div class="bar ${tone(j.score)}"><span style="width:${j.score}%"></span></div>
    <div class="row wrap" style="justify-content:flex-start;gap:6px;margin-bottom:8px"><span class="pill">${esc(j.fit)}</span>${eligible}<span class="pill">${esc(j.level)}${j.min_exp ? " · " + j.min_exp + "+ yrs" : ""}</span></div>
    <p class="muted small">${esc(j.description)}</p>
    ${j.required_have.length ? `<div class="sec-title">You have</div>${chips(j.required_have, "hit")}` : ""}
    ${j.required_missing.length ? `<div class="sec-title">Required skills to add</div>${chips(j.required_missing, "miss")}` : ""}
    <button class="btn ghost small" style="margin-top:10px" data-tailor="${j.id}">Tailor resume to this role</button></div>`;
}

function historyTable(rows, withActions) {
  return `<div class="scroll"><table><thead><tr><th>File</th><th>Target role</th><th>Score</th><th>Date</th>${withActions ? "<th></th>" : ""}</tr></thead><tbody>` +
    rows.map((h) => `<tr class="click" data-open="${h.id}"><td>${esc(h.file)}</td><td>${esc(h.role)}</td><td>${pill(h.score)}</td><td class="muted">${esc(h.date)}</td>` +
      (withActions ? `<td style="text-align:right"><button class="btn danger small" data-del="${h.id}">Delete</button></td>` : "") + "</tr>").join("") + "</tbody></table></div>";
}

function emptyState(msg) {
  return `<div class="card empty"><h2>No analyses yet</h2><p class="muted">${esc(msg)}</p><a class="btn" href="#analyze">Analyze your first resume</a></div>`;
}

function bindRows(root) {
  root.querySelectorAll("[data-open]").forEach((tr) => (tr.onclick = (e) => { if (e.target.closest("[data-del]")) return; location.hash = "analysis/" + tr.dataset.open; }));
  root.querySelectorAll("[data-del]").forEach((b) => (b.onclick = async (e) => {
    e.stopPropagation();
    if (!confirm("Delete this analysis permanently?")) return;
    try { await api("/api/analyses/" + b.dataset.del, { method: "DELETE" }); toast("Analysis deleted"); render(); } catch (err) { toast(err.message); }
  }));
}

function bindTailor(root, jobs) {
  root.querySelectorAll("[data-tailor]").forEach((b) => (b.onclick = () => {
    const j = jobs.find((x) => String(x.id) === b.dataset.tailor);
    state.tailor = { role: j.title, jd: `${j.title} at ${j.company}\n${j.description}\nRequired skills: ${j.required.join(", ")}.\nPreferred skills: ${j.preferred.join(", ")}.` };
    location.hash = "analyze";
  }));
}

/* ---------------------------------------------------------------- auth */
let mode = "in";
function setMode(m) {
  mode = m;
  $("#tIn").className = m === "in" ? "on" : "";
  $("#tUp").className = m === "up" ? "on" : "";
  $("#nameWrap").classList.toggle("hide", m === "in");
  $("#authBtn").textContent = m === "in" ? "Sign in" : "Create account";
  $("#pw").autocomplete = m === "in" ? "current-password" : "new-password";
  $("#err").textContent = "";
}
$("#tIn").onclick = () => setMode("in");
$("#tUp").onclick = () => setMode("up");
$("#authForm").onsubmit = async (e) => {
  e.preventDefault();
  const btn = $("#authBtn");
  const body = { email: $("#em").value.trim(), password: $("#pw").value, name: $("#nm").value.trim() };
  if (!/^\S+@\S+\.\S+$/.test(body.email)) { $("#err").textContent = "Enter a valid email address."; return; }
  if (body.password.length < 6) { $("#err").textContent = "Password must be at least 6 characters."; return; }
  btn.disabled = true;
  try {
    const data = await api(mode === "in" ? "/api/login" : "/api/register", { json: body });
    state.user = data.user;
    $("#pw").value = "";
    $("#err").textContent = "";
    location.hash = "dashboard";
    render();
  } catch (err) { $("#err").textContent = err.message; }
  btn.disabled = false;
};
$("#logout").onclick = async (e) => {
  e.preventDefault();
  try { await api("/api/logout", { method: "POST" }); } catch (x) { /* ignore */ }
  state.user = null; location.hash = ""; render();
};
$("#newBtn").onclick = () => (location.hash = "analyze");
$("#menuBtn").onclick = () => $("#side").classList.toggle("open");

/* ---------------------------------------------------------------- views */
const views = {
  async dashboard(root) {
    const d = await api("/api/dashboard");
    if (d.empty) { root.innerHTML = emptyState("Upload a resume to see your score, skill map and matching jobs here."); return; }
    const s = d.stats;
    const change = s.count > 1 ? `<small class="${s.change >= 0 ? "up" : "down"}">${s.change >= 0 ? "▲" : "▼"} ${Math.abs(s.change)} since first</small>` : "";
    const maxCat = Math.max(...d.skill_categories.map((c) => c.count), 1);
    root.innerHTML = `<div class="grid g4">${[["Latest score", s.latest, change], ["Best score", s.best, ""], ["Average", s.average, ""], ["Jobs you are eligible for", s.eligible_jobs, ""]]
      .map((c) => `<div class="card stat"><span class="muted">${c[0]}</span><b>${c[1]}</b>${c[2]}</div>`).join("")}</div>
      <div class="grid g2 mt"><div class="card"><div class="row"><h2>Score over time</h2><span class="muted small">${s.count} analyses</span></div>${lineChart(d.trend)}</div>
      <div class="card"><div class="row"><h2>Latest breakdown</h2><a href="#analysis/${d.latest.id}" class="small">Open report</a></div>${bars(d.latest.breakdown)}</div></div>
      <div class="card mt"><div class="row"><h2>Best job matches for you</h2><a href="#jobs" class="small">See all</a></div><div class="grid g2e" id="dj">${d.top_jobs.map(jobCard).join("")}</div></div>
      <div class="grid g2e mt"><div class="card"><h2>Skills to learn next</h2><p class="muted small">Most common gaps across your best matching jobs.</p>${chips(d.skill_gaps.map((g) => g.skill), "miss") || '<p class="muted">No gaps found. Nice work.</p>'}
        <h3 style="margin-top:18px">Next best actions</h3>${d.latest.fixes.map((f) => `<div class="fix ${f.level}"><b>${f.level}</b>${esc(f.text)}</div>`).join("")}</div>
      <div class="card"><h2>Your skills by area</h2>${d.skill_categories.map((c) => `<div class="row small"><span>${esc(c.category)}</span><span class="muted">${c.count}</span></div><div class="bar"><span style="width:${(c.count / maxCat) * 100}%"></span></div>`).join("")}</div></div>
      <div class="card mt"><h2>Recent analyses</h2>${historyTable(d.recent, false)}</div>`;
    bindRows(root); bindTailor(root, d.top_jobs);
  },

  async analyze(root) {
    const $ = (sel) => root.querySelector(sel); // scoped to this view
    const t = state.tailor; state.tailor = null; state.file = null;
    const ai = state.config.ai_coach ? '<label style="display:flex;gap:8px;align-items:center;font-weight:400"><input type="checkbox" id="ai" style="width:auto"> Add an AI coach review (uses the Claude API)</label>' : "";
    root.innerHTML = `<div class="card" style="max-width:760px">${t ? `<div class="fix low">Tailoring for <b>${esc(t.role)}</b>. The job description is filled in below. Upload your resume to see how well you match.</div>` : ""}
      <div class="drop" id="drop" tabindex="0" role="button">Drop your resume here (PDF, DOCX or TXT, up to 5 MB) or click to choose</div>
      <input type="file" id="file" class="hide" accept=".pdf,.docx,.txt,.md">
      <label for="rt">…or paste the resume text</label><textarea id="rt" rows="8" placeholder="Paste your resume here"></textarea>
      <div class="grid g2e"><div><label for="role">Target role (optional)</label><input id="role" placeholder="e.g. Data Analyst" value="${esc(t ? t.role : "")}"></div><div></div></div>
      <label for="jd">Job description (optional, improves keyword matching)</label><textarea id="jd" rows="6" placeholder="Paste the job description you are targeting">${esc(t ? t.jd : "")}</textarea>
      <div style="margin-top:12px">${ai}</div><div class="err" id="aerr" role="alert"></div>
      <button class="btn" id="run" style="margin-top:6px">Analyze resume</button></div>`;
    const drop = $("#drop"), f = $("#file");
    const pick = (file) => { if (!file) return; state.file = file; drop.textContent = "Selected: " + file.name; };
    drop.onclick = () => f.click();
    drop.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); f.click(); } };
    f.onchange = () => pick(f.files[0]);
    drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
    drop.ondragleave = () => drop.classList.remove("over");
    drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); pick(e.dataTransfer.files[0]); };
    $("#run").onclick = async () => {
      const fd = new FormData();
      if (state.file) fd.append("file", state.file);
      fd.append("resume_text", $("#rt").value);
      fd.append("job_description", $("#jd").value);
      fd.append("target_role", $("#role").value);
      if ($("#ai") && $("#ai").checked) fd.append("use_ai", "1");
      const btn = $("#run");
      btn.disabled = true; btn.innerHTML = '<span class="spinner"></span>Analyzing…'; $("#aerr").textContent = "";
      try {
        const r = await api("/api/analyze", { method: "POST", body: fd });
        toast("Analysis saved to history");
        location.hash = "analysis/" + r.id;
      } catch (err) { $("#aerr").textContent = err.message; btn.disabled = false; btn.textContent = "Analyze resume"; }
    };
  },

  async analysis(root, id) {
    const $ = (sel) => root.querySelector(sel); // scoped to this view
    const a = await api("/api/analyses/" + id);
    const r = a.result, st = r.stats;
    const delta = a.previous_score == null ? "" : `<span class="${a.score >= a.previous_score ? "up" : "down"}"><b>${a.score >= a.previous_score ? "▲ +" : "▼ "}${a.score - a.previous_score}</b> vs previous (${a.previous_score})</span>`;
    const skillBlocks = Object.entries(r.skills).map(([c, l]) => `<div class="sec-title">${esc(c)}</div>${chips(l, "hit")}`).join("") || '<p class="muted">No recognised technical skills yet. Add a Skills section.</p>';
    const jd = r.jd ? `<div class="card"><h2>Job description match</h2><p class="muted small">Match ${r.jd.match}% · text similarity ${r.jd.similarity}%</p>
      <div class="sec-title">Skills you have</div>${chips(r.jd.hit, "hit") || '<span class="muted">None</span>'}
      <div class="sec-title">Skills missing</div>${chips(r.jd.miss, "miss") || '<span class="muted">None. Nice work.</span>'}
      ${r.jd.extra_terms.length ? `<div class="sec-title">Other frequent terms not in your resume</div>${chips(r.jd.extra_terms)}` : ""}</div>` : "";
    const weak = r.weak_phrases.length ? `<div class="card"><h2>Weak phrases found</h2>${r.weak_phrases.map((w) => `<div class="fix"><s>${esc(w.phrase)}</s> → ${esc(w.suggestion)}</div>`).join("")}</div>` : "";
    const secs = ["summary", "experience", "education", "skills", "projects"].map((s) => `<span class="kw ${r.sections.found.includes(s) ? "hit" : "miss"}">${s}</span>`).join("");
    root.innerHTML = `<div class="row wrap noprint" style="margin-bottom:14px"><div class="muted">${esc(a.file)} · ${esc(a.role)} · ${esc(a.date)}</div>
      <div class="row"><button class="btn ghost small" id="print">Print / Save as PDF</button><button class="btn danger small" id="del">Delete</button></div></div>
      <div class="grid g2e"><div class="card">${ring(a.score, r.rating)}<p style="text-align:center;margin:8px 0 4px">${delta}</p><p class="muted" style="text-align:center">${esc(r.summary)}</p>
        <div class="row small wrap" style="justify-content:center;gap:16px"><span><b>${st.words}</b> words</span><span><b>${st.skill_count}</b> skills</span><span><b>${st.quantified}</b> quantified</span><span><b>${st.years_experience}</b> yrs exp.</span></div></div>
        <div class="card"><h2>Score breakdown</h2>${bars(r.breakdown)}</div></div>
      <div class="grid g2e mt"><div class="card"><h2>Skills found</h2>${skillBlocks}${r.soft_skills.length ? `<div class="sec-title">Soft skills</div>${chips(r.soft_skills, "soft")}` : ""}<div class="sec-title">Sections</div>${secs}</div>${jd || weak}</div>
      ${jd && weak ? `<div class="mt">${weak}</div>` : ""}
      <div class="card mt"><h2>What to fix</h2>${r.fixes.map((f) => `<div class="fix ${f.level}"><b>${f.level}</b>${esc(f.text)}</div>`).join("")}</div>
      ${r.ai_review ? `<div class="card mt"><h2>AI coach review</h2><div class="review">${esc(r.ai_review)}</div></div>` : ""}
      <div class="card mt"><div class="row"><h2>Jobs you can apply for</h2><a href="#jobs" class="small noprint">See all matches</a></div><div class="grid g2e" id="aj">${a.top_jobs.map(jobCard).join("")}</div></div>
      <div class="card mt"><h2>Skills to learn next</h2>${chips(a.skill_gaps.map((g) => g.skill), "miss") || '<p class="muted">No gaps. Nice work.</p>'}</div>`;
    $("#print").onclick = () => window.print();
    $("#del").onclick = async () => {
      if (!confirm("Delete this analysis permanently?")) return;
      await api("/api/analyses/" + id, { method: "DELETE" }); toast("Analysis deleted"); location.hash = "history";
    };
    bindTailor(root, a.top_jobs);
  },

  async history(root) {
    const { analyses } = await api("/api/analyses");
    if (!analyses.length) { root.innerHTML = emptyState("Every resume you analyze is saved here so you can track progress."); return; }
    const pts = analyses.slice().reverse().map((h) => ({ id: h.id, score: h.score, date: h.date }));
    root.innerHTML = `<div class="card"><h2>Progress</h2>${lineChart(pts)}</div><div class="card mt">${historyTable(analyses, true)}</div>`;
    bindRows(root);
  },

  async jobs(root) {
    const $ = (sel) => root.querySelector(sel); // scoped to this view
    const sel = Number(new URLSearchParams(location.hash.split("?")[1] || "").get("analysis")) || "";
    const [list, d] = await Promise.all([api("/api/analyses"), api("/api/jobs" + (sel ? "?analysis_id=" + sel : ""))]);
    if (!d.analysis) { root.innerHTML = emptyState("Analyze a resume first, then Redline can recommend jobs you are eligible for."); return; }
    let filter = "all", q = "", shown = 12;
    root.innerHTML = `<div class="card"><div class="row wrap"><div><b>Matching based on:</b> ${esc(d.analysis.file)} · ${esc(d.analysis.date)} · ${pill(d.analysis.score)}</div>
      <select id="pick" style="width:auto;max-width:300px" aria-label="Choose analysis">${list.analyses.map((a) => `<option value="${a.id}" ${a.id === d.analysis.id ? "selected" : ""}>${esc(a.file)} · ${esc(a.date)} (${a.score})</option>`).join("")}</select></div>
      <div class="sec-title">Skills to learn next</div>${chips(d.skill_gaps.map((g) => g.skill), "miss") || '<span class="muted">No gaps found.</span>'}</div>
      <div class="row wrap mt noprint"><div class="row" style="gap:6px"><button class="chip on" data-f="all">All</button><button class="chip" data-f="eligible">Eligible</button><button class="chip" data-f="strong">Strong match</button></div>
      <input id="q" placeholder="Search title, company, skill…" style="max-width:280px" aria-label="Search jobs"></div>
      <div class="grid g2e mt" id="jl"></div><div style="text-align:center;margin-top:16px"><button class="btn ghost hide" id="more">Show more</button></div>`;
    const draw = () => {
      const m = d.jobs.filter((j) => (filter === "all" || (filter === "eligible" && j.eligible) || (filter === "strong" && j.fit === "Strong match")) &&
        (!q || [j.title, j.company, j.location, ...j.required, ...j.preferred].join(" ").toLowerCase().includes(q)));
      $("#jl").innerHTML = m.slice(0, shown).map(jobCard).join("") || '<div class="card muted">No jobs match this filter.</div>';
      $("#more").classList.toggle("hide", m.length <= shown);
      bindTailor($("#jl"), d.jobs);
    };
    $("#pick").onchange = (e) => (location.hash = "jobs?analysis=" + e.target.value);
    root.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => { filter = b.dataset.f; shown = 12; root.querySelectorAll("[data-f]").forEach((x) => x.classList.toggle("on", x === b)); draw(); }));
    $("#q").oninput = (e) => { q = e.target.value.trim().toLowerCase(); shown = 12; draw(); };
    $("#more").onclick = () => { shown += 12; draw(); };
    draw();
  },

  async settings(root) {
    const $ = (sel) => root.querySelector(sel); // scoped to this view
    const theme = document.documentElement.getAttribute("data-theme") || "";
    root.innerHTML = `<div class="grid g2e"><div class="card"><h2>Profile</h2><label for="sn">Name</label><input id="sn" value="${esc(state.user.name)}"><label for="se">Email</label><input id="se" type="email" value="${esc(state.user.email)}">
      <label for="th">Theme</label><select id="th"><option value="">Match my device</option><option value="light">Light</option><option value="dark">Dark</option></select>
      <div class="err" id="perr"></div><button class="btn" id="save" style="margin-top:8px">Save changes</button></div>
      <div class="card"><h2>Change password</h2><label for="cp">Current password</label><input id="cp" type="password" autocomplete="current-password"><label for="np">New password</label><input id="np" type="password" autocomplete="new-password">
      <div class="err" id="werr"></div><button class="btn" id="pwb" style="margin-top:8px">Update password</button></div></div>
      <div class="card mt"><h2>Your data</h2><p class="muted">Member since ${esc(state.user.joined)}. Resume text is stored only in this app's local database.</p>
      <button class="btn danger small" id="clear">Delete all my analyses</button> <button class="btn danger small" id="kill">Delete my account</button></div>`;
    $("#th").value = theme;
    $("#th").onchange = (e) => {
      const v = e.target.value;
      v ? document.documentElement.setAttribute("data-theme", v) : document.documentElement.removeAttribute("data-theme");
      try { v ? localStorage.setItem("redline-theme", v) : localStorage.removeItem("redline-theme"); } catch (x) { /* ignore */ }
    };
    $("#save").onclick = async () => {
      try { const r = await api("/api/me", { method: "PUT", json: { name: $("#sn").value, email: $("#se").value } }); state.user = r.user; $("#perr").textContent = ""; toast("Changes saved"); }
      catch (err) { $("#perr").textContent = err.message; }
    };
    $("#pwb").onclick = async () => {
      try { await api("/api/password", { method: "PUT", json: { current: $("#cp").value, new: $("#np").value } }); $("#cp").value = $("#np").value = ""; $("#werr").textContent = ""; toast("Password updated"); }
      catch (err) { $("#werr").textContent = err.message; }
    };
    $("#clear").onclick = async () => { if (confirm("Delete ALL your analyses? This cannot be undone.")) { await api("/api/analyses", { method: "DELETE" }); toast("History cleared"); } };
    $("#kill").onclick = async () => {
      if (!confirm("Permanently delete your account and all data?")) return;
      await api("/api/me", { method: "DELETE" }); state.user = null; location.hash = ""; render();
    };
  },
};

/* ---------------------------------------------------------------- router */
let renderToken = 0;
async function render() {
  const authed = !!state.user;
  $("#login").classList.toggle("hide", authed);
  $("#app").classList.toggle("hide", !authed);
  if (!authed) return;
  const parts = location.hash.slice(1).split("?")[0].split("/");
  let name = parts[0];
  if (!ROUTES[name]) name = "dashboard";
  $("#title").textContent = name === "dashboard" ? "Welcome back, " + state.user.name.split(" ")[0] : ROUTES[name][0];
  $("#sub").textContent = ROUTES[name][1];
  document.querySelectorAll("aside a[data-r]").forEach((a) => a.classList.toggle("on", a.dataset.r === name || (name === "analysis" && a.dataset.r === "history")));
  $("#side").classList.remove("open");
  const token = ++renderToken;
  const box = document.createElement("div");
  box.innerHTML = loading();
  $("#view").replaceChildren(box);
  try {
    await views[name](box, parts[1]);
  } catch (err) {
    if (token === renderToken) box.innerHTML = `<div class="card"><h2>Something went wrong</h2><p class="muted">${esc(err.message)}</p><button class="btn" onclick="render()">Try again</button></div>`;
  }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", render);

(async function init() {
  try { state.config = await api("/api/config"); } catch (e) { /* ignore */ }
  try { state.user = (await api("/api/me")).user; } catch (e) { state.user = null; }
  render();
})();
