"""Read public careers pages only. Never proxy an authenticated jobs endpoint."""

import asyncio
import os
import re
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup

from .evidence import country_of

HOSTS = {
    "greenhouse": "job-boards.greenhouse.io",
    "lever": "jobs.lever.co",
    "ashby": "jobs.ashbyhq.com",
    "Workable": "apply.workable.com",
    "SmartRecruiters": "careers.smartrecruiters.com",
}


def limited(response):
    if response.status_code in (429, 402):
        return True
    if response.status_code not in (200, 400, 403, 503):
        return False
    if response.status_code == 200 and not response.content.lstrip().startswith(b"{"):
        return False
    if response.status_code == 200:
        try:
            data = response.json()
        except ValueError:
            return False
        message = " ".join(
            str(data.get(k, ""))
            for k in ("error", "message", "status", "code", "detail")
        )
    else:
        message = response.text[:1500]
    return bool(
        re.search(
            r"quota|rate[ _-]?limit|too many requests|resource.exhausted|limit exceeded|\b429\b",
            message,
            re.I,
        )
    )


def listings(html, board, company, slug):
    soup = BeautifulSoup(html, "html.parser")
    seen = set()
    for link in soup.select("a[href]"):
        url = urljoin(board + "/", link["href"])
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname
            not in (*HOSTS.values(), "jobs.smartrecruiters.com", "boards.greenhouse.io")
            or parsed.username
        ):
            continue
        path = parsed.path.strip("/")
        if not re.match(
            re.escape(slug) + r"/(?:jobs/|j/)?[\w-]{5,}(?:/|$)", path, re.I
        ):
            continue
        card = (
            link.find_parent(["tr", "li", "article"])
            or link.find_parent(
                class_=re.compile(r"^(posting|opening|job-post|job-card)$")
            )
            or link
        )
        location = card.select_one(
            '[class*="location" i], [itemprop="jobLocation"],[data-qa="job-location"]'
        )
        title = card.select_one('h2,h3,h4,h5,[class*="title" i],[data-qa="job-title"]')
        fragments = list(link.stripped_strings)
        if not fragments:
            continue
        label = title.get_text(" ", strip=True) if title else fragments[0]
        loc = (
            location.get_text(" ", strip=True) if location else " ".join(fragments[1:])
        )
        country = country_of(loc)
        if not country or url in seen or label.lower() in ("apply", "apply now"):
            continue
        seen.add(url)
        yield dict(
            company_id=0,
            company=company,
            title=label[:240],
            location=loc[:300],
            country=country,
            description=card.get_text(" ", strip=True)[:18000],
            url=url,
            source="live",
            provider="Jina Reader",
        )


async def read(client, kind, slug, company):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,90}", slug):
        return []
    page = f"https://{HOSTS[kind]}/{slug}"
    headers = {"X-Return-Format": "html"}
    if key := os.getenv("JINA_API_KEY"):
        headers["Authorization"] = "Bearer " + key
    response = await client.get("https://r.jina.ai/" + page, headers=headers, timeout=6)
    response.raise_for_status()
    return await asyncio.to_thread(
        lambda: list(listings(response.text, page, company, slug))
    )
