"""Resume analysis engine.

Pipeline
--------
1. Detect sections (Summary / Experience / Education / Skills / Projects).
2. Extract skills using the taxonomy in skills.py (rule based NLP).
3. Measure writing quality: action verbs, weak phrases, quantified achievements.
4. If a job description is supplied: compare skills and compute TF-IDF cosine similarity.
5. Combine everything into a 0-100 score with an explainable breakdown.
"""
import re
from datetime import date

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .skills import extract_skills, extract_soft, flat

# ----------------------------------------------------------------------------- constants
SECTION_PATTERNS = {
    "summary": r"summary|objective|profile|about me|career objective",
    "experience": r"experience|employment|work history|internships?",
    "education": r"education|academic|qualifications?",
    "skills": r"skills|technologies|technical proficiency|core competencies|tools",
    "projects": r"projects?|academic projects|personal projects",
    "certifications": r"certifications?|courses|achievements|awards|accomplishments",
}

ACTION_VERBS = set("""
achieved analyzed analysed architected automated built championed collaborated completed configured created
cut debugged decreased delivered deployed designed developed directed drove earned engineered enhanced established
evaluated executed expanded facilitated founded generated grew guided implemented improved increased initiated
integrated introduced launched led maintained managed mentored migrated modernized negotiated optimized organized
orchestrated owned partnered performed planned presented produced programmed published reduced refactored
researched resolved restructured revamped saved scaled secured shipped simplified solved spearheaded streamlined
supervised tested trained transformed trained unified upgraded won wrote coded trained coordinated conducted
authored boosted accelerated consolidated customized documented prototyped visualized forecasted audited
""".split())

WEAK_PHRASES = {
    "responsible for": "Led / Owned / Managed",
    "worked on": "Built / Developed / Delivered",
    "helped with": "Supported / Contributed to (and say what changed)",
    "duties included": "Start with the action verb directly",
    "assisted in": "Contributed to / Supported",
    "tasked with": "Delivered / Completed",
    "hard working": "Show it with a result instead",
    "hardworking": "Show it with a result instead",
    "team player": "Show a real teamwork example",
    "good communication skills": "Show it with a presentation or client example",
    "etc.": "List the real items instead of 'etc.'",
    "references available": "Remove - it is assumed",
}

MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
MONTH_NUM = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
RANGE_RX = re.compile(
    r"(?:(%s)[a-z]*\.?\s+)?((?:19|20)\d{2})\s*(?:-|\u2013|\u2014|to)\s*"
    r"(?:(%s)[a-z]*\.?\s+)?((?:19|20)\d{2}|present|current|now|ongoing)" % (MONTHS, MONTHS), re.I)
EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RX = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,5}\)?[\s-]?)?\d{3,5}[\s-]?\d{4,5}")
BULLET_RX = re.compile(r"^\s*[-\u2022*\u25aa\u25cf\u25e6\u00b7>]+\s*")
YEAR_RX = re.compile(r"\b(?:19|20)\d{2}\b")
METRIC_RX = re.compile(
    r"\d+(?:[.,]\d+)?\s*%|[$\u20b9\u20ac\u00a3]\s*\d|\brs\.?\s*\d|"
    r"\b\d+(?:[.,]\d+)?\s*(?:k|m|x|lakhs?|crores?|million|billion|users|customers|clients|people|members|hours|"
    r"days|projects|requests|records|rows|students|engineers|reports|models|apis|endpoints)\b|\b\d{2,}\b", re.I)

STOP = set(ENGLISH_STOP_WORDS) | set(
    "ability able role team work working years year experience required requirements responsibilities strong "
    "good excellent knowledge skills skill including etc candidate looking job position company join will "
    "must plus preferred familiarity understanding related using use used within across new".split())

RATING = [(80, "Excellent"), (65, "Good"), (50, "Fair"), (0, "Needs work")]


def rating(score):
    return next(label for cut, label in RATING if score >= cut)


# ----------------------------------------------------------------------------- helpers
def detect_sections(text):
    """Return (found_set, {section: text_block}) using heading-like lines."""
    lines = text.split("\n")
    heads = []  # (line_index, section)
    for i, line in enumerate(lines):
        s = line.strip(" \t:-\u2022*#|_=").strip()
        if not s or len(s) > 40 or re.search(r"[.,;]$", s):
            continue
        if len(s.split()) > 4:
            continue
        low = s.lower()
        for sec, pat in SECTION_PATTERNS.items():
            if re.fullmatch(r"(?:[a-z&]+\s+){0,2}(?:%s)(?:\s+(?:&|and)\s+[a-z]+)?" % pat, low):
                heads.append((i, sec))
                break
    blocks = {}
    for n, (i, sec) in enumerate(heads):
        end = heads[n + 1][0] if n + 1 < len(heads) else len(lines)
        blocks.setdefault(sec, "")
        blocks[sec] += "\n".join(lines[i + 1:end]) + "\n"
    found = set(blocks)
    low = text.lower()
    for sec in ("experience", "education", "skills", "projects"):  # fallback when PDF lost line breaks
        if sec not in found and re.search(r"\b(?:%s)\b" % SECTION_PATTERNS[sec], low):
            found.add(sec)
    return found, blocks


def estimate_years(text, blocks):
    """Years of experience: explicit '3+ years' claim or merged date ranges in the experience section."""
    explicit = [int(x) for x in re.findall(r"(\d{1,2})\+?\s*(?:years|yrs)", text, re.I)]
    claimed = max(explicit) if explicit and max(explicit) < 40 else 0
    source = blocks.get("experience", "")
    now = date.today().year + date.today().month / 12
    spans = []
    for m in RANGE_RX.finditer(source):
        a = int(m.group(2)) + (MONTH_NUM.get(m.group(1)[:3].lower(), 0) / 12 if m.group(1) else 0)
        end = m.group(4).lower()
        if end in ("present", "current", "now", "ongoing"):
            b = now
        else:
            b = int(end) + ((MONTH_NUM.get(m.group(3)[:3].lower(), 11) + 1) / 12 if m.group(3) else 0)
        if 0 <= b - a < 40:
            spans.append((a, b))
    spans.sort()
    total, cur_s, cur_e = 0.0, None, None
    for s, e in spans:
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                total += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e is not None:
        total += cur_e - cur_s
    return round(max(claimed, total), 1)


def _bullets(text, blocks):
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    bl = [BULLET_RX.sub("", l) for l in lines if BULLET_RX.match(l)]
    if len(bl) < 3:  # bullets lost in PDF: fall back to sentences of experience/projects
        body = blocks.get("experience", "") + "\n" + blocks.get("projects", "")
        bl = [l.strip() for l in re.split(r"\n|(?<=\.)\s", body) if len(l.split()) >= 5]
    return bl


WEAK_STARTS = {"worked", "helped", "assisted", "tasked", "involved", "based", "experienced", "skilled",
               "motivated", "interested", "qualified", "detailed", "related", "limited", "advanced"}
IRREGULAR = {"built", "led", "ran", "wrote", "drove", "won", "cut", "grew", "made", "met", "taught", "spoke", "oversaw"}


def _starts_with_verb(line):
    """True if the bullet opens with an action verb (also after a 'Project name:' prefix)."""
    head = line.split(":", 1)[1] if ":" in line[:60] else line
    first = (head.split() or [""])[0].lower().strip(",.;:()")
    if first in WEAK_STARTS:
        return False
    return first in ACTION_VERBS or first in IRREGULAR or (len(first) > 4 and first.endswith("ed"))


def _quantified(line):
    clean = YEAR_RX.sub(" ", line)
    clean = EMAIL_RX.sub(" ", clean)
    return bool(METRIC_RX.search(clean))


def _jd_terms_missing(resume_low, jd, limit=8):
    """Frequent non-stopword terms from the job description that never appear in the resume."""
    words = re.findall(r"[a-z][a-z+#.]{3,}", jd.lower())
    freq = {}
    for w in words:
        w = w.strip(".")
        if w and w not in STOP:
            freq[w] = freq.get(w, 0) + 1
    ranked = sorted(freq, key=lambda w: (-freq[w], w))
    return [w for w in ranked if freq[w] >= 2 and w not in resume_low][:limit]


def _cosine(a, b):
    try:
        v = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        m = v.fit_transform([a, b])
        return float(cosine_similarity(m[0], m[1])[0][0])
    except ValueError:
        return 0.0


# ----------------------------------------------------------------------------- main API
def analyze(text, jd=""):
    jd = (jd or "").strip()
    low = text.lower()
    words = len(text.split())
    found_sections, blocks = detect_sections(text)
    skills = extract_skills(text)
    skill_set = flat(skills)
    soft = extract_soft(text)
    years = estimate_years(text, blocks)

    bullets = _bullets(text, blocks)
    quant = [b for b in bullets if _quantified(b)]
    verb_hits = [b for b in bullets if _starts_with_verb(b)]
    verb_ratio = len(verb_hits) / len(bullets) if bullets else 0.4
    weak = [{"phrase": p, "suggestion": s} for p, s in WEAK_PHRASES.items() if p in low]

    has_email = bool(EMAIL_RX.search(text))
    digits = re.sub(r"\D", "", " ".join(PHONE_RX.findall(text[:600])))
    has_phone = len(digits) >= 10
    has_links = bool(re.search(r"linkedin\.com|github\.com|portfolio|behance|kaggle", low))

    # ---- score components (points, max, note)
    comp = []

    n = len(skill_set)
    pts = 20 * min(n / 12, 1) + 5 * min(len(skills) / 3, 1)
    comp.append(("skills", "Skills coverage", pts, 25, "%d technical skills across %d areas" % (n, len(skills))))

    w = {"experience": 4, "education": 3, "skills": 4, "projects": 2, "summary": 2}
    pts = 0
    for sec, wt in w.items():
        if sec in found_sections:
            pts += wt
        elif sec == "experience" and "projects" in found_sections:
            pts += wt * 0.75  # freshers: projects replace experience
    comp.append(("sections", "Resume structure", pts, 15,
                 "%d of 5 key sections found" % len([s for s in w if s in found_sections])))

    pts = 10 * min(len(quant) / 5, 1) + 6 * min(verb_ratio / 0.7, 1) + 4 * max(0, 1 - len(weak) * 0.34)
    comp.append(("impact", "Impact & writing", pts, 20,
                 "%d quantified achievements, %d%% bullets start with action verbs" % (len(quant), round(verb_ratio * 100))))

    pts = (4 if has_email else 0) + (3 if has_phone else 0) + (3 if has_links else 0)
    comp.append(("contact", "Contact & links", pts, 10,
                 "email %s, phone %s, profile link %s" % tuple("yes" if x else "no" for x in (has_email, has_phone, has_links))))

    pts = 10 if 250 <= words <= 800 else 6 if (150 <= words < 250 or 800 < words <= 1000) else 3
    comp.append(("length", "Length", pts, 10, "%d words (ideal 250 to 800)" % words))

    jd_info = None
    if jd:
        jd_skills = flat(extract_skills(jd)) | set(extract_soft(jd))
        mine = skill_set | set(soft)
        hit = sorted(jd_skills & mine)
        miss = sorted(jd_skills - mine)
        sim = _cosine(text, jd)
        sim_score = min(sim / 0.35, 1)
        frac = (0.7 * len(hit) / len(jd_skills) + 0.3 * sim_score) if len(jd_skills) >= 3 else sim_score
        comp.append(("keywords", "Job description match", 20 * frac, 20,
                     "%d of %d job skills found, text similarity %d%%" % (len(hit), len(jd_skills), round(sim * 100))))
        jd_info = {"hit": hit, "miss": miss, "similarity": round(sim * 100),
                   "extra_terms": _jd_terms_missing(low, jd), "match": round(frac * 100)}

    got = sum(c[2] for c in comp)
    mx = sum(c[3] for c in comp)
    score = max(5, min(99, round(100 * got / mx)))
    breakdown = [{"key": k, "label": l, "points": round(p, 1), "max": m, "note": note} for k, l, p, m, note in comp]

    # ---- fixes, most important first
    fixes = []
    if len(quant) < 3:
        fixes.append(("high", "Add measurable results (percentages, numbers, time or money saved). Only %d of your bullets have one." % len(quant)))
    if jd_info and jd_info["miss"]:
        fixes.append(("high", "Add these job-description skills where they are truthful: " + ", ".join(jd_info["miss"][:6]) + "."))
    if weak:
        fixes.append(("medium", "Replace weak phrases (" + ", ".join(x["phrase"] for x in weak[:4]) + ") with strong action verbs."))
    if "skills" not in found_sections:
        fixes.append(("high", "Add a clearly labelled Skills section so ATS software can read it."))
    if "experience" not in found_sections and "projects" not in found_sections:
        fixes.append(("high", "Add an Experience or Projects section with 2-4 bullet points each."))
    if "education" not in found_sections:
        fixes.append(("medium", "Add an Education section (degree, college, year, CGPA/percentage)."))
    if "summary" not in found_sections:
        fixes.append(("low", "Add a 2-line professional summary at the top, tailored to your target role."))
    if verb_ratio < 0.5 and bullets:
        fixes.append(("medium", "Start every bullet with an action verb (built, led, reduced, automated)."))
    if not has_email:
        fixes.append(("high", "Add a professional email address."))
    if not has_phone:
        fixes.append(("medium", "Add a phone number recruiters can call."))
    if not has_links:
        fixes.append(("low", "Add your LinkedIn or GitHub link."))
    if n < 8:
        fixes.append(("medium", "List more relevant technical skills (you have %d recognised)." % n))
    if words < 250:
        fixes.append(("medium", "The resume is short (%d words). Aim for 250 to 800 words." % words))
    if words > 800:
        fixes.append(("medium", "The resume is long (%d words). Trim to one or two pages." % words))
    if not fixes:
        fixes.append(("low", "Strong resume. Proofread it and tailor the summary line to each job."))
    order = {"high": 0, "medium": 1, "low": 2}
    fixes.sort(key=lambda f: order[f[0]])

    ranked = sorted(breakdown, key=lambda b: b["points"] / b["max"])
    summary = "Your resume scores %d/100 (%s). Strongest area: %s. Biggest opportunity: %s." % (
        score, rating(score), ranked[-1]["label"].lower(), ranked[0]["label"].lower())

    return {
        "score": score, "rating": rating(score), "summary": summary, "breakdown": breakdown,
        "skills": skills, "soft_skills": soft, "jd": jd_info,
        "sections": {"found": sorted(found_sections), "missing": [s for s in w if s not in found_sections]},
        "stats": {"words": words, "bullets": len(bullets), "quantified": len(quant), "action_verb_pct": round(verb_ratio * 100),
                  "years_experience": years, "email": has_email, "phone": has_phone, "links": has_links,
                  "skill_count": n},
        "weak_phrases": weak,
        "fixes": [{"level": l, "text": t} for l, t in fixes],
    }
