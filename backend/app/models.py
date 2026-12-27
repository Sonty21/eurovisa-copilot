from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
from sqlalchemy import JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ROOT = Path(__file__).resolve().parents[1]
Stage = Literal[
    "Discovered", "Visa Verified", "Applied", "Interviewing", "Offer", "Rejected"
]
Text = Annotated[str, Field(min_length=1)]
Score = Annotated[int, Field(ge=0, le=100)]
Money = Annotated[int, Field(gt=0)]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


Reason = Literal[
    "No Response", "CV Screen", "Tech Round", "Visa/Sponsorship", "Salary", "Other"
]


def now():
    return datetime.now(UTC).replace(tzinfo=None)


class Move(Schema):
    stage: Stage
    rejection_reason: Reason | None = None


class Create(Schema):
    description: Annotated[Text, Field(max_length=30000)] | None = None
    url: HttpUrl | None = None
    demo: bool | None = None

    @model_validator(mode="after")
    def source(self):
        if bool(self.description) == bool(self.url):
            raise ValueError("Supply either description or url")
        return self


class Run(Schema):
    resume: Annotated[Text, Field(max_length=25000)] | None = None
    under_30: bool = False


class Scout(Schema):
    title: Text
    company: Text
    country: Literal["UK", "NL"]
    city: str | None
    salary_min: Money | None
    salary_max: Money | None
    period: Literal["annual", "monthly"] | None
    currency: Literal["GBP", "EUR"] | None
    tech_stack: list[Text]
    visa_mentioned: bool

    @model_validator(mode="after")
    def bounds(self):
        if self.salary_min and self.salary_max and self.salary_min > self.salary_max:
            raise ValueError("Invalid salary range")
        return self


class Visa(Schema):
    sponsor_status: Literal["Verified Sponsor", "Unverified", "Not Listed"]
    visa_route: Literal["UK Skilled Worker", "NL Highly Skilled Migrant"]
    salary_threshold_met: bool
    threshold: int
    matched_company: str | None
    source: str


class Research(Schema):
    profile: Text


class Resume(Schema):
    match_score: Score
    bullets: list[Text]
    missing_skills: list[Text]


class Letter(Schema):
    cover_letter: Text


class Audit(Schema):
    unverified_claims: list[Text]


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    demo: Mapped[bool]
    stage: Mapped[str]
    description: Mapped[str]
    url: Mapped[str | None]
    results: Mapped[dict] = mapped_column(JSON)
    trace: Mapped[list] = mapped_column(JSON)
    sample: Mapped[bool] = mapped_column(default=False)
    stage_updated_at: Mapped[datetime] = mapped_column(default=now)
    last_followed_up_at: Mapped[datetime | None]
    rejection_reason: Mapped[str | None]
    reached: Mapped[int] = mapped_column(default=0)

    @property
    def days_in_stage(self):
        return max(0, (now() - self.stage_updated_at).days)

    @property
    def follow_up_due(self):
        wait = {"Applied": 7, "Interviewing": 5}.get(self.stage)
        return (
            wait is not None
            and self.days_in_stage >= wait
            and (
                not self.last_followed_up_at
                or (now() - self.last_followed_up_at).days >= wait
            )
        )


class WatchlistCompany(Base):
    __tablename__ = "watchlist"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(index=True)
    name: Mapped[str]
    country: Mapped[str]
    ats_type: Mapped[str]
    board_slug: Mapped[str]
    last_synced_at: Mapped[datetime | None]
    removed: Mapped[bool] = mapped_column(default=False)
