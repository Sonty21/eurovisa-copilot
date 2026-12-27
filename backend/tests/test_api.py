import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import main
from app.agents import execute, parse, verify


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(main, "engine", create_engine(f"sqlite:///{tmp_path}/test.db"))
    with TestClient(main.app) as c:
        yield c


def test_workflow(client):
    assert len(client.get("/api/jobs").json()) == 5
    job = client.post(
        "/api/jobs",
        json={
            "description": "Developer at Monzo\nLondon UK £54,700 annually Python Go"
        },
    ).json()
    path = f"/api/jobs/{job['id']}"
    response = client.post(path + "/run-agents", json={"resume": "Built Python APIs."})
    assert response.text.count("event: progress") == 12, response.text
    assert "event: done" in response.text
    saved = client.get(path).json()
    assert saved["results"]["tailor"]["match_score"] == 50
    assert saved["results"]["visa"]["salary_threshold_met"]
    assert len(saved["trace"]) == 12
    assert client.patch(path + "/move", json={"stage": "Applied"}).status_code == 200
    assert client.get(path).json()["stage"] == "Applied"
    assert client.patch(path + "/move", json={"stage": "invalid"}).status_code == 422


@pytest.mark.parametrize(
    "pay,young,passed",
    [
        ("€5942 monthly", False, True),
        ("€5941 monthly", False, False),
        ("€4357 monthly", True, True),
        ("€4356 monthly", True, False),
        ("€71304 annually", False, True),
        ("€71303 annually", False, False),
        ("up to €9000 monthly", False, False),
        ("", True, False),
    ],
)
def test_threshold(pay, young, passed):
    result = verify(parse("Engineer at Adyen\nAmsterdam NL " + pay), young)
    assert result.salary_threshold_met is passed
    assert result.sponsor_status == "Verified Sponsor"


def test_validation(client):
    assert (
        client.post("/api/jobs", json={"url": "http://127.0.0.1/"}).status_code == 422
    )
    assert (
        client.post("/api/jobs", json={"description": "abc", "demo": False}).status_code
        == 409
    )
    assert client.post("/api/jobs/999/run-agents").status_code == 404
    assert (
        verify(parse("Dev at Monzoo\nLondon UK £54,699–£90,000"), False).sponsor_status
        == "Unverified"
    )
    assert not verify(
        parse("Dev at Monzo\nLondon UK £54,699–£90,000"), False
    ).salary_threshold_met


def test_audit():
    state = dict(
        demo=True,
        scout=parse("Engineer at Adyen\nAmsterdam NL").model_dump(),
        resume="Python",
        tailor={"bullets": ["Python", "Managed 12 people"]},
        letter={"cover_letter": "Dear team,\n\nI led a migration."},
    )
    assert len(asyncio.run(execute("audit", state)).unverified_claims) == 2


def test_live(client, monkeypatch):
    import json
    from types import SimpleNamespace

    from app import provider

    calls = []

    class Fake:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=self)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def create(self, *, model, messages, response_format):
            assert response_format == {"type": "json_object"}
            from app.agents import steps

            title = json.loads(
                messages[0]["content"].split("JSON schema, no Markdown: ")[1]
            )["title"]
            response_format = next(t for t, _ in steps.values() if t.__name__ == title)
            calls.append(response_format.__name__)
            values = {
                "Scout": parse(
                    "Developer at Monzo\nUK £60k annually Python"
                ).model_dump(),
                "Research": {"profile": "Python role at Monzo"},
                "Resume": {
                    "match_score": 90,
                    "bullets": ["Python"],
                    "missing_skills": [],
                },
                "Letter": {"cover_letter": "Dear Monzo, I use Python."},
                "Audit": {"unverified_claims": []},
            }
            result = response_format(**values[response_format.__name__])
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content=result.model_dump_json())
                    )
                ]
            )

    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setattr(provider, "AsyncOpenAI", Fake)
    assert client.get("/api/jobs").json() == []
    job = client.post(
        "/api/jobs", json={"description": "Developer at Monzo\nUK £60k annually Python"}
    ).json()
    path = f"/api/jobs/{job['id']}/run-agents"
    assert client.post(path).status_code == 422
    assert "event: done" in client.post(path, json={"resume": "Python"}).text
    assert calls == ["Scout", "Scout", "Research", "Resume", "Letter", "Audit"]


@pytest.mark.parametrize("stage,wait", [("Applied", 7), ("Interviewing", 5)])
def test_alerts(stage, wait, client):
    from datetime import timedelta

    from app.models import Job, now

    j = Job(stage=stage, stage_updated_at=now() - timedelta(days=wait, minutes=-1))
    assert not j.follow_up_due
    j.stage_updated_at = now() - timedelta(days=wait)
    assert j.follow_up_due
    j.last_followed_up_at = now() - timedelta(days=wait - 1)
    assert not j.follow_up_due
    j.last_followed_up_at = now() - timedelta(days=wait)
    assert j.follow_up_due
    job = next(x for x in client.get("/api/jobs").json() if x["stage"] == stage)
    assert job["follow_up_due"] and job["days_in_stage"] in (6, 9)
    path = "/api/jobs/" + str(job["id"])
    for channel in ("email", "linkedin"):
        draft = client.post(
            path + "/generate-followup", json={"channel": channel}
        ).json()
        assert job["results"]["scout"]["company"] in draft["message"]
    assert not client.patch(path + "/mark-followed-up").json()["follow_up_due"]
    assert client.get(path).json()["last_followed_up_at"]
    assert (
        client.patch(path + "/move", json={"stage": "Offer"}).json()["days_in_stage"]
        == 0
    )


def test_watch(client, monkeypatch):
    from app import radar

    base = "/api/watchlist"
    assert len(client.get(base).json()) == 6
    c = client.post(
        base, json=dict(name="Firm", country="UK", ats_type="lever", board_slug="firm")
    ).json()
    data = {"company_id": c["id"]}
    demo = client.post(base + "/sync", json=data).json()[0]
    assert demo["source"] == "demo"
    j = client.post(base + "/import-job", json=demo).json()
    assert j["stage"] == "Discovered" and j["results"]["scout"]["company"] == "Firm"
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")

    async def mocked(company):
        return radar.normalize(
            company,
            [
                {
                    "text": "Dev",
                    "hostedUrl": "https://example.com/job",
                    "categories": {"location": loc},
                }
                for loc in ("London", "Berlin")
            ],
        )

    monkeypatch.setattr(radar, "fetch_roles", mocked)
    roles = client.post(base + "/sync", json=data).json()
    assert len(roles) == 1 and roles[0]["source"] == "live"
    assert client.post(base + "/import-job", json=roles[0]).json()["demo"] is False

    async def offline(c):
        raise TimeoutError

    monkeypatch.setattr(radar, "fetch_roles", offline)
    assert client.post(base + "/sync", json=data).json()[0]["source"] == "fallback"
    assert client.delete(base + "/" + str(c["id"])).status_code == 204
    assert client.post(base + "/sync", json=data).status_code == 404


def test_stats(client):
    data = client.get("/api/analytics").json()
    assert data["stages"]["Rejected"] == 0
    assert [f["count"] for f in data["funnel"]] == [5, 2, 1, 0]
    assert data["funnel"][2]["rate"] == 50
    assert sum(v[0]["count"] for v in data["countries"].values()) == 5
    j = next(x for x in client.get("/api/jobs").json() if x["stage"] == "Interviewing")
    client.patch(
        f"/api/jobs/{j['id']}/move",
        json={"stage": "Rejected", "rejection_reason": "Visa/Sponsorship"},
    )
    updated = client.get("/api/analytics").json()
    assert (
        updated["funnel"] == data["funnel"]
        and updated["rejections"]["Visa/Sponsorship"] == 1
    )
    assert (
        3
        <= len(client.post("/api/analytics/rejection-insights").json()["insights"])
        <= 5
    )


def test_upgrade(tmp_path):
    from app.pipeline import migrate

    db = create_engine(f"sqlite:///{tmp_path}/legacy.db")
    with db.begin() as c:
        c.exec_driver_sql(
            "CREATE TABLE jobs (id INTEGER,stage TEXT,demo INTEGER,description TEXT)"
        )
        c.exec_driver_sql("INSERT INTO jobs VALUES (1,'Interviewing',0,'Personal job')")
    migrate(db, main.seeds)
    migrate(db, main.seeds)
    with db.connect() as c:
        row = c.exec_driver_sql("SELECT * FROM jobs").first()
        assert (
            row.stage_updated_at
            and row.reached == 2
            and row.description == "Personal job"
        )


@pytest.mark.parametrize(
    "provider,item",
    [
        (
            "ashby",
            {
                "title": "Test",
                "location": "Utrecht",
                "jobUrl": "https://jobs.ashbyhq.com/test/1",
            },
        ),
        (
            "greenhouse",
            {
                "title": "Test",
                "location": {"name": "Amsterdam"},
                "absolute_url": "https://boards.greenhouse.io/test/jobs/1",
            },
        ),
    ],
)
def test_providers(provider, item):
    from app.models import WatchlistCompany
    from app.radar import normalize

    c = WatchlistCompany(id=1, ats_type=provider)
    assert normalize(c, {"jobs": [item]})[0].country == "NL"


def test_live_extras(client, monkeypatch):
    from app import pipeline

    monkeypatch.setenv("OPENAI_API_KEY", "mock")
    from sqlalchemy.orm import Session

    from app.models import Job

    with Session(main.engine) as db:
        j = Job(
            demo=False,
            stage="Rejected",
            reached=1,
            results={"scout": parse("Dev at Monzo\nLondon UK").model_dump()},
            trace=[],
            description="Dev at Monzo",
            rejection_reason="CV Screen",
        )
        db.add(j)
        db.commit()
        path = f"/api/jobs/{j.id}"

    async def mock(schema, prompt, data):
        if schema == pipeline.Draft:
            assert data["company"] == "Monzo"
            return schema(message="Thank you for reviewing my application.")
        assert data["reasons"]["CV Screen"] == 1
        return schema(insights=["Review CV", "Check sponsor", "Prepare examples"])

    monkeypatch.setattr(pipeline, "generate", mock)
    assert (
        client.post(path + "/generate-followup", json={"channel": "email"}).status_code
        == 200
    )
    assert len(client.post("/api/analytics/rejection-insights").json()["insights"]) == 3


def test_samples(client):
    samples = client.get("/api/jobs").json()
    assert {s["stage"] for s in samples} == {
        "Discovered",
        "Visa Verified",
        "Applied",
        "Interviewing",
    }
    assert all(
        j["sample"]
        and j["results"]["visa"]["salary_threshold_met"]
        and j["results"]["tailor"]["match_score"]
        for j in samples
    )
    own = client.post(
        "/api/jobs", json={"description": samples[0]["description"]}
    ).json()
    assert client.post("/api/samples/clear").json() == [own]
    assert client.get("/api/jobs").json() == [own]
    for _ in range(2):
        result = client.post("/api/samples/reset").json()
        assert len(result) == 6 and own in result


def test_chat(client):
    body = {"messages": [dict(role="user", content="Draft a LinkedIn DM")], "job_id": 1}
    assert "Adyen" in client.post("/api/copilot", json=body).json()["answer"]
    body["job_id"] = 999
    assert client.post("/api/copilot", json=body).status_code == 404


def test_deepseek(monkeypatch):
    import httpx
    from openai import BadRequestError
    from types import SimpleNamespace
    from app import provider
    from app.chat import Answer

    calls = []

    class Client:
        def __init__(self, **kwargs):
            assert kwargs["base_url"] == "https://api.deepseek.com"
            self.chat = SimpleNamespace(completions=self)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def create(self, **kwargs):
            assert kwargs["model"] == "deepseek-chat"
            calls.append(kwargs.get("response_format"))
            if len(calls) == 1:
                raise BadRequestError(
                    "Unsupported format",
                    response=httpx.Response(
                        400, request=httpx.Request("POST", "https://example.com")
                    ),
                    body=None,
                )
            content = "invalid" if len(calls) == 2 else '```json\n{"answer":"ok"}\n```'
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
            )

    monkeypatch.setattr(provider, "AsyncOpenAI", Client)
    monkeypatch.setenv("OPENAI_API_KEY", "legacy-test")
    monkeypatch.setenv("OPENAI_MODEL", "deepseek-chat")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.deepseek.com")
    assert asyncio.run(provider.generate(Answer, "test", {})).answer == "ok"
    assert calls == [{"type": "json_object"}, None, None]


def test_live_search_in_demo(client, monkeypatch):
    from app import radar

    async def mock(c):
        return radar.normalize(
            c,
            {
                "jobs": [
                    {
                        "title": "Data Analyst",
                        "location": {"name": "London"},
                        "absolute_url": "https://example.com/job",
                    }
                ]
            },
        )

    monkeypatch.setattr(radar, "fetch_roles", mock)
    company = client.get("/api/watchlist").json()[0]
    role = client.get(f"/api/watchlist/{company['id']}/openings").json()[0]
    assert role["source"] == "live"
    assert client.post("/api/watchlist/import-job?demo=true", json=role).json()["demo"]
