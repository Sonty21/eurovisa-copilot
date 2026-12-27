import asyncio
import re
from typing import Literal
from urllib.parse import urlsplit

import httpx
from bs4 import BeautifulSoup
from pydantic import Field
from sqlalchemy import select

from .agents import SKILLS, contains
from .models import Schema, Scout, Text, WatchlistCompany, now


class Company(Schema):
    name: Text = Field(max_length=100)
    country: Literal["UK", "NL"]
    ats_type: Literal["greenhouse", "lever", "ashby"]
    board_slug: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,90}$")


class Sync(Schema):
    company_id: int | None = None


class Role(Schema):
    company_id: int
    title: Text = Field(max_length=240)
    country: Literal["UK", "NL"]
    location: Text = Field(max_length=300)
    description: str = Field(max_length=18000)
    url: str | None
    source: Literal["live", "demo", "fallback"]


targets = [
    ("Monzo", "UK"),
    ("Deliveroo", "UK"),
    ("Stripe", "UK"),
    ("Adyen", "NL"),
    ("Databricks", "NL"),
    ("Elastic", "NL"),
]


def companies(db, owner):
    query = select(WatchlistCompany).where(WatchlistCompany.owner == owner)
    rows = db.scalars(query).all()
    if not rows:
        rows = [
            WatchlistCompany(
                owner=owner,
                name=name,
                country=c,
                ats_type="greenhouse",
                board_slug=name.lower(),
            )
            for name, c in targets
        ]
        db.add_all(rows)
        db.commit()
    return [r for r in rows if not r.removed]


def public(row):
    return {
        k: getattr(row, k)
        for k in ("id", "name", "country", "board_slug", "ats_type", "last_synced_at")
    }


def country_of(location):
    for code, pattern in [
        (
            "UK",
            "UK|United Kingdom|England|Scotland|Wales|Northern Ireland|London|Bristol|Manchester|Edinburgh|Leeds|Belfast|Glasgow|Birmingham|Cambridge, UK",
        ),
        (
            "NL",
            "Netherlands|Nederland|NL|Amsterdam|Rotterdam|Eindhoven|Utrecht|Den Haag|The Hague|Delft|Groningen",
        ),
    ]:
        if re.search(r"\b(" + pattern + r")\b", location, re.I) and not re.search(
            r"London, (Ontario|ON|Canada)", location, re.I
        ):
            return code


def safe_url(url):
    parsed = urlsplit(url or "")
    return bool(parsed.scheme == "https" and parsed.hostname and not parsed.username)


def normalize(c, payload):
    rows = payload if c.ats_type == "lever" else payload["jobs"]
    roles = []
    for item in rows:
        if not item.get("isListed", True):
            continue
        if c.ats_type == "greenhouse":
            loc = (item.get("location") or {}).get("name")
            url = item.get("absolute_url")
        elif c.ats_type == "lever":
            loc = item.get("categories", {}).get("location")
            url = item.get("hostedUrl") or item.get("applyUrl")
        else:
            loc = item.get("location")
            url = item.get("jobUrl") or item.get("applyUrl")
        country = country_of(loc or "")
        title = item.get("title") or item.get("text")
        if not (title and country and safe_url(url)):
            continue
        desc = (
            item.get("descriptionPlain")
            or item.get("descriptionText")
            or BeautifulSoup(item.get("content") or "", "html.parser").get_text(
                " ", strip=True
            )
        )
        roles.append(
            Role(
                company_id=c.id,
                title=title[:240],
                country=country,
                location=loc[:300],
                description=desc[:18000],
                url=url,
                source="live",
            )
        )
    return roles


async def fetch_roles(c):
    slug = c.board_slug
    url = {
        "greenhouse": f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
        "lever": f"https://api.lever.co/v0/postings/{slug}?mode=json",
        "ashby": f"https://api.ashbyhq.com/posting-api/job-board/{slug}",
    }[c.ats_type]
    async with httpx.AsyncClient(timeout=8) as client:
        response = await client.get(url)
        response.raise_for_status()
        return await asyncio.to_thread(normalize, c, response.json())


def example(c, source):
    title, stack = [
        ("Backend Engineer", "Go PostgreSQL AWS"),
        ("Data Platform Engineer", "Python Kafka Spark"),
        ("Senior Frontend Engineer", "React TypeScript"),
        ("Security Engineer", "Python Linux AWS"),
        ("Platform Engineer", "Kubernetes Terraform Docker"),
        ("Machine Learning Engineer", "Python SQL Spark"),
    ][(c.id - 1) % 6]
    city = "London" if c.country == "UK" else "Amsterdam"
    pay = "£78,000 annually" if c.country == "UK" else "€6,800 monthly"
    return Role(
        company_id=c.id,
        title=title,
        country=c.country,
        location=city,
        description=f"{pay}. Build reliable services using {stack}. Collaborate on production deployments.",
        url=None,
        source=source,
    )


async def sync(rows, demo):
    limit = asyncio.Semaphore(4)

    async def one(c):
        if demo:
            return [example(c, "demo")]
        async with limit:
            try:
                return await asyncio.wait_for(fetch_roles(c), 12)
            except (
                httpx.HTTPError,
                TimeoutError,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
            ):
                return [example(c, "fallback")]

    groups = await asyncio.gather(*(one(c) for c in rows))
    for c in rows:
        c.last_synced_at = now()
    return [role for group in groups for role in group]


def imported(c, role):
    from .agents import parse

    desc = (
        f"{role.title} at {c.name}\n{role.location} {role.country}\n{role.description}"
    )
    if role.source != "live":
        parsed = parse(desc)
        desc += "\nIllustrative ATS listing only."
        return desc, parsed.model_copy(
            update=dict(
                title=role.title,
                company=c.name,
                country=role.country,
                city=role.location,
            )
        )
    return desc, Scout(
        title=role.title,
        company=c.name,
        country=role.country,
        city=role.location,
        salary_min=None,
        salary_max=None,
        currency=None,
        period=None,
        tech_stack=[x for x in SKILLS if contains(desc, x)],
        visa_mentioned=bool(re.search("sponsor|visa", desc, re.I)),
    )
