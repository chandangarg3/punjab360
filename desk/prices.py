"""Indian CPI, 2024 base. One authority, checked against underlying index levels."""
import calendar
import json
import re
from datetime import date, timedelta
from decimal import Decimal

from sources import MOSPI

MONTHS = "ਜਨਵਰੀ ਫ਼ਰਵਰੀ ਮਾਰਚ ਅਪ੍ਰੈਲ ਮਈ ਜੂਨ ਜੁਲਾਈ ਅਗਸਤ ਸਤੰਬਰ ਅਕਤੂਬਰ ਨਵੰਬਰ ਦਸੰਬਰ".split()
PORTAL = "https://esankhyiki.mospi.gov.in/macroindicators?product=cpi&tab=api"
RELEASE = "https://www.mospi.gov.in/uploads/latestreleasesfiles/1797245162241-Press%20Release%20of%20CPI%20for%20November%202026.pdf#page=10"
SERIES = (("Punjab","Combined"), ("All India","Combined"), ("Punjab","Rural"), ("Punjab","Urban"))


def previous(month):
    return (month.replace(day=1)-timedelta(days=1)).replace(day=1)


def query(today):
    last = previous(today)
    months = [last, previous(last), previous(previous(last))]
    years = sorted({m.year-d for m in months for d in (0,1)})
    return ("https://api.mospi.gov.in/api/cpi/getCPIData?base_year=2024&year="
            + ",".join(map(str,years)) + "&month_code=" + ",".join(str(m.month) for m in months)
            + "&state_code=1,28&division_code=0&limit=100")


def number(value):
    if not isinstance(value,str) or not re.fullmatch(r"-?[0-9]{1,4}(?:\.[0-9]{1,2})?",value):
        raise ValueError("Invalid CPI field")
    return Decimal(value)


def check(raw, today):
    obj = json.loads(raw)
    rows = obj["data"]
    if (obj["statusCode"] is not True or obj["meta_data"]["totalPages"] != 1
            or obj["meta_data"]["totalRecords"] != len(rows)):
        raise ValueError("Incomplete CPI table")
    index = {}
    for r in rows:
        if (r["base_year"] != "2024" or r["series"] != "Current" or r["division"] != "CPI (General)"
                or any(r[k] is not None for k in ("group","class","item","sub_class","imputation"))):
            raise ValueError("CPI series changed")
        month = date(int(r["year"]),list(calendar.month_name).index(r["month"]),1)
        key = month,r["state"],r["sector"]
        if key in index or month >= today.replace(day=1):
            raise ValueError("Duplicate or future CPI row")
        index[key] = r
    latest = max(m for m,_,_ in index)
    prior = previous(latest)
    if latest < previous(previous(today)):
        raise ValueError("Outdated CPI")

    def rate(month, area, sector):
        r = index[month,area,sector]
        now = number(r["index"])
        base = number(index[month.replace(year=month.year-1),area,sector]["index"])
        reported = number(r["inflation"])
        # Both index levels and the published rate are rounded to two decimals.
        h = Decimal("0.005")
        if min(now,base) < 1 or not -100 < reported < 100:
            raise ValueError("Invalid CPI range")
        if not ((100*(now-h)/(base+h)-100-h) <= reported <= (100*(now+h)/(base-h)-100+h)):
            raise ValueError("CPI growth does not reconcile")
        return reported

    current = [rate(latest,*s) for s in SERIES]
    last = [rate(prior,*s) for s in SERIES]
    # Annexes III–IV were independently transcribed. Never silently revise that edition.
    for month, values in ((latest,current),(prior,last)):
        if month == date(2026,11,1) and values != list(map(Decimal,("5.89","6.17","5.88","5.91"))):
            raise ValueError("Check November revision against NSO release")
    return latest, current, last


def card(raw, today, known):
    month, values, last = check(raw,today)
    period = month.strftime("%Y-%m")
    slug = "punjab-prices-"+period
    pb,india,rural,urban = values
    then = previous(month)
    en = month.strftime("%B %Y")
    pa = f"{MONTHS[month.month-1]} {month.year}"
    delta = pb-last[0]
    gap = abs(pb-india)
    # The API gives the observation period but no release date. Preserve first detection.
    stamp = known.get(slug, today.isoformat())
    refs = [dict(name=MOSPI, url=query(month.replace(day=28)+timedelta(days=5)))]
    if period == "2026-11":
        stamp = "2026-12-14"
        refs.append(dict(name="NSO · pp. 10–11",url=RELEASE))
    return dict(id=slug,date=stamp,observed=len(refs)==1,kind="official",related="prices",
                category="economy",period=period,rates=list(map(float,values)),prior=list(map(float,last)),
                title=[f"Punjab’s annual inflation rate in {en} was {pb:.2f}%",
                       f"{pa} ਵਿੱਚ ਪੰਜਾਬ ਦੀ ਸਾਲਾਨਾ ਮਹਿੰਗਾਈ ਦਰ {pb:.2f}% ਰਹੀ"],
                summary=[f"Punjab’s annual CPI rate moved from {last[0]:.2f}% in {then:%B} to {pb:.2f}% in {month:%B} ({delta:+.2f} percentage points). India recorded {india:.2f}%, a gap of {gap:.2f} points. These provisional averages can differ from a household’s own costs.",
                         f"ਪੰਜਾਬ ਦੀ ਸਾਲਾਨਾ ਖਪਤਕਾਰ ਮਹਿੰਗਾਈ ਦਰ {MONTHS[then.month-1]} ਵਿੱਚ {last[0]:.2f}% ਅਤੇ {MONTHS[month.month-1]} ਵਿੱਚ {pb:.2f}% ਰਹੀ। ਬਦਲਾਅ {delta:+.2f} ਪ੍ਰਤੀਸ਼ਤ ਅੰਕ ਸੀ। ਭਾਰਤ ਦੀ ਦਰ {india:.2f}% ਸੀ। ਇਹ ਮੁੱਢਲੇ ਔਸਤ ਅੰਕੜੇ ਹਨ। ਹਰ ਘਰ ਦੇ ਖ਼ਰਚੇ ਵੱਖਰੇ ਹੋ ਸਕਦੇ ਹਨ।"],
                sources=refs)
