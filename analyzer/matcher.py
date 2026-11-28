"""Job recommendation engine.

For each job we compute a match score from four signals:

  55%  required skills the candidate already has
  15%  preferred (nice to have) skills
  20%  TF-IDF cosine similarity between the resume text and the job text (ML / NLP)
  10%  experience fit (years of experience vs job minimum)

A job is marked "eligible" when the candidate has at least 60% of the required skills
and meets the minimum experience (with 1 year of tolerance).
"""
import json
import os

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

JOBS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "jobs.json")

_cache = {"mtime": None, "jobs": None, "vec": None, "matrix": None}


def _job_doc(j):
    # required skills are repeated so that they weigh more in the TF-IDF vector
    return " ".join([j["title"]] * 2 + j["required"] * 2 + j["preferred"] + [j["description"]])


def load_jobs():
    mtime = os.path.getmtime(JOBS_FILE)
    if _cache["mtime"] != mtime:
        with open(JOBS_FILE, encoding="utf-8") as fh:
            jobs = json.load(fh)
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        matrix = vec.fit_transform([_job_doc(j) for j in jobs])
        _cache.update(mtime=mtime, jobs=jobs, vec=vec, matrix=matrix)
    return _cache["jobs"]


def recommend(resume_text, resume_skills, years, limit=None):
    """Return jobs sorted by match score (highest first)."""
    jobs = load_jobs()
    sims = linear_kernel(_cache["vec"].transform([resume_text]), _cache["matrix"])[0]
    have = set(resume_skills)
    out = []
    for job, sim in zip(jobs, sims):
        req, pref = set(job["required"]), set(job["preferred"])
        req_hit, pref_hit = req & have, pref & have
        req_frac = len(req_hit) / len(req) if req else 0
        pref_frac = len(pref_hit) / len(pref) if pref else 0
        gap = job["min_exp"] - years
        exp_fit = 1.0 if gap <= 0 else max(0.0, 1 - gap / 3)
        score = 100 * (0.55 * req_frac + 0.15 * pref_frac + 0.20 * min(sim / 0.35, 1) + 0.10 * exp_fit)
        eligible = req_frac >= 0.6 and gap <= 1
        if eligible and score >= 65:
            fit = "Strong match"
        elif eligible or score >= 45:
            fit = "Good match"
        else:
            fit = "Stretch"
        out.append({
            **job,
            "score": round(score),
            "fit": fit,
            "eligible": bool(eligible),
            "similarity": round(float(sim) * 100),
            "required_have": sorted(req_hit),
            "required_missing": sorted(req - have),
            "preferred_have": sorted(pref_hit),
            "preferred_missing": sorted(pref - have),
            "exp_gap": max(0, round(gap, 1)),
        })
    out.sort(key=lambda j: (-j["score"], j["title"]))
    return out[:limit] if limit else out


def skill_gaps(recs, top_n=10, top_jobs=8):
    """Skills missing most often across the best matching jobs (what to learn next)."""
    counts = {}
    for j in recs[:top_jobs]:
        for s in j["required_missing"]:
            counts[s] = counts.get(s, 0) + 2
        for s in j["preferred_missing"]:
            counts[s] = counts.get(s, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"skill": s, "demand": c} for s, c in ranked[:top_n]]
