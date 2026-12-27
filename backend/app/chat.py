from typing import Literal

from pydantic import Field

from .models import Schema, Text
from .provider import generate


class Turn(Schema):
    role: Literal["user", "assistant"]
    content: Text = Field(max_length=6000)


class Chat(Schema):
    messages: list[Turn] = Field(min_length=1, max_length=12)
    resume: str = Field(default="", max_length=25000)
    job_id: int | None = None


class Answer(Schema):
    answer: Text = Field(max_length=6000)


async def reply(body, job, demo):
    s = job.results["scout"] if job else {}
    if not demo:
        return await generate(
            Answer,
            "You are EuroVisa Career Copilot. Respond conversationally to the last user message in under 200 words. Use the selected job and CV only as evidence. Never invent experience. Ask for missing eligibility facts and distinguish statutory rules from the app's screening examples. For immigration matters recommend official GOV.UK or IND checks, avoid definitive legal conclusions and avoid quoting unverified current thresholds.",
            dict(
                conversation=[m.model_dump() for m in body.messages],
                role=s,
                cv=body.resume,
            ),
        )
    q = body.messages[-1].content.lower()
    role = s.get("title", "open role")
    company = s.get("company", "your team")
    route = "Highly Skilled Migrant" if s.get("country") == "NL" else "Skilled Worker"
    if "entrant" in q:
        answer = "Are you under 26, currently on a Graduate visa, a recent eligible UK student, or working towards a qualifying professional registration? One of these routes may qualify. Check your occupation code, going rate, visa history and the four-year limit including Graduate time. Confirm with the sponsor and GOV.UK before relying on a reduced salary."
    elif any(x in q for x in ["roast", "resume", "cv"]):
        gaps = [
            t for t in s.get("tech_stack", []) if t.lower() not in body.resume.lower()
        ]
        answer = (
            "Save your CV in My Resume first, then select a role for a targeted review."
            if not body.resume
            else f"For {role}, put your strongest relevant achievement above the fold. "
            + (
                "I couldn't find "
                + ", ".join(gaps)
                + ". Add evidence only if you actually used these tools. "
                if gaps
                else "Show how you applied your skills in a project. "
            )
            + (
                "Explain the baseline for your numbers."
                if any(c.isdigit() for c in body.resume)
                else "I see no numbers. Quantify a verified result such as time saved or error reduction."
            )
        )
    elif any(x in q for x in ["linkedin", "dm", "recruiter"]):
        answer = f"Hi, I’m interested in the {role} position at {company}. Could you share the team’s top priorities and whether {route} sponsorship is available for this role? I’d be happy to send my CV. Many thanks!"
    elif any(x in q for x in ["salary", "hsm", "skilled worker", "visa", "sponsor"]):
        answer = "UK Skilled Worker uses annual pay and an occupation-specific going rate. The app screens developer jobs at £54,700. Dutch HSM uses monthly gross pay excluding holiday allowance. The app checks €5,942 for age 30+ or €4,357 under 30. These are planning filters. Confirm exceptions, current amounts and employer status with GOV.UK and the IND."
    else:
        answer = f"In demo mode I can review a CV, compare salary rules, outline UK new entrant criteria or draft a recruiter message for {role}. Choose a prompt below."
    return Answer(answer=answer)
