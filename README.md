# Redline – AI Resume Analyzer

A full-stack web application that **analyzes your resume, scores it out of 100, recommends jobs you are eligible for,
stores every past score, and shows your progress on a dashboard.**

Built with **Python (Flask) + SQLite + scikit-learn (NLP) + vanilla JavaScript**.

---

## 1. Features

| Feature | What it does |
|---|---|
| Sign up / Sign in | Real accounts. Passwords are hashed (never stored as plain text). Each user sees only their own data. |
| Resume upload | Upload **PDF, DOCX or TXT**, or paste text. Text is extracted automatically. |
| AI resume analysis | Score out of 100 with a 6-part breakdown, skills found, weak phrases, and a prioritized "what to fix" list. |
| Job description matching | Paste a job description to see which of its skills your resume has or is missing (ATS-style keyword check). |
| Job recommendations | 38 sample jobs ranked by match %, with "Eligible" badge, skills you have, and skills you still need. |
| "Skills to learn next" | The skills missing most often across your best-matching jobs (skill-gap analysis). |
| Score history | Every analysis is saved in the database. View, reopen or delete any of them. |
| Dashboard | Latest / best / average score, progress chart, score breakdown, top job matches, skills by area. |
| Extras | Dark mode, mobile layout, print/save report as PDF, change password, delete account, optional Claude AI coach. |

---

## 2. How to run (3 steps)

You need **Python 3.9 or newer** (check with `python --version`).

### Option A – one click
* **Windows:** double-click `run.bat`
* **macOS / Linux:** `bash run.sh`

### Option B – manual commands
```bash
# 1. open a terminal inside this folder, then create a virtual environment
python -m venv venv

# 2. activate it
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux

# 3. install packages and start
pip install -r requirements.txt
python seed_demo.py            # optional: creates a demo account with history
python app.py
```

Now open **http://127.0.0.1:5000** in your browser.

**Demo login** (after `python seed_demo.py`): `demo@redline.app` / `demo1234`
It contains 4 past analyses (scores 41 → 35 → 74 → 89) so the dashboard looks complete for your presentation.
You can also click *Create account* and register yourself.

**Sample files to upload** are in the `samples/` folder:
`Rahul_Sharma_Resume.pdf`, `resume_1_weak.txt`, `resume_2_better.txt`, `resume_3_strong.txt` and
`job_description_data_analyst.txt` (paste it in the "Job description" box).

> To run the automated tests: `python -m unittest discover tests -v`

---

## 3. Project structure

```
redline/
├── app.py                 Flask server: routes, database, authentication, REST API
├── seed_demo.py           Creates the demo account with sample history
├── requirements.txt       Python packages
├── run.bat / run.sh       One-click start scripts
├── analyzer/              The "AI" part
│   ├── skills.py          Skill taxonomy (137 skills, 265 aliases, 12 categories)
│   ├── parser.py          Extracts text from PDF / DOCX / TXT
│   ├── engine.py          Resume scoring engine (NLP + rules)
│   ├── matcher.py         Job recommender (TF-IDF + cosine similarity)
│   └── ai_coach.py        Optional LLM feedback (Claude API)
├── data/jobs.json         Job dataset - edit this file to add your own jobs
├── templates/index.html   Single page app shell
├── static/                style.css and app.js (front end)
├── samples/               Test resumes and a job description
├── tests/test_app.py      9 automated tests
└── instance/              Created automatically: SQLite database (redline.db)
```

---

## 4. How the AI works (explain this to your teacher)

### 4.1 Resume parsing
`pypdf` reads PDFs and `python-docx` reads Word files. The text is cleaned and passed to the engine.

### 4.2 Skill extraction (NLP)
`analyzer/skills.py` holds a taxonomy of skills with aliases, for example `Machine Learning ← "ml", "machine learning"`.
Each skill is found with a regular expression using custom word boundaries so `C++`, `C#`, `Node.js` work and
`Java` does not match inside `JavaScript`.

### 4.3 Resume score (0-100)
| Component | Points | Measures |
|---|---|---|
| Skills coverage | 25 | Number and variety of recognised skills |
| Resume structure | 15 | Summary, Experience, Education, Skills, Projects sections present |
| Impact & writing | 20 | Quantified achievements (%, numbers), bullets starting with action verbs, weak phrases such as "responsible for" |
| Contact & links | 10 | Email, phone, LinkedIn/GitHub |
| Length | 10 | 250-800 words is ideal |
| Job description match | 20 | Only when a job description is given (skills overlap 70% + TF-IDF similarity 30%) |

When no job description is given, the score is scaled to 100 from the other components.
The breakdown is shown to the user, so the score is **explainable**, not a black box.

### 4.4 Job recommendation (machine learning)
For every job the match score is:

```
match = 55% required skills you have
      + 15% preferred skills you have
      + 20% TF-IDF cosine similarity (resume text vs job text)
      + 10% experience fit
```
* **TF-IDF** (Term Frequency - Inverse Document Frequency) turns text into vectors; **cosine similarity** measures
  the angle between two vectors (how similar the texts are). Implemented with scikit-learn.
* A job is marked **Eligible** if you have >= 60% of its required skills and meet its minimum experience (1 year tolerance).

### 4.5 Optional LLM coach
If you set an environment variable `ANTHROPIC_API_KEY`, a checkbox "AI coach review" appears on the Analyze page and the
Claude API writes a short personalised review. Everything else works offline without it.
```bash
set ANTHROPIC_API_KEY=your-key        # Windows
export ANTHROPIC_API_KEY=your-key     # macOS / Linux
```

---

## 5. Database (SQLite)

```
users     (id, name, email UNIQUE, password_hash, created_at)
analyses  (id, user_id -> users.id, filename, target_role, job_description, score,
           resume_text, result_json, created_at)
```
One user has many analyses (one-to-many). Deleting a user deletes their analyses (`ON DELETE CASCADE`).

## 6. REST API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/register`, `/api/login`, `/api/logout` | Authentication |
| GET / PUT / DELETE | `/api/me` | Profile |
| PUT | `/api/password` | Change password |
| POST | `/api/analyze` | Upload / paste resume (+ optional job description) |
| GET | `/api/analyses` | History list |
| GET / DELETE | `/api/analyses/<id>` | One report / delete |
| GET | `/api/jobs?analysis_id=` | Job recommendations |
| GET | `/api/dashboard` | All dashboard data |

## 7. Security measures
* Passwords hashed with Werkzeug (PBKDF2).
* Session cookies are `HttpOnly` and `SameSite=Lax`.
* All SQL uses parameterised queries (prevents SQL injection).
* All text shown in the browser is HTML-escaped (prevents XSS).
* Every analysis query is filtered by the logged-in user id (users cannot read each other's data - covered by a test).
* Upload limited to 5 MB and to PDF / DOCX / TXT.

## 8. Possible viva questions
1. **Why Flask?** Lightweight Python framework, easy to connect with ML libraries.
2. **Why SQLite?** Zero configuration and a single file; can be replaced by MySQL/PostgreSQL by changing the connection code.
3. **What is TF-IDF?** Weights words by how often they appear in a document and how rare they are across documents.
4. **What is cosine similarity?** Cosine of the angle between two vectors; 1 = identical direction, 0 = unrelated.
5. **Is it real AI?** Yes: classical NLP + machine-learning based text similarity. It is explainable, runs offline and needs no training data. An LLM can be added optionally.
6. **Limitations?** Scanned (image) PDFs cannot be read; skill detection depends on the taxonomy; the job list is a sample dataset.

## 9. Future scope
Live job-board APIs, a resume builder, multi-language resumes, a trained classifier for job roles, email reminders.

## 10. Troubleshooting
| Problem | Fix |
|---|---|
| `python` not found | Install Python from python.org and tick *Add to PATH* (or use `python3` / `py`). |
| `pip install` fails | Run `python -m pip install --upgrade pip` and retry. |
| Port 5000 in use | `set PORT=5001` (Windows) or `PORT=5001 python app.py`, then open that port. |
| "Very little text found" for a PDF | The PDF is a scanned image. Paste the text instead. |
| Reset everything | Stop the server, delete the `instance/` folder, start again. |

Job data is sample data for demonstration. Company names are fictional.
