"""Annualised estimates using fixed 2026 tax tables. Amounts in local currency."""

from typing import Literal

from pydantic import Field

from .models import Schema


class Scenario(Schema):
    annual: float = Field(gt=0, le=10000000)
    rent: float = Field(ge=0, le=100000)
    ruling: bool = False
    young: bool = False
    country: Literal["UK", "NL"]
    verified: bool = False


def uk_pay(gross):
    allowance = max(0, 12570 - max(0, gross - 100000) / 2)
    taxable = max(0, gross - allowance)
    tax = (
        0.20 * min(taxable, 37700)
        + 0.40 * max(0, min(taxable, 125140) - 37700)
        + 0.45 * max(0, taxable - 125140)
    )
    ni = 0.08 * max(0, min(gross, 50270) - 12570) + 0.02 * max(0, gross - 50270)
    return tax, ni


def nl_pay(gross, ruling):
    # Full-year, below AOW age. Leave taxable wages strictly above the general floor.
    exempt = min(0.30 * min(gross, 262000), max(0, gross - 48014)) if ruling else 0
    wage = gross - exempt
    tax = (
        0.3575 * min(wage, 38883)
        + 0.3756 * max(0, min(wage, 78426) - 38883)
        + 0.495 * max(0, wage - 78426)
    )
    general = max(0, 3115 - 0.06398 * max(0, wage - 29736))
    if wage <= 11965:
        labour = 0.08324 * wage
    elif wage <= 25845:
        labour = 996 + 0.31009 * (wage - 11965)
    elif wage <= 45592:
        labour = 5300 + 0.01950 * (wage - 25845)
    else:
        labour = max(0, 5685 - 0.0651 * (wage - 45592))
    return max(0, tax - general - labour), exempt


def simulate(s: Scenario):
    gross = s.annual
    uk = s.country == "UK"
    threshold = 54700 if uk else 12 * (4357 if s.young else 5942)
    ni = exempt = delta = 0
    fees = None
    if uk:
        tax, ni = uk_pay(gross)
        fees = dict(ihs=1035 * 3, visa=819, certificate=525, skills=1320 * 3)
    else:
        standard, _ = nl_pay(gross, False)
        reduced, allowance = nl_pay(gross, True)
        tax, exempt = (reduced, allowance) if s.ruling else (standard, 0)
        delta = round((gross - reduced) / 12, 2) - round((gross - standard) / 12, 2)
    net = round((gross - tax - ni) / 12, 2)
    left = net - s.rent
    margin = gross / threshold - 1
    # 40 sponsor points, 20 for clearing the floor plus up to 10, 30 for retaining half of net.
    score = (
        (40 if s.verified else 0)
        + (20 + min(10, margin * 50) if margin >= 0 else 0)
        + min(30, 60 * max(0, left) / net)
        if net > 0
        else 0
    )
    return dict(
        net=net,
        tax=round(tax, 2),
        ni=round(ni, 2),
        exempt=round(exempt, 2),
        delta=round(delta, 2),
        left=round(left, 2),
        score=round(score),
        margin=round(margin * 100, 1),
        fees=fees,
    )
