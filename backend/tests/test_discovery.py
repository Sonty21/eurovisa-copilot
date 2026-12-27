import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import discovery as d
from app import main
from app.evidence import country_of, evidence


@pytest.mark.parametrize(
    "loc,code",
    [
        ("London, Ontario", None),
        ("Barcelona; Cardiff, London or Remote (UK)", None),
        ("Amsterdam; San Francisco", None),
        ("Amsterdam / Remote", "NL"),
        ("Amsterdam / London", None),
        ("Amsterdam €", "NL"),
        ("Delft", "NL"),
        ("Edinburgh GB", "UK"),
        ("Belfast, Northern Ireland", "UK"),
        ("England", "UK"),
        ("€6000", None),
        ("£60000", "UK"),
        ("Paris, France", None),
        ("Remote EU", None),
        ("London, GB", "UK"),
    ],
)
def test_country(loc, code):
    assert country_of(loc) == code


def test_wording():
    for line in (
        "No visa sponsorship.",
        "Must have existing right to work.",
        "We are unable to sponsor.",
        "Visa sponsorship is not available.",
    ):
        assert evidence("Relocation offered. " + line) == dict(wording="no", quote=line)
    for phrase in (
        "30% ruling",
        "IND HSM",
        "Skilled Worker visa",
        "Visa sponsorship",
        "relocation",
    ):
        assert evidence(phrase)["wording"] == "yes"
    assert evidence("Payments")["wording"] == "unknown"


def test_unified(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(main, "engine", create_engine(f"sqlite:///{tmp_path}/test.db"))
    raw = [
        dict(
            title="Data Analyst",
            company_name=c,
            location=l,
            description=desc,
            url="https://example.com/job",
        )
        for c, l, desc in [
            ("Monzo", "London", "SQL"),
            ("MONZO", "London UK", "SQL Python. No visa sponsorship."),
            ("Adyen", "Amsterdam", "SQL. Visa sponsorship."),
            ("Other", "London", "Excel"),
        ]
    ]

    async def fake(*args):
        return [(list(d.unpack("Arbeitnow", raw)), None), ([], "The Stack")]

    monkeypatch.setattr(d, "collect", fake)
    with TestClient(main.app) as client:
        p = client.post(
            "/api/cv-profile", json={"resume": "Senior Data Analyst. Python SQL."}
        ).json()["profile"]
        assert p["seniority"] == "Senior"
        url = "/api/jobs/live-search?country="
        results = client.post(url + "UK", json=p).json()
        a, b = results["jobs"]
        assert a["match"]["score"] > b["match"]["score"]
        assert a["signals"]["licensed"] and a["signals"]["wording"] == "no"
        assert b["match"]["missing"] == ["Excel"]
        assert results["unavailable"] == ["The Stack"]
        assert [x["company"] for x in client.get(url + "NL").json()["jobs"]] == [
            "Adyen"
        ]
        role = {k: a[k] for k in d.Vacancy.model_fields}
        saved = client.post("/api/jobs/live-import", json=role).json()
        assert saved["signals"] == a["signals"]
        assert (
            client.post(
                "/api/jobs/live-import", json={**role, "country": "NL"}
            ).status_code
            == 422
        )


def test_cache(monkeypatch):
    calls = []

    async def fake(c):
        calls.append(c.board_slug)
        return []

    monkeypatch.setattr(d.radar, "fetch_roles", fake)
    monkeypatch.setattr(d, "feeds", lambda *args: [("lever", "test", {}, "test", "")])
    monkeypatch.setattr(d, "cache", d.OrderedDict())
    for refresh in (False, False, True):
        asyncio.run(d.collect("", "All", [], refresh))
    assert len(calls) == 2
    monkeypatch.setattr(d.time, "monotonic", lambda: 99999999999)
    asyncio.run(d.collect("", "All", [], False))
    assert len(calls) == 3
