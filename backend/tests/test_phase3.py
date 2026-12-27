import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import main
from app.agents import parse, verify
from app.pay import Scenario, nl_pay, simulate, uk_pay
from app.register import lookup_register, replace


def test_uk_bands():
    assert uk_pay(12570) == (0, 0)
    assert uk_pay(50270) == pytest.approx((7540, 3016))
    assert uk_pay(125140)[0] == pytest.approx(37700 * 0.2 + 87440 * 0.4)
    result = simulate(Scenario(country="UK", annual=60000, rent=1500, verified=True))
    assert result["net"] == pytest.approx((60000 - 11432 - 3210.60) / 12, abs=0.01)
    assert result["fees"]["ihs"] == 3105
    assert 60 < result["score"] <= 100


def test_nl():
    assert nl_pay(1000, False) == (0, 0)
    assert nl_pay(46000, True) == nl_pay(46000, False)
    assert nl_pay(50000, True)[1] == 1986
    assert nl_pay(300000, True)[1] == 78600
    assert nl_pay(150000, False)[0] == pytest.approx(
        38883 * 0.3575 + 39543 * 0.3756 + 71574 * 0.495
    )
    s = Scenario(country="NL", annual=90000, rent=1700)
    base = simulate(s)
    with_ruling = simulate(s.model_copy(update={"ruling": True}))
    assert with_ruling["exempt"] == 27000
    assert with_ruling["delta"] == pytest.approx(with_ruling["net"] - base["net"])
    assert with_ruling["delta"] > 0


UK = b"Organisation Name,Town/City,County,Type & Rating,Route\nAlpha Labs,London,,Worker (A rating),Skilled Worker\nOther,York,,Worker,Global Business Mobility\nAlpha Labs,London,,Worker,Skilled Worker"
NL = "\ufeffNaam;KvK-nummer\nMüller B.V.;12345".encode()


def test_replace(tmp_path):
    db = create_engine(f"sqlite:///{tmp_path}/data.db")
    assert replace(db, "UK", UK) == 1
    assert replace(db, "NL", NL) == 1
    assert lookup_register(db, "NL", "Muller BV")[0] == 100
    assert lookup_register(db, "UK", "Alpha Labz")[0] > 75
    assert (
        verify(parse("Dev at Monzo\nLondon UK"), False, db).sponsor_status
        == "Not Listed"
    )
    for data in [
        b"",
        b"company\nJunk",
        b"Organisation Name,Route\nOne,Student",
        b"Organisation Name,Route\nFoo",
    ]:
        with pytest.raises(ValueError):
            replace(db, "UK", data)
    assert lookup_register(db, "UK", "Alpha Labs")[0] == 100
    assert replace(db, "UK", b"Organisation Name\nOther") == 1
    assert lookup_register(db, "UK", "Alpha Labs")[0] == 0
    assert lookup_register(db, "NL", "Muller BV")[0] == 100


def test_portfolio(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "engine", create_engine(f"sqlite:///{tmp_path}/app.db"))
    monkeypatch.setattr(main, "portfolio", True)
    monkeypatch.setenv("ADMIN_TOKEN", "test")
    with TestClient(main.app) as c:
        assert c.post("/api/admin/sponsors/UK", content=UK).status_code == 403
        assert c.post(
            "/api/admin/sponsors/UK",
            content=UK,
            headers={"Authorization": "Bearer test"},
        ).json() == {"imported": 1}
        assert c.get("/api/jobs").status_code == 403
        c.headers["X-Board"] = "a" * 36
        jobs = c.get("/api/jobs").json()
        assert len(jobs) == 8
        url = "/api/jobs/" + str(jobs[0]["id"])
        kit = c.post(url + "/prep", json={"resume": "Python APIs"}).json()
        assert len(kit["questions"]) == 5
        assert kit["questions"][0]["evidence"] == "Python APIs"
        assert (
            c.post(
                "/api/pay", json={"annual": 70000, "rent": 1200, "country": "UK"}
            ).status_code
            == 200
        )
        assert "event: done" in c.post(url + "/run-agents").text
        c.headers["X-Board"] = "b" * 36
        assert c.get(url).status_code == 404
        assert len(c.get("/api/jobs").json()) == 8
