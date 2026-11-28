"""Skill taxonomy: category -> canonical skill -> list of aliases (all lower-case).

The analyzer looks for these skills in the resume text using regular expressions.
To teach Redline a new skill, just add it here (and optionally use it in data/jobs.json).
"""
import re

TAXONOMY = {
    "Programming": {
        "Python": ["python"], "Java": ["java"], "JavaScript": ["javascript", "js", "ecmascript"],
        "TypeScript": ["typescript"], "C++": ["c++"], "C#": ["c#"],
        "C": ["c programming", "c language"], "Go": ["golang"], "Rust": ["rust"],
        "PHP": ["php"], "Kotlin": ["kotlin"], "Swift": ["swift programming", "swiftui", "swift language"],
        "Ruby": ["ruby", "ruby on rails"], "Scala": ["scala"], "R": ["r programming", "rstudio"],
        "Bash": ["bash", "shell scripting", "shell script"], "MATLAB": ["matlab"],
    },
    "Computer Science": {
        "Data Structures": ["data structures", "dsa"], "Algorithms": ["algorithms", "algorithm design"],
        "OOP": ["oop", "oops", "object oriented", "object-oriented"],
        "System Design": ["system design", "low level design", "high level design"],
        "Operating Systems": ["operating systems", "operating system"],
        "DBMS": ["dbms", "database management"],
        "Computer Networks": ["computer networks", "networking", "tcp/ip"],
    },
    "Web Development": {
        "HTML": ["html", "html5"], "CSS": ["css", "css3"], "React": ["react", "react.js", "reactjs"],
        "Angular": ["angular", "angularjs"], "Vue": ["vue", "vue.js", "vuejs"],
        "Node.js": ["node.js", "nodejs", "node js"], "Express": ["express.js", "expressjs"],
        "Next.js": ["next.js", "nextjs"], "Django": ["django"], "Flask": ["flask"], "FastAPI": ["fastapi"],
        "Spring Boot": ["spring boot", "spring framework"],
        "REST APIs": ["rest api", "rest apis", "restful", "restful apis"],
        "GraphQL": ["graphql"], "Tailwind": ["tailwind", "tailwindcss"], "Bootstrap": ["bootstrap"],
        "jQuery": ["jquery"], "WordPress": ["wordpress"],
    },
    "Data & Analytics": {
        "SQL": ["sql"],
        "Excel": ["ms excel", "microsoft excel", "advanced excel", "excel formulas", "pivot tables", "vlookup"],
        "Power BI": ["power bi", "powerbi"], "Tableau": ["tableau"], "Pandas": ["pandas"], "NumPy": ["numpy"],
        "Matplotlib": ["matplotlib", "seaborn"],
        "Statistics": ["statistics", "statistical analysis", "hypothesis testing"],
        "Data Visualization": ["data visualization", "data visualisation", "dashboards", "dashboarding"],
        "Data Cleaning": ["data cleaning", "data wrangling", "data preprocessing", "data preparation"],
        "ETL": ["etl", "data pipelines", "data pipeline"],
        "Data Warehousing": ["data warehouse", "data warehousing"],
        "Apache Spark": ["spark", "pyspark", "apache spark"], "Hadoop": ["hadoop"], "Kafka": ["kafka"],
        "Airflow": ["airflow"], "A/B Testing": ["a/b testing", "ab testing", "a/b tests"],
        "Google Analytics": ["google analytics"], "Looker": ["looker", "looker studio"],
    },
    "AI & Machine Learning": {
        "Machine Learning": ["machine learning", "ml models", "ml"],
        "Deep Learning": ["deep learning", "neural networks"],
        "NLP": ["nlp", "natural language processing"],
        "Computer Vision": ["computer vision", "image processing"],
        "TensorFlow": ["tensorflow"], "PyTorch": ["pytorch"],
        "Scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
        "Keras": ["keras"], "OpenCV": ["opencv"],
        "LLMs": ["llm", "llms", "large language models", "large language model"],
        "Generative AI": ["generative ai", "genai", "gen ai"], "Prompt Engineering": ["prompt engineering"],
        "Hugging Face": ["hugging face", "huggingface", "transformers"], "MLOps": ["mlops"],
        "Feature Engineering": ["feature engineering"],
    },
    "Databases": {
        "MySQL": ["mysql"], "PostgreSQL": ["postgresql", "postgres"], "MongoDB": ["mongodb", "mongo db"],
        "SQLite": ["sqlite"], "Oracle": ["oracle db", "oracle database", "pl/sql"], "Redis": ["redis"],
        "NoSQL": ["nosql"], "Firebase": ["firebase"],
    },
    "Cloud & DevOps": {
        "AWS": ["aws", "amazon web services"], "Azure": ["azure"], "GCP": ["gcp", "google cloud"],
        "Docker": ["docker"], "Kubernetes": ["kubernetes", "k8s"],
        "CI/CD": ["ci/cd", "ci cd", "continuous integration"],
        "Jenkins": ["jenkins"], "Terraform": ["terraform"], "Ansible": ["ansible"], "Linux": ["linux", "ubuntu"],
        "Git": ["git", "github", "gitlab", "version control"],
        "Microservices": ["microservices", "microservice"],
        "Nginx": ["nginx"], "Monitoring": ["prometheus", "grafana", "monitoring"],
    },
    "Security": {
        "Cybersecurity": ["cybersecurity", "cyber security", "information security", "infosec"],
        "Penetration Testing": ["penetration testing", "pen testing", "pentesting", "ethical hacking"],
        "Network Security": ["network security", "firewalls", "firewall"], "SIEM": ["siem", "splunk"],
        "OWASP": ["owasp"], "Cryptography": ["cryptography", "encryption"],
    },
    "Testing & QA": {
        "Selenium": ["selenium"], "Manual Testing": ["manual testing"],
        "Automation Testing": ["automation testing", "test automation"],
        "Pytest": ["pytest"], "JUnit": ["junit"], "Postman": ["postman"],
        "Test Cases": ["test cases", "test case", "test plans"],
        "JIRA": ["jira"], "Unit Testing": ["unit testing", "unit tests"],
    },
    "Mobile": {
        "Android": ["android", "android studio"], "iOS": ["ios", "xcode"], "Flutter": ["flutter", "dart"],
        "React Native": ["react native"],
    },
    "Design": {
        "Figma": ["figma"], "UI/UX": ["ui/ux", "ux design", "ui design", "user experience", "user interface"],
        "Wireframing": ["wireframing", "wireframes", "wireframe"], "Prototyping": ["prototyping", "prototypes"],
        "Adobe XD": ["adobe xd"], "Photoshop": ["photoshop"], "User Research": ["user research", "usability testing"],
    },
    "Business & Marketing": {
        "Agile": ["agile"], "Scrum": ["scrum"],
        "Project Management": ["project management", "project planning"],
        "Product Management": ["product management", "product manager", "product roadmap"],
        "Requirement Gathering": ["requirement gathering", "requirements gathering", "business requirements",
                                  "requirement analysis"],
        "Stakeholder Management": ["stakeholder management", "stakeholders"],
        "SEO": ["seo", "search engine optimization"],
        "Content Marketing": ["content marketing", "content strategy"],
        "Social Media Marketing": ["social media marketing", "social media"],
        "Email Marketing": ["email marketing", "mailchimp"],
        "Google Ads": ["google ads", "adwords", "ppc"],
        "Market Research": ["market research", "competitor analysis"], "Copywriting": ["copywriting"],
    },
}

SOFT = {
    "Communication": ["communication", "communicated", "presentation skills", "presentations"],
    "Leadership": ["leadership", "led a team", "team lead", "mentored", "mentoring"],
    "Teamwork": ["teamwork", "team player", "collaboration", "collaborated", "cross-functional"],
    "Problem Solving": ["problem solving", "problem-solving", "troubleshooting", "analytical"],
    "Time Management": ["time management", "deadline", "deadlines"],
    "Critical Thinking": ["critical thinking"],
}


def _compile(aliases):
    parts = [re.escape(a) for a in sorted(aliases, key=len, reverse=True)]
    # custom boundaries so that c++, c#, node.js etc. are matched correctly
    return re.compile(r"(?<![A-Za-z0-9+#])(?:" + "|".join(parts) + r")(?![A-Za-z0-9+#])", re.I)


_TECH_RX = {}
SKILL_CATEGORY = {}
for _cat, _skills in TAXONOMY.items():
    for _name, _aliases in _skills.items():
        _TECH_RX[_name] = _compile(_aliases)
        SKILL_CATEGORY[_name] = _cat
_SOFT_RX = {name: _compile(a) for name, a in SOFT.items()}
ALL_SKILLS = set(SKILL_CATEGORY)


def extract_skills(text):
    """Return {category: [skill, ...]} of technical skills found in text."""
    found = {}
    for name, rx in _TECH_RX.items():
        if rx.search(text):
            found.setdefault(SKILL_CATEGORY[name], []).append(name)
    for cat in found:
        found[cat].sort()
    return found


def extract_soft(text):
    return sorted(n for n, rx in _SOFT_RX.items() if rx.search(text))


def flat(skill_dict):
    """Flatten {category: [skills]} into a set of skills."""
    return {s for lst in skill_dict.values() for s in lst}
