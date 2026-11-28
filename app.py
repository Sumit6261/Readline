"""Redline - AI Resume Analyzer (Flask backend).

Run:  python app.py      then open  http://127.0.0.1:5000
"""
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Flask, g, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from analyzer import ai_coach, engine, matcher
from analyzer.parser import ParseError, extract_text
from analyzer.skills import flat

BASE = os.path.dirname(os.path.abspath(__file__))
INSTANCE = os.path.join(BASE, "instance")
os.makedirs(INSTANCE, exist_ok=True)
DB_PATH = os.environ.get("REDLINE_DB", os.path.join(INSTANCE, "redline.db"))


def _secret_key():
    path = os.path.join(INSTANCE, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as fh:
            fh.write(secrets.token_hex(32))
    with open(path) as fh:
        return fh.read().strip()


app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or _secret_key(),
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 MB upload limit
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    target_role TEXT NOT NULL,
    job_description TEXT NOT NULL DEFAULT '',
    score INTEGER NOT NULL,
    resume_text TEXT NOT NULL,
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_analyses_user ON analyses(user_id, created_at);
"""


# ----------------------------------------------------------------------------- database helpers
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ----------------------------------------------------------------------------- auth helpers
def api_error(msg, code=400):
    return jsonify({"error": msg}), code


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        uid = session.get("uid")
        if not uid:
            return api_error("Please sign in.", 401)
        row = db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if not row:
            session.clear()
            return api_error("Please sign in.", 401)
        g.user = row
        return fn(*a, **kw)
    return wrapper


def user_json(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"], "joined": row["created_at"][:10]}


EMAIL_RX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def check_password(pw):
    if len(pw) < 6:
        return "Password must be at least 6 characters."
    return None


# ----------------------------------------------------------------------------- pages
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/config")
def config():
    return jsonify({"ai_coach": ai_coach.enabled(), "jobs": len(matcher.load_jobs())})


# ----------------------------------------------------------------------------- auth API
@app.post("/api/register")
def register():
    d = request.get_json(silent=True) or {}
    name, email, pw = (d.get("name") or "").strip(), (d.get("email") or "").strip().lower(), d.get("password") or ""
    if not name:
        return api_error("Enter your full name.")
    if not EMAIL_RX.match(email):
        return api_error("Enter a valid email address.")
    if check_password(pw):
        return api_error(check_password(pw))
    if db().execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        return api_error("An account with this email already exists.", 409)
    cur = db().execute("INSERT INTO users (name, email, password_hash, created_at) VALUES (?,?,?,?)",
                       (name[:80], email, generate_password_hash(pw), now()))
    db().commit()
    session.clear()
    session["uid"] = cur.lastrowid
    row = db().execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify({"user": user_json(row)}), 201


@app.post("/api/login")
def login():
    d = request.get_json(silent=True) or {}
    email, pw = (d.get("email") or "").strip().lower(), d.get("password") or ""
    row = db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not check_password_hash(row["password_hash"], pw):
        return api_error("Incorrect email or password.", 401)
    session.clear()
    session["uid"] = row["id"]
    return jsonify({"user": user_json(row)})


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})


@app.get("/api/me")
def me():
    uid = session.get("uid")
    row = db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone() if uid else None
    return jsonify({"user": user_json(row) if row else None})


@app.put("/api/me")
@login_required
def update_me():
    d = request.get_json(silent=True) or {}
    name, email = (d.get("name") or "").strip(), (d.get("email") or "").strip().lower()
    if not name:
        return api_error("Name cannot be empty.")
    if not EMAIL_RX.match(email):
        return api_error("Enter a valid email address.")
    clash = db().execute("SELECT 1 FROM users WHERE email = ? AND id != ?", (email, g.user["id"])).fetchone()
    if clash:
        return api_error("That email is already used by another account.", 409)
    db().execute("UPDATE users SET name = ?, email = ? WHERE id = ?", (name[:80], email, g.user["id"]))
    db().commit()
    row = db().execute("SELECT * FROM users WHERE id = ?", (g.user["id"],)).fetchone()
    return jsonify({"user": user_json(row)})


@app.put("/api/password")
@login_required
def change_password():
    d = request.get_json(silent=True) or {}
    if not check_password_hash(g.user["password_hash"], d.get("current") or ""):
        return api_error("Current password is incorrect.", 403)
    if check_password(d.get("new") or ""):
        return api_error(check_password(d.get("new") or ""))
    db().execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(d["new"]), g.user["id"]))
    db().commit()
    return jsonify({"ok": True})


@app.delete("/api/me")
@login_required
def delete_me():
    db().execute("DELETE FROM users WHERE id = ?", (g.user["id"],))
    db().commit()
    session.clear()
    return jsonify({"ok": True})


# ----------------------------------------------------------------------------- analysis API
def run_analysis(text, jd, filename, target_role, user_id, with_ai=False, created_at=None):
    """Analyze a resume, store it and return the saved record."""
    result = engine.analyze(text, jd)
    if with_ai:
        result["ai_review"] = ai_coach.coach(text, result, jd)
    cur = db().execute(
        "INSERT INTO analyses (user_id, filename, target_role, job_description, score, resume_text, result_json, created_at) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (user_id, filename[:120], target_role[:80], jd, result["score"], text, json.dumps(result), created_at or now()))
    db().commit()
    return cur.lastrowid, result


def jobs_for(text, result, limit=None):
    return matcher.recommend(text, flat(result["skills"]), result["stats"]["years_experience"], limit)


def pretty_date(ts):
    return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S").strftime("%d %b %Y")


def summary_row(r):
    return {"id": r["id"], "file": r["filename"], "role": r["target_role"], "score": r["score"],
            "date": pretty_date(r["created_at"]), "created_at": r["created_at"]}


@app.post("/api/analyze")
@login_required
def analyze_api():
    jd = (request.form.get("job_description") or "").strip()
    role = (request.form.get("target_role") or "").strip()
    pasted = (request.form.get("resume_text") or "").strip()
    upload = request.files.get("file")
    filename = "Pasted resume"
    if upload and upload.filename:
        try:
            text = extract_text(upload.filename, upload.read())
        except ParseError as exc:
            return api_error(str(exc), 422)
        filename = os.path.basename(upload.filename)
    elif len(pasted) >= 80:
        text = pasted
    else:
        return api_error("Upload a resume file or paste at least a few lines of resume text.", 422)
    if not role:
        role = "Custom job" if jd else "General"
    use_ai = request.form.get("use_ai") == "1" and ai_coach.enabled()
    aid, result = run_analysis(text, jd, filename, role, g.user["id"], use_ai)
    return jsonify({"id": aid})


@app.get("/api/analyses")
@login_required
def list_analyses():
    rows = db().execute("SELECT id, filename, target_role, score, created_at FROM analyses "
                        "WHERE user_id = ? ORDER BY created_at DESC, id DESC", (g.user["id"],)).fetchall()
    return jsonify({"analyses": [summary_row(r) for r in rows]})


def _own(aid):
    return db().execute("SELECT * FROM analyses WHERE id = ? AND user_id = ?", (aid, g.user["id"])).fetchone()


@app.get("/api/analyses/<int:aid>")
@login_required
def get_analysis(aid):
    row = _own(aid)
    if not row:
        return api_error("Analysis not found.", 404)
    result = json.loads(row["result_json"])
    recs = jobs_for(row["resume_text"], result)
    prev = db().execute("SELECT score FROM analyses WHERE user_id = ? AND (created_at < ? OR (created_at = ? AND id < ?)) "
                        "ORDER BY created_at DESC, id DESC LIMIT 1",
                        (g.user["id"], row["created_at"], row["created_at"], row["id"])).fetchone()
    return jsonify({**summary_row(row), "result": result, "has_jd": bool(row["job_description"]),
                    "previous_score": prev["score"] if prev else None,
                    "top_jobs": recs[:5], "skill_gaps": matcher.skill_gaps(recs)})


@app.delete("/api/analyses/<int:aid>")
@login_required
def delete_analysis(aid):
    if not _own(aid):
        return api_error("Analysis not found.", 404)
    db().execute("DELETE FROM analyses WHERE id = ?", (aid,))
    db().commit()
    return jsonify({"ok": True})


@app.delete("/api/analyses")
@login_required
def clear_analyses():
    db().execute("DELETE FROM analyses WHERE user_id = ?", (g.user["id"],))
    db().commit()
    return jsonify({"ok": True})


# ----------------------------------------------------------------------------- jobs + dashboard
@app.get("/api/jobs")
@login_required
def jobs_api():
    aid = request.args.get("analysis_id", type=int)
    if aid:
        row = _own(aid)
    else:
        row = db().execute("SELECT * FROM analyses WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
                           (g.user["id"],)).fetchone()
    if not row:
        return jsonify({"analysis": None, "jobs": [], "skill_gaps": []})
    result = json.loads(row["result_json"])
    recs = jobs_for(row["resume_text"], result)
    return jsonify({"analysis": summary_row(row), "jobs": recs, "skill_gaps": matcher.skill_gaps(recs)})


@app.get("/api/dashboard")
@login_required
def dashboard():
    rows = db().execute("SELECT * FROM analyses WHERE user_id = ? ORDER BY created_at ASC, id ASC",
                        (g.user["id"],)).fetchall()
    if not rows:
        return jsonify({"empty": True})
    scores = [r["score"] for r in rows]
    latest = rows[-1]
    result = json.loads(latest["result_json"])
    recs = jobs_for(latest["resume_text"], result)
    cats = {c: len(v) for c, v in result["skills"].items()}
    return jsonify({
        "empty": False,
        "stats": {"latest": scores[-1], "best": max(scores), "average": round(sum(scores) / len(scores)),
                  "count": len(scores), "change": scores[-1] - scores[0] if len(scores) > 1 else 0,
                  "eligible_jobs": sum(1 for j in recs if j["eligible"])},
        "trend": [{"id": r["id"], "score": r["score"], "date": pretty_date(r["created_at"])} for r in rows],
        "latest": {"id": latest["id"], "file": latest["filename"], "rating": result["rating"],
                   "breakdown": result["breakdown"], "fixes": result["fixes"][:3]},
        "skill_categories": sorted(({"category": c, "count": n} for c, n in cats.items()), key=lambda x: -x["count"]),
        "top_jobs": recs[:4],
        "skill_gaps": matcher.skill_gaps(recs, top_n=6),
        "recent": [summary_row(r) for r in reversed(rows[-5:])],
    })


@app.errorhandler(413)
def too_large(_e):
    return api_error("File is too large. Maximum size is 5 MB.", 413)


@app.errorhandler(404)
def not_found(_e):
    if request.path.startswith("/api/"):
        return api_error("Not found.", 404)
    return render_template("index.html")


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("\n  Redline is running ->  http://127.0.0.1:%d\n" % port)
    app.run(host="127.0.0.1", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
