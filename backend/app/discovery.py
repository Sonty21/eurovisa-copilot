"""Fetch public listings independently. Cache only public feed rows, never CVs."""

import asyncio
import os
import re
import time
from collections import OrderedDict
from types import SimpleNamespace
from typing import Literal, Annotated
from urllib.parse import quote

import httpx
from pydantic import Field

from . import radar, reader
from .agents import SKILLS, contains, sponsor
from .evidence import country_of, evidence
from .models import Schema, Text
from .register import norm


Term = Annotated[Text, Field(max_length=120)]


class Profile(Schema):
    titles: list[Term] = Field(max_length=5)
    skills: list[Term] = Field(max_length=60)
    seniority: Term


class Vacancy(radar.Role):
    company: Text = Field(max_length=150)
    provider: Text = Field(max_length=50)
    source: Literal["live"]


skills = SKILLS + [
    "Excel",
    "Power BI",
    "Machine Learning",
    "R",
    "Looker",
    "Databricks",
    "ETL",
    "Git",
    "CI/CD",
    "Figma",
    "Salesforce",
    "TensorFlow",
    "NLP",
    "Agile",
    "C#",
    ".NET",
    "Angular",
    "Vue",
    "LLM",
    "Product Management",
    "Data Analysis",
]
levels = (
    r"\b(junior|senior|lead|principal|staff|graduate|intern|mid-level|entry-level)\b"
)


def local_profile(cv):
    titles = re.findall(
        r"\b(?:data|product|business|financial|marketing|analytics|ML|machine learning|software|backend|front[ -]?end|full[ -]?stack|platform|cloud|security|DevOps|AI|project|UX) (?:analyst|engineer|scientist|manager|developer|designer|architect)\b",
        cv,
        re.IGNORECASE,
    )
    level = re.search(levels, cv, re.IGNORECASE)
    return Profile(
        titles=list(dict.fromkeys(titles))[:5],
        skills=[x for x in skills if contains(cv, x)],
        seniority=level[0] if level else "Unspecified",
    )


def badges(engine, company, country, description):
    score, name, source = sponsor(
        SimpleNamespace(country=country, company=company), engine
    )
    return dict(
        licensed=score >= 95,
        register=source,
        possible=name if score >= 75 else None,
        **evidence(description),
    )


def score(row, p):
    title = row["title"]
    text = title + " " + row["description"]
    known = {s.lower(): s for s in skills + p.skills}
    lower = text.lower()
    present = {k for k in known if k in lower and contains(lower, k)}
    cv = {s.lower() for s in p.skills}
    words = set(re.findall(r"\w+", title.lower()))
    overlap = max(
        (
            len(words.intersection(t.split())) / len(t.split())
            for t in [re.sub(levels, "", t.lower()).strip() for t in p.titles]
            if t
        ),
        default=0,
    )
    weight = 40 if p.titles else 0
    value = weight * overlap + (100 - weight) * len(cv & present) / max(1, len(present))
    if (
        re.search(levels, title, re.IGNORECASE)
        and p.seniority.lower() != "unspecified"
        and not contains(title, p.seniority)
    ):
        value *= 0.85
    return dict(
        score=round(value),
        matched=sorted(known[k] for k in cv & present),
        missing=sorted(known[k] for k in present - cv),
    )


def unpack(provider, data, employer="", region=""):
    if isinstance(data, list):
        rows = data
    else:
        rows = next(
            (
                data[k]
                for k in ("jobs", "data", "results", "content")
                if isinstance(data.get(k), list)
            ),
            None,
        )
    if rows is None:
        raise ValueError("Unexpected feed")
    for r in rows:
        if not isinstance(r, dict):
            continue

        def get(*keys):
            return next((r[k] for k in keys if r.get(k)), "")

        company = (
            get(
                "company_name",
                "companyName",
                "employerName",
                "employer_name",
                "company",
                "organization",
            )
            or employer
        )
        if isinstance(company, dict):
            company = company.get("display_name") or company.get("name")
        title = get("title", "job_title", "jobTitle", "name")
        url = get(
            "url",
            "job_url",
            "apply_url",
            "application_url",
            "jobUrl",
            "link",
            "job_apply_link",
            "applicationUrl",
            "shortlink",
        )
        loc = get(
            "location",
            "job_location",
            "locationName",
            "candidate_required_location",
            "jobGeo",
            "city",
            "job_city",
        )
        if isinstance(loc, dict):
            loc = loc.get("display_name") or " ".join(
                str(loc.get(k) or "") for k in ("city", "region", "country")
            )
        loc = " ".join(
            str(x) for x in (loc, get("country", "country_code", "job_country")) if x
        ).strip()
        if provider == "SmartRecruiters":
            url = (
                "https://jobs.smartrecruiters.com/"
                + employer
                + "/"
                + str(r.get("id", ""))
            )
        if (
            region
            and not country_of(loc)
            and loc.lower() in ("remote", "hybrid", "home based", "work from home")
        ):
            loc += " " + region
        country = country_of(loc or region)
        if not country or (region and region != country):
            continue
        if not (
            title and company and isinstance(url, str) and url.startswith("https://")
        ):
            continue
        desc = get(
            "description",
            "job_description",
            "jobDescription",
            "snippet",
            "description_text",
            "summary",
            "jobExcerpt",
        )
        if provider == "Workable":
            desc = " ".join(
                str(r.get(k) or "") for k in ("description", "requirements", "benefits")
            )
        try:
            if not radar.safe_url(url):
                continue
            plain = radar.plain_text(desc)
            yield Vacancy(
                company_id=0,
                company=str(company)[:150],
                title=str(title)[:240],
                country=country,
                location=(loc or region)[:300],
                description=plain[:18000],
                url=url,
                provider=provider,
                source="live",
            ).model_dump()
        except ValueError:
            continue


def feeds(term, country, boards):
    env = os.getenv
    key = env("STACK_API_KEY")
    yield (
        "The Stack",
        "https://cvybaiwpmbqykurtdned.supabase.co/rest/v1/jobs_public",
        dict(headers={"apikey": key} if key else {}, params={"limit": 500}),
        "",
        "",
    )
    yield "Arbeitnow", "https://www.arbeitnow.com/api/job-board-api", {}, "", ""
    yield (
        "Remotive",
        "https://remotive.com/api/remote-jobs",
        dict(params={"search": term} if term else {}),
        "",
        "",
    )
    yield (
        "Jobicy",
        "https://jobicy.com/api/v2/remote-jobs",
        dict(params={"count": 50, **({"tag": term} if term else {})}),
        "",
        "",
    )
    yield (
        "Workable",
        "https://apply.workable.com/api/v1/widget/accounts/starling-bank?details=true",
        {},
        "Starling Bank",
        "",
    )
    for name in ("Wise", "ASML"):
        yield (
            "SmartRecruiters",
            f"https://api.smartrecruiters.com/v1/companies/{name}/postings?limit=100",
            {},
            name,
            "",
        )
    defaults = [
        ("greenhouse", "adyen", "Adyen"),
        ("lever", "palantir", "Palantir"),
        ("ashby", "paddle", "Paddle"),
    ]
    seen = set()
    for kind, slug, name in defaults + boards:
        if (kind, slug) in seen:
            continue
        seen.add((kind, slug))
        yield kind, slug, {}, name, ""
    for code, nation in [("UK", "gb"), ("NL", "nl")]:
        if country not in ("All", code):
            continue
        if code == "UK" and env("REED_API_KEY"):
            yield (
                "Reed",
                "https://www.reed.co.uk/api/1.0/search",
                dict(auth=(env("REED_API_KEY"), ""), params=dict(keywords=term)),
                "",
                code,
            )
        location = "United Kingdom" if code == "UK" else "Netherlands"
        if env("JOOBLE_API_KEY"):
            yield (
                "Jooble",
                "https://jooble.org/api/" + quote(env("JOOBLE_API_KEY"), safe=""),
                dict(json=dict(keywords=term, location=location)),
                "",
                code,
            )
        if env("RAPIDAPI_KEY"):
            yield (
                "JSearch",
                "https://jsearch.p.rapidapi.com/search",
                dict(
                    headers={
                        "X-RapidAPI-Key": env("RAPIDAPI_KEY"),
                        "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
                    },
                    params=dict(
                        query=f"{term or 'jobs'} in {location}", country=nation
                    ),
                ),
                "",
                code,
            )


cache = OrderedDict()


async def collect(term, country, boards, refresh):
    async with httpx.AsyncClient(timeout=8) as client:
        pages = {}

        async def fallback(provider, url, name, region):
            if provider in reader.HOSTS:
                slug = {"SmartRecruiters": name, "Workable": "starling-bank"}.get(
                    provider, url
                )
                targets = [(provider, slug, name)]
            else:
                # Aggregators have no single employer page. Use public boards
                # in the selected market without disclosing the original query.
                targets = [
                    ("greenhouse", slug, company)
                    for code, slug, company in [
                        ("UK", "monzo", "Monzo"),
                        ("NL", "adyen", "Adyen"),
                    ]
                    if (region or country) in ("All", code)
                ]
            for target in targets:
                if target not in pages:
                    pages[target] = asyncio.create_task(reader.read(client, *target))
            groups = await asyncio.gather(
                *(pages[t] for t in targets), return_exceptions=True
            )
            return [r for group in groups if isinstance(group, list) for r in group]

        async def one(provider, url, opts, name, region):
            key = (
                provider,
                url,
                name,
                region,
                str(opts.get("params")),
                str(opts.get("json")),
                country if provider not in reader.HOSTS else "",
            )
            try:
                if (
                    not refresh
                    and key in cache
                    and time.monotonic() - cache[key][0] < 600
                ):
                    return cache[key][1], None
                async with asyncio.timeout(13):
                    try:
                        if provider in ("greenhouse", "lever", "ashby"):
                            roles = await radar.fetch_roles(
                                SimpleNamespace(
                                    id=0,
                                    ats_type=provider,
                                    board_slug=url,
                                    client=client,
                                )
                            )
                            rows = [
                                dict(**r.model_dump(), company=name, provider=provider)
                                for r in roles
                            ]
                        else:
                            response = await client.request(
                                "POST" if "json" in opts else "GET", url, **opts
                            )
                            if reader.limited(response):
                                raise httpx.HTTPStatusError(
                                    "Quota reached",
                                    request=response.request,
                                    response=response,
                                )
                            response.raise_for_status()
                            rows = await asyncio.to_thread(
                                lambda: list(
                                    unpack(provider, response.json(), name, region)
                                )
                            )
                    except httpx.HTTPStatusError as exc:
                        if not reader.limited(exc.response):
                            raise
                        rows = await fallback(provider, url, name, region)
                        if not rows:
                            raise
                    cache[key] = (time.monotonic(), rows)
                    cache.move_to_end(key)
                    while len(cache) > 48:
                        cache.popitem(last=False)
                    return rows, None
            except (
                TimeoutError,
                httpx.HTTPError,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
            ):
                return [], provider + " " + (name or region)

        return await asyncio.gather(
            *(one(*args) for args in feeds(term, country, boards))
        )


def rank(engine, batches, q, country, profile):
    unique = {}
    for rows, _ in batches:
        for r in rows:
            if country != "All" and country != r["country"]:
                continue
            if not all(
                t in (r["company"] + " " + r["title"]).lower()
                for t in q.lower().split()
            ):
                continue
            key = (norm(r["company"]), re.sub(r"[^\w+#]", "", r["title"].lower()))
            if key not in unique or len(unique[key]["description"]) < len(
                r["description"]
            ):
                unique[key] = r
    jobs = []
    licenses = {}
    for r in unique.values():
        key = r["company"], r["country"]
        if key not in licenses:
            licenses[key] = badges(engine, *key, "")
        jobs.append(
            dict(
                **r,
                signals={**licenses[key], **evidence(r["description"])},
                match=score(r, profile) if profile else None,
            )
        )
    if profile:
        jobs.sort(key=lambda r: -r["match"]["score"])
    return dict(jobs=jobs, unavailable=[err.strip() for _, err in batches if err])
