import asyncio
import csv
import json
import os
import secrets
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import Session

from . import chat, discovery, radar
from . import pipeline as pipe
from .agents import SAMPLE, execute, graph, steps
from .fetch import fetch
from .models import ROOT, Base, Create, Job, Move, Run, WatchlistCompany, now
from .pay import Scenario, simulate
from .prep import prepare
from .provider import generate, providers
from .register import replace

engine = create_engine(
    os.getenv("DATABASE_URL", f"sqlite:///{ROOT}/career.db"),
    connect_args={"check_same_thread": False},
)
portfolio = os.getenv("PORTFOLIO_MODE", "false").lower() == "true"
active = set()
seeds = [
    (
        "Data Analyst at Adyen\nAmsterdam NL €6,400–€7,200 monthly. SQL Python Tableau Snowflake. Visa sponsorship available.",
        "Discovered",
    ),
    (
        "ML Engineer at Monzo\nLondon UK £90,000–£115,000 annually. Python PyTorch AWS Docker Kubernetes. Skilled Worker sponsorship.",
        "Visa Verified",
    ),
    (
        "Analytics Engineer at Booking.com\nAmsterdam NL €82,000–€98,000 annually. SQL dbt Python Airflow. Visa sponsorship available.",
        "Applied",
    ),
    (
        "Product Analyst at Revolut\nLondon UK £68,000–£85,000 annually. SQL Tableau Python Pandas. Skilled Worker sponsorship.",
        "Interviewing",
    ),
    (
        "Data Scientist at Deliveroo\nLondon UK £82,000–£105,000 annually. Python Spark SQL BigQuery. Visa sponsorship available.",
        "Discovered",
    ),
]


def insert_samples(db, demo):
    for description, stage, results, trace in app.state.templates:
        job = Job(
            description=description,
            stage=stage,
            sample=True,
            stage_updated_at=pipe.aged(stage),
            reached=pipe.levels.get(stage, 0),
            demo=demo,
            results={**results, "sample_resume": True},
            trace=trace,
        )
        db.add(job)
        if portfolio:
            db.flush()
            db.connection().exec_driver_sql(
                "INSERT INTO boards VALUES (?,?)", (db.info["token"], job.id)
            )


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    pipe.migrate(engine, seeds)
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE TABLE IF NOT EXISTS boards(token TEXT, job INTEGER UNIQUE, PRIMARY KEY(token,job))"
        )
        conn.exec_driver_sql(
            "CREATE TABLE IF NOT EXISTS initialized(owner TEXT PRIMARY KEY)"
        )
    app.state.templates = []
    for description, stage in seeds:
        state = await graph.ainvoke(
            dict(
                description=description,
                demo=True,
                resume=SAMPLE,
                under_30=False,
                registry=engine,
            )
        )
        app.state.templates.append(
            (
                description,
                stage,
                {k: state[k] for k in steps},
                [dict(agent=k, status="completed") for k in steps],
            )
        )
    if not portfolio:
        with Session(engine) as db:
            if (
                db.connection()
                .exec_driver_sql("INSERT OR IGNORE INTO initialized VALUES ('local')")
                .rowcount
                and db.scalar(select(Job.id).limit(1)) is None
            ):
                insert_samples(db, mode(None))
            db.commit()
    yield
    engine.dispose()


app = FastAPI(title="EuroVisa Career Copilot", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip().rstrip("/")
        for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")
        if o.strip()
    ],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization", "X-Board"],
)


def session(x_board: str = Header(default="")):
    if portfolio and (len(x_board) != 36 or not x_board.replace("-", "").isalnum()):
        raise HTTPException(403, "Missing board token")
    with Session(engine, expire_on_commit=False) as db:
        db.info["token"] = x_board
        yield db


def mode(demo):
    available = not portfolio and any(providers())
    if demo is False and not available:
        raise HTTPException(
            409,
            "Configure GEMINI_API_KEY, DEEPSEEK_API_KEY or OPENAI_API_KEY for live mode",
        )
    return not available if demo is None else demo


def lookup(db, id):
    if (
        portfolio
        and not db.connection()
        .exec_driver_sql(
            "SELECT 1 FROM boards WHERE token=? AND job=?", (db.info["token"], id)
        )
        .first()
    ):
        raise HTTPException(404, "Job not found")
    job = db.get(Job, id)
    if not job:
        raise HTTPException(404, "Job not found")
    return job


@app.get("/api/config")
def config():
    return dict(
        default_demo=mode(None),
        live_available=not mode(None),
        provider=next((p.name for p in providers()), "Demo")
        if not portfolio
        else "Demo",
    )


@app.get("/api/jobs")
def jobs(demo: bool | None = None, db: Session = Depends(session)):
    query = select(Job).where(Job.demo == mode(demo))
    if portfolio:
        token = db.info["token"]
        conn = db.connection()
        if (
            conn.exec_driver_sql(
                "INSERT OR IGNORE INTO initialized VALUES (?)", (token,)
            ).rowcount
            and not conn.exec_driver_sql(
                "SELECT 1 FROM boards WHERE token=? LIMIT 1", (token,)
            ).first()
        ):
            insert_samples(db, True)
        ids = [
            r[0]
            for r in conn.exec_driver_sql(
                "SELECT job FROM boards WHERE token=?", (token,)
            )
        ]
        db.commit()
        query = query.where(Job.id.in_(ids))
    return [view(j) for j in db.scalars(query.order_by(Job.id.desc()))]


def view(job):
    data = pipe.view(job)
    scout = job.results["scout"]
    data["signals"] = discovery.badges(
        engine, scout["company"], scout["country"], job.description
    )
    return data


@app.post("/api/cv-profile")
async def profile(body: Run, demo: bool | None = None, db: Session = Depends(session)):
    if not body.resume:
        raise HTTPException(422, "Resume required")
    if not mode(demo):
        try:
            parsed = await generate(
                discovery.Profile,
                "Extract up to five suitable job titles, up to 60 evidenced core skills and seniority. Use short search terms, no personal identifiers.",
                {"resume": body.resume},
            )
            return dict(profile=parsed, method="AI")
        except Exception:
            return dict(
                profile=discovery.local_profile(body.resume), method="Local fallback"
            )
    return dict(profile=discovery.local_profile(body.resume), method="Local demo")


@app.get("/api/jobs/live-search")
async def search_get(
    q: str = Query("", max_length=150),
    country: Literal["UK", "NL", "All"] = "All",
    refresh: bool = False,
    db: Session = Depends(session),
):
    return await live_search(None, q, country, refresh, db)


@app.post("/api/jobs/live-search")
async def live_search(
    profile: discovery.Profile | None = None,
    q: str = Query("", max_length=150),
    country: Literal["UK", "NL", "All"] = "All",
    refresh: bool = False,
    db: Session = Depends(session),
):
    boards = [(c.ats_type, c.board_slug, c.name) for c in watch(db)]
    db.commit()
    term = q.strip() or (
        profile.titles[0][:120]
        if profile and profile.titles
        else profile.skills[0][:80]
        if profile and profile.skills
        else ""
    )
    batches = await discovery.collect(term, country, boards, refresh)
    return await run_in_threadpool(discovery.rank, engine, batches, q, country, profile)


@app.post("/api/jobs/live-import", status_code=201)
def import_live(
    body: discovery.Vacancy, demo: bool | None = None, db: Session = Depends(session)
):
    if (
        not body.url
        or not radar.safe_url(body.url)
        or radar.country_of(body.location) != body.country
    ):
        raise HTTPException(422, "Invalid posting URL or location")
    description, scout = radar.imported(SimpleNamespace(name=body.company), body)
    return save(
        db,
        Job(
            demo=mode(demo),
            description=description,
            url=body.url,
            stage="Discovered",
            results={"scout": scout.model_dump(), "ats_source": "live"},
            trace=[],
        ),
    )


@app.get("/api/jobs/{id}")
def detail(id: int, db: Session = Depends(session)):
    return view(lookup(db, id))


@app.post("/api/jobs", status_code=201)
async def create(body: Create, db: Session = Depends(session)):
    demo = mode(body.demo)
    try:
        description = body.description or await fetch(body.url)
        scout = await execute("scout", dict(description=description, demo=demo))
    except (ValueError, OSError, IndexError, OverflowError) as exc:
        raise HTTPException(
            422,
            "Paste a UK/NL posting with title at company, location and salary if known",
        ) from exc
    except Exception as exc:
        raise HTTPException(502, "Unable to fetch or process posting") from exc
    job = Job(
        description=description,
        url=str(body.url) if body.url else None,
        demo=demo,
        stage="Discovered",
        results={"scout": scout.model_dump()},
        trace=[],
    )
    return save(db, job)


def save(db, job):
    db.add(job)
    if portfolio:
        db.flush()
        db.connection().exec_driver_sql(
            "INSERT INTO boards VALUES (?,?)", (db.info["token"], job.id)
        )
    db.commit()
    return view(job)


@app.patch("/api/jobs/{id}/move")
def move(id: int, body: Move, db: Session = Depends(session)):
    job = lookup(db, id)
    if job.stage != body.stage:
        job.stage_updated_at = now()
        job.stage = body.stage
    job.rejection_reason = body.rejection_reason if job.stage == "Rejected" else None
    job.reached = max(
        job.reached,
        pipe.levels.get(
            job.stage,
            (2 if body.rejection_reason == "Tech Round" else 1)
            if job.stage == "Rejected"
            else 0,
        ),
    )
    db.commit()
    return view(job)


def event(name, data):
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


@app.post("/api/jobs/{id}/run-agents")
async def run(id: int, body: Run = Run(), db: Session = Depends(session)):
    with db:
        job = lookup(db, id)
        if not mode(job.demo) and not body.resume:
            raise HTTPException(422, "Resume required")
        source = job.results.get("ats_source")
        state = dict(
            description=job.description,
            demo=job.demo,
            resume=body.resume or SAMPLE,
            under_30=body.under_30,
            delay=job.demo,
            registry=engine,
        )
        if source:
            state["scout"] = job.results["scout"]
    if id in active:
        raise HTTPException(409, "Already running")
    active.add(id)

    async def stream():
        trace = []
        results = {"ats_source": source} if source else {}

        results["sample_resume"] = not bool(body.resume)

        def persist(**fields):
            with engine.begin() as conn:
                conn.execute(
                    update(Job).where(Job.id == id).values(trace=trace, **fields)
                )

        try:
            async with asyncio.timeout(300):
                async for message in graph.astream(state, stream_mode="custom"):
                    trace.append({k: message[k] for k in ("agent", "status")})
                    if "result" in message:
                        results[message["agent"]] = message["result"]
                    persist()
                    yield event("progress", message)
            persist(results=results)
            yield event("done", {"id": id})
        except (Exception, asyncio.CancelledError) as exc:
            trace.append(
                dict(
                    agent=trace[-1]["agent"] if trace else "scout",
                    status="cancelled"
                    if isinstance(exc, asyncio.CancelledError)
                    else "failed",
                )
            )
            persist()
            if isinstance(exc, asyncio.CancelledError):
                raise
            yield event("error", trace[-1])
        finally:
            active.discard(id)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.post("/api/pay")
def pay(body: Scenario):
    return simulate(body)


@app.post("/api/jobs/{id}/prep")
async def prep(id: int, body: Run, db: Session = Depends(session)):
    job = lookup(db, id)
    if not mode(job.demo) and not body.resume:
        raise HTTPException(422, "Resume required")
    try:
        return await prepare(job, body.resume or SAMPLE)
    except Exception as exc:
        raise HTTPException(502, "Could not generate interview prep") from exc


@app.post("/api/admin/sponsors/{country}")
async def upload(
    country: Literal["UK", "NL"],
    request: Request,
    authorization: str = Header(default=""),
):
    token = os.getenv("ADMIN_TOKEN", "")
    if not token or not secrets.compare_digest(
        authorization.encode(), ("Bearer " + token).encode()
    ):
        raise HTTPException(403, "Import disabled or invalid admin token")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 40 * 1024 * 1024:
            raise HTTPException(413, "40 MB maximum")
        data.extend(chunk)
    try:
        return {
            "imported": await run_in_threadpool(replace, engine, country, bytes(data))
        }
    except (csv.Error, ValueError) as exc:
        raise HTTPException(
            422, "Check the CSV encoding, country, headers and rows"
        ) from exc


@app.post("/api/jobs/{id}/generate-followup")
async def draft(id: int, body: pipe.Channel, db: Session = Depends(session)):
    job = lookup(db, id)
    mode(job.demo)
    return await pipe.follow(job, body.channel)


@app.patch("/api/jobs/{id}/mark-followed-up")
def mark(id: int, db: Session = Depends(session)):
    job = lookup(db, id)
    job.last_followed_up_at = now()
    db.commit()
    return view(job)


@app.get("/api/analytics")
def stats(demo: bool | None = None, db: Session = Depends(session)):
    return pipe.analytics(jobs(demo, db))


@app.post("/api/analytics/rejection-insights")
async def advice(demo: bool | None = None, db: Session = Depends(session)):
    return await pipe.insights(jobs(demo, db), mode(demo))


def owner(db):
    return db.info["token"] if portfolio else "local"


def watch(db):
    return radar.companies(db, owner(db))


def company(db, id):
    for c in watch(db):
        if c.id == id:
            return c
    raise HTTPException(404, "Company not found")


@app.get("/api/watchlist")
def list_watch(db: Session = Depends(session)):
    return [radar.public(c) for c in watch(db)]


@app.post("/api/watchlist", status_code=201)
def add_watch(body: radar.Company, db: Session = Depends(session)):
    rows = watch(db)
    if len(rows) >= 30:
        raise HTTPException(422, "Watchlist limit reached")
    if any(
        c.ats_type == body.ats_type and c.board_slug == body.board_slug for c in rows
    ):
        raise HTTPException(409, "Board already tracked")
    row = WatchlistCompany(owner=owner(db), **body.model_dump())
    db.add(row)
    db.commit()
    return radar.public(row)


@app.delete("/api/watchlist/{id}", status_code=204)
def remove_watch(id: int, db: Session = Depends(session)):
    company(db, id).removed = True
    db.commit()


@app.post("/api/watchlist/sync")
async def sync_watch(
    body: radar.Sync = radar.Sync(),
    demo: bool | None = None,
    db: Session = Depends(session),
):
    rows = watch(db) if body.company_id is None else [company(db, body.company_id)]
    roles = await radar.sync(rows, mode(demo))
    db.commit()
    names = {c.id: c.name for c in rows}
    return [
        dict(
            **r.model_dump(),
            signals=discovery.badges(
                engine, names[r.company_id], r.country, r.description
            ),
        )
        for r in roles
    ]


class RadarImport(radar.Role):
    signals: dict | None = None


@app.post("/api/watchlist/import-job", status_code=201)
def import_watch(
    body: RadarImport, demo: bool | None = None, db: Session = Depends(session)
):
    c = company(db, body.company_id)
    if body.url and not radar.safe_url(body.url):
        raise HTTPException(422, "Invalid job link")
    description, scout = radar.imported(c, body)
    return save(
        db,
        Job(
            demo=mode(demo),
            description=description,
            url=body.url,
            stage="Discovered",
            results={"scout": scout.model_dump(), "ats_source": body.source},
            trace=[],
        ),
    )


@app.post("/api/samples/{action}")
def samples(
    action: Literal["clear", "reset"],
    demo: bool | None = None,
    db: Session = Depends(session),
):
    ids = [j["id"] for j in jobs(demo, db) if j["sample"]]
    if active.intersection(ids):
        raise HTTPException(409, "Wait for sample runs to finish")
    for id in ids:
        db.delete(lookup(db, id))
        if portfolio:
            db.connection().exec_driver_sql(
                "DELETE FROM boards WHERE token=? AND job=?", (owner(db), id)
            )
    db.flush()
    if action == "reset":
        insert_samples(db, mode(demo))
    db.commit()
    return jobs(demo, db)


@app.post("/api/copilot")
async def copilot(
    body: chat.Chat, demo: bool | None = None, db: Session = Depends(session)
):
    selected = mode(demo)
    job = lookup(db, body.job_id) if body.job_id is not None else None
    if job and job.demo != selected:
        raise HTTPException(404, "Select a job from the active board")
    try:
        return await chat.reply(body, job, selected)
    except Exception as exc:
        raise HTTPException(
            502, "Copilot could not answer. Check provider settings and retry."
        ) from exc


@app.get("/api/watchlist/{id}/openings")
async def openings(id: int, db: Session = Depends(session)):
    c = company(db, id)
    try:
        return await asyncio.wait_for(radar.fetch_roles(c), 15)
    except Exception as exc:
        raise HTTPException(
            502, "This hiring board is temporarily unavailable."
        ) from exc
