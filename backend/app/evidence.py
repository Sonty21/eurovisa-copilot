import re

UK = re.compile(
    r"\b(UK|United Kingdom|Great Britain|Britain|England|Scotland|Wales|Northern Ireland|GB|GBP|London|Bristol|Manchester|Edinburgh|Leeds|Belfast|Glasgow|Birmingham|Cambridge|Oxford|Liverpool|Cardiff|Reading|Nottingham|Sheffield|Brighton|Newcastle|Bournemouth|Southampton|Leicester|Coventry|Milton Keynes)\b",
    re.IGNORECASE,
)
NL = re.compile(
    r"\b(Netherlands|Nederland|NL|Amsterdam|Rotterdam|Eindhoven|Utrecht|Den Haag|The Hague|Delft|Groningen|Haarlem|Leiden|Maastricht|Nijmegen|Breda|Tilburg|Enschede|Amstelveen|Hilversum)\b",
    re.IGNORECASE,
)
OTHER = re.compile(
    r"\b(Ontario|Canada|USA|United States|Australia|New Zealand|Germany|France|Belgium|Spain|India|Poland|Portugal|Singapore|South Africa|Newfoundland|New South Wales|New England|Dublin|Berlin|Paris|New York|San Francisco|Boston|Barcelona|Madrid|Munich|Toronto|Vancouver|Sydney|Brussels|Zurich|Milan|Warsaw|Vienna|Lisbon|(?<!Northern )Ireland)\b|,\s*(ON|CA|MA|AL|US|PA|TX|NY|KY|NSW|DE|FR|BE)\b",
    re.IGNORECASE,
)


def country_of(location):
    if len(location) < 301 and "\n" not in location:
        parts = re.split(r"\s*(?:;|/|\|)\s*", location)
        if len(parts) > 1 and any(
            not (
                UK.search(p)
                or NL.search(p)
                or re.fullmatch("remote|hybrid|on.site", p, re.I)
            )
            for p in parts
            if p
        ):
            return None
    if OTHER.search(location):
        return None
    uk, nl = bool(UK.search(location)), bool(NL.search(location))
    if uk and nl:
        return None
    if nl:
        return "NL"
    if uk or "£" in location:
        return "UK"


negative = re.compile(
    r"\b(?:no|not|cannot|can['’]t|unable to|won['’]t|without|don['’]t|ineligible for|do not|will not)\b[^.!?\n]{0,48}?\bsponsor(?:ship|ing)?\b|\bsponsor(?:ship|ing)?\b[^.!?\n]{0,40}?\b(?:not (?:available|offered|provided|supported|possible)|unavailable|isn['’]t available)|\b(?:must|require[sd]?|already|existing|need to)\b[^.!?\n]{0,55}\b(?:right to work|work authori[sz]ation|authori[sz]ed to work|work permit|eligible to work)",
    re.IGNORECASE,
)
positive = re.compile(
    r"\b(?:visa sponsorship|sponsor(?:ing)? (?:a |your |work )?visas?|skilled worker (?:visa|sponsorship)|IND HSM|highly skilled migrant|30% (?:tax )?ruling|sponsorship (?:is )?(?:available|provided|offered)|(?:offer|provide) sponsorship)|(?<!no )(?<!not )\brelocation\b(?! (?:is )?not)",
    re.IGNORECASE,
)


def evidence(text):
    for label, pattern in [("no", negative), ("yes", positive)]:
        m = pattern.search(text)
        if m:
            start = max(text.rfind(c, 0, m.start()) + 1 for c in ".!?\n")
            end = re.search(r"[.!?\n]", text[m.end() :])
            return dict(
                wording=label,
                quote=text[
                    max(start, m.start() - 120) : m.end()
                    + min(150, end.start() + 1 if end else 150)
                ].strip(),
            )
    return dict(wording="unknown", quote="")
