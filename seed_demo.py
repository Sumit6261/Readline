"""Create a demo account with a realistic history so the dashboard looks good in a presentation.

    python seed_demo.py

Login:  demo@redline.app  /  demo1234
"""
import os
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

import app as redline

EMAIL, PASSWORD = "demo@redline.app", "demo1234"
SAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")


def read(name):
    with open(os.path.join(SAMPLES, name), encoding="utf-8") as fh:
        return fh.read()


with redline.app.app_context():
    conn = redline.db()
    conn.execute("DELETE FROM users WHERE email = ?", (EMAIL,))
    cur = conn.execute("INSERT INTO users (name, email, password_hash, created_at) VALUES (?,?,?,?)",
                       ("Rahul Sharma", EMAIL, generate_password_hash(PASSWORD), redline.now()))
    conn.commit()
    uid = cur.lastrowid
    jd = read("job_description_data_analyst.txt")
    plan = [  # (file, role, resume, days_ago, use_jd)
        ("Rahul_Resume_v1.txt", "General", "resume_1_weak.txt", 24, False),
        ("Rahul_Resume_v1.txt", "Data Analyst", "resume_1_weak.txt", 20, True),
        ("Rahul_Resume_v2.txt", "Data Analyst", "resume_2_better.txt", 11, True),
        ("Rahul_Resume_v3.txt", "Data Analyst", "resume_3_strong.txt", 2, True),
    ]
    for fname, role, res, days, use_jd in plan:
        when = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        redline.run_analysis(read(res), jd if use_jd else "", fname, role, uid, created_at=when)
    print("Demo account ready ->  %s / %s" % (EMAIL, PASSWORD))
