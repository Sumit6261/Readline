"""Optional LLM feedback (Anthropic Claude API).

Disabled unless the environment variable ANTHROPIC_API_KEY is set. The rest of the project
(scoring, skill extraction, job matching) works fully offline without it.
"""
import json
import os
import urllib.request


def enabled():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def coach(resume_text, result, jd=""):
    """Return a short written review, or None if unavailable / failed."""
    if not enabled():
        return None
    prompt = (
        "You are a friendly, honest career coach reviewing a resume for an Indian student/early-career candidate.\n"
        "Automatic analysis: score %d/100; skills found: %s; fixes flagged: %s.\n"
        "%s\n"
        "Write a review in under 180 words: 2 strengths, 3 specific improvements with example rewrites of weak bullets, "
        "and one closing tip. Plain text, no markdown headings.\n\nRESUME:\n%s"
        % (result["score"], ", ".join(sorted({s for v in result["skills"].values() for s in v})) or "none",
           "; ".join(f["text"] for f in result["fixes"][:4]),
           ("Target job description:\n" + jd[:1500]) if jd else "No target job given.",
           resume_text[:6000]))
    body = json.dumps({"model": os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6"), "max_tokens": 500,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body, method="POST",
        headers={"content-type": "application/json", "x-api-key": os.environ["ANTHROPIC_API_KEY"],
                 "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.load(resp)
        return "".join(b.get("text", "") for b in data.get("content", [])).strip() or None
    except Exception:
        return None
