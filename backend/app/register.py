import csv
import io
import unicodedata
from datetime import date

from rapidfuzz import fuzz, process
from sqlalchemy import text


def norm(value):
    return "".join(
        c for c in unicodedata.normalize("NFKD", value.casefold()) if c.isalnum()
    )


def parse_register(country, data):
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = data.decode("cp1252")
    if not content.strip() or "\x00" in content:
        raise ValueError("Invalid CSV")
    header = content.lstrip().splitlines()[0]
    delimiter = max(",;\t", key=header.count)
    reader = csv.DictReader(
        io.StringIO(content.lstrip(), newline=""), delimiter=delimiter, strict=True
    )
    cols = {norm(k): k for k in reader.fieldnames}
    names = (
        ("organisationname", "organizationname", "sponsorname")
        if country == "UK"
        else (
            "naam",
            "naamorganisatie",
            "naamonderneming",
            "naamwerkgever",
            "naamreferent",
            "naamerkendreferent",
            "naamvandeorganisatie",
            "naamvanorganisatie",
            "nameoftheorganisation",
            "nameorganisation",
            "nameofrecognizedsponsor",
            "nameofrecognisedsponsor",
            "organisationnameaslistedinthecommercialregister",
            "name",
            "organisationname",
            "nameoforganisation",
            "companyname",
            "erkendreferent",
            "organisatie",
            "organisation",
        )
    )
    column = next((cols[k] for k in names if k in cols), None)
    if not column or (country == "NL" and "route" in cols):
        raise ValueError("Unexpected register headers for " + country)
    entries = {}
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("Malformed CSV row")
        if (
            country == "UK"
            and "route" in cols
            and norm(row[cols["route"]]) != "skilledworker"
        ):
            continue
        name = row[column].strip()
        if not norm(name):
            continue
        if len(name) > 500:
            raise ValueError("Company name too long")
        entries[norm(name)] = name
    if not entries:
        raise ValueError("No eligible sponsors")
    return entries


def replace(engine, country, data):
    entries = parse_register(country, data)
    with engine.begin() as db:
        db.exec_driver_sql(
            "CREATE TABLE IF NOT EXISTS sponsors(country TEXT, key TEXT, name TEXT, imported TEXT, PRIMARY KEY(country,key)) WITHOUT ROWID"
        )
        db.exec_driver_sql("DELETE FROM sponsors WHERE country=?", (country,))
        today = date.today().isoformat()
        db.exec_driver_sql(
            "INSERT INTO sponsors VALUES (?,?,?,?)",
            [(country, k, n, today) for k, n in entries.items()],
        )
    return len(entries)


def lookup_register(engine, country, company):
    key = norm(company)
    with engine.connect() as db:
        if not db.scalar(
            text("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sponsors'")
        ):
            return None
        source = db.exec_driver_sql(
            "SELECT imported FROM sponsors WHERE country=? LIMIT 1", (country,)
        ).scalar()
        if not source:
            return None
        label = f"{country} imported register · {source}"
        exact = db.exec_driver_sql(
            "SELECT name FROM sponsors WHERE country=? AND key=?", (country, key)
        ).scalar()
        if exact:
            return 100, exact, label
        # Indexed ranges on the composite primary key keep fuzzy comparisons bounded.
        prefix = key[:2]
        rows = db.exec_driver_sql(
            "SELECT key,name FROM sponsors WHERE country=? AND key>=? AND key<?",
            (country, prefix, prefix + chr(0x10FFFF)),
        ).all()
        if not rows:
            return 0, None, label
        _, score, i = process.extractOne(key, [r.key for r in rows], scorer=fuzz.ratio)
        return score, rows[i].name, label
