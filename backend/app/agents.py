import asyncio
import csv
import re
from typing import TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from rapidfuzz import fuzz

from .evidence import country_of
from .models import ROOT, Audit, Letter, Research, Resume, Scout, Visa
from .provider import generate
from .register import lookup_register

SAMPLE = "Built Python APIs with FastAPI and PostgreSQL.\nDeployed Docker services on AWS using Terraform.\nDeveloped React applications with TypeScript and SQL.\nBuilt Tableau dashboards and dbt models for payments analysts.\nTrained forecasting models using Python, Pandas and Spark."
SKILLS = ["Python", "FastAPI", "PostgreSQL", "Docker", "AWS", "Terraform", "React", "TypeScript", "SQL", "Java", "Go", "Kafka", "Kubernetes", "Scala", "Spark", "Azure", "GCP", "Rust", "Node.js", "JavaScript", "Linux", "Redis", "Django", "C++", "Kotlin", "Snowflake", "Tableau", "PowerBI", "dbt", "Pandas", "Airflow", "PyTorch", "BigQuery"]


def contains(text, word):
    return bool(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text, re.IGNORECASE))


def parse(text):
    lines = text.splitlines()

    def field(key):
        m = re.search(rf"^{key}:\s*(.+)", text, re.IGNORECASE | re.MULTILINE)
        return m[1].strip() if m else None

    parts = re.split(r"\s+(?:at|@|[-–|])\s+", lines[0], maxsplit=2, flags=re.IGNORECASE)
    title = field("title") or parts[0]
    company = field("company") or (parts[1] if len(parts) > 1 else None)
    city = field("city") or next(
        (
            c
            for c in ["London", "Manchester", "Edinburgh", "Bristol", "Cambridge", "Amsterdam", "Rotterdam", "Eindhoven", "Utrecht", "Delft"]
            if contains(text, c)
        ),
        None,
    )
    location = field("country") or field("location") or field("city") or text
    code = country_of(location)
    if not company or not code:
        raise ValueError("Missing company or unambiguous country")
    nl = code == "NL"
    money = re.search(
        r"(£|€|GBP|EUR)\s*(\d+(?:[,.]\d+)*k?)(?:\s*(?:-|–|to)\s*(?:£|€|GBP|EUR)?\s*(\d+(?:[,.]\d+)*k?))?",
        text,
        re.IGNORECASE,
    )

    def amount(s):
        if not s:
            return None
        return int(
            float(re.sub(r"[,.](?=\d{3}\b)", "", s.lower().rstrip("k")))
            * (1000 if s.lower().endswith("k") else 1)
        )

    low = amount(money[2]) if money else None
    high = amount(money[3]) if money else None
    if money and re.search(r"up to\s*$", text[: money.start()], re.IGNORECASE):
        high, low = low, None
    period = None
    if money:
        context = text[max(0, money.start() - 12) : money.end() + 20]
        if re.search(r"month|/mo|/m\b|p\.m\.", context, re.IGNORECASE):
            period = "monthly"
        elif (
            re.search(r"annual|year|/yr|p\.a\.", context, re.IGNORECASE)
            or (low or high) >= 20000
        ):
            period = "annual"
    return Scout(
        title=title,
        company=company,
        country="NL" if nl else "UK",
        city=city,
        salary_min=low,
        salary_max=high,
        period=period,
        currency=("GBP" if money[1].upper() in ["£", "GBP"] else "EUR")
        if money
        else None,
        tech_stack=[x for x in SKILLS if contains(text, x)],
        visa_mentioned=bool(re.search("visa|sponsor", text, re.IGNORECASE)),
    )


def sponsor(job, engine=None):
    uk = job.country == "UK"
    file = "uk_sponsors.csv" if uk else "nl_ind_sponsors.csv"

    def norm(value):
        return re.sub(r"[^a-z0-9]", "", value.lower())

    match = (
        lookup_register(engine, job.country, job.company)
        if engine is not None
        else None
    )
    if match:
        score, name, source = match
    else:
        source = "Mock register: " + file
        with (ROOT / "data" / file).open() as f:
            score, name = max(
                (fuzz.ratio(norm(job.company), norm(alias)), row["company"])
                for row in csv.DictReader(f)
                for alias in row.values()
            )
    return score, name, source


def verify(job, young, engine=None):
    score, name, source = sponsor(job, engine)
    uk = job.country == "UK"
    threshold = 54700 if uk else (4357 if young else 5942)
    annual = (job.salary_min or 0) * {"monthly": 12, "annual": 1, None: 0}[job.period]
    return Visa(
        sponsor_status="Verified Sponsor"
        if score >= 95
        else "Unverified"
        if score >= 75
        else "Not Listed",
        matched_company=name if score >= 75 else None,
        visa_route="UK Skilled Worker" if uk else "NL Highly Skilled Migrant",
        salary_threshold_met=job.currency == ("GBP" if uk else "EUR")
        and annual >= threshold * (1 if uk else 12),
        threshold=threshold,
        source=source,
    )


class State(TypedDict, total=False):
    description: str
    demo: bool
    resume: str
    under_30: bool
    registry: object
    delay: bool
    scout: dict
    visa: dict
    research: dict
    tailor: dict
    letter: dict
    audit: dict


steps = {
    "scout": (
        Scout,
        "Extract a UK or Netherlands job. Reject other countries or absent company/title. Use null for unknown salary, period or city. Use whole advertised currency units. For a fixed salary set both bounds.",
    ),
    "visa": (Visa, ""),
    "research": (
        Research,
        "Summarize company and engineering work in two sentences based only on the posting.",
    ),
    "tailor": (
        Resume,
        "Score resume fit 0-100, list missing skills and tailor concise bullets supported solely by the original resume.",
    ),
    "letter": (
        Letter,
        "Write a concise local UK or Dutch market cover letter in English. Use only original resume evidence for candidate claims.",
    ),
    "audit": (
        Audit,
        "Compare every candidate claim in bullets and letter against the original resume. Quote and explain each unsupported claim. Empty list if all supported.",
    ),
}


async def execute(key, s):
    if key == "visa":
        return verify(Scout(**s["scout"]), s["under_30"], s.get("registry"))
    if not s["demo"]:
        schema, prompt = steps[key]
        data = {
            k: v
            for k, v in s.items()
            if k not in ("registry", "delay", "demo", "under_30", "resume")
        }
        if key in ("tailor", "letter", "audit"):
            data["original_resume"] = s["resume"]
        result = await generate(schema, prompt, data)
        if key == "scout" and s.get("scout"):
            result = result.model_copy(
                update={
                    k: s["scout"][k] for k in ("country", "city", "company", "title")
                }
            )
        return result
    if key == "scout":
        if s.get("scout"):
            return Scout(**s["scout"])
        return parse(s["description"])
    j = Scout(**s["scout"])
    resume = s["resume"]
    if key == "research":
        stack = ", ".join(j.tech_stack) or "an unspecified stack"
        return Research(
            profile=f"{j.company} is recruiting a {j.title} in {j.city or j.country}. The engineering role involves {stack}."
        )
    if key == "tailor":
        missing = [x for x in j.tech_stack if not contains(resume, x)]
        lines = [
            line.strip()
            for line in resume.splitlines()
            if any(contains(line, x) for x in j.tech_stack)
        ]
        return Resume(
            match_score=round(
                100 * (len(j.tech_stack) - len(missing)) / max(1, len(j.tech_stack))
            ),
            bullets=lines[:4],
            missing_skills=missing,
        )
    bullets = s["tailor"]["bullets"]
    if key == "letter":
        evidence = "\n".join(bullets[:2])
        return Letter(
            cover_letter=f"Dear {j.company} hiring team,\n\nI am applying for the {j.title} position. I would welcome the opportunity to contribute to your engineering team in {j.city or j.country}.\n\n{evidence}\n\nI would be pleased to discuss your priorities for this role.\n\nKind regards"
        )
    claims = bullets + [
        line
        for line in s["letter"]["cover_letter"].splitlines()
        if line
        and not line.startswith(
            (
                "Dear ",
                "I am applying for ",
                "I would be pleased to discuss ",
                "Kind regards",
            )
        )
    ]
    return Audit(unverified_claims=sorted({x for x in claims if x and x not in resume}))


def node(key):
    async def run(s: State):
        emit = get_stream_writer()
        emit({"agent": key, "status": "started"})
        if s.get("delay"):
            await asyncio.sleep(0.45)
        result = (await execute(key, s)).model_dump()
        emit({"agent": key, "status": "completed", "result": result})
        return {key: result}

    return run


builder = StateGraph(State)
previous = START
for key in steps:
    builder.add_node(key, node(key))
    builder.add_edge(previous, key)
    previous = key
builder.add_edge(previous, END)
graph = builder.compile()
