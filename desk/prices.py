"""Indian CPI, 2024 base. One authority, checked against underlying index levels."""
import calendar
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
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


def annual_rate(row, earlier):
    now, base, reported = number(row["index"]), number(earlier["index"]), number(row["inflation"])
    h = Decimal("0.005")
    if min(now,base) < 1 or not -100 < reported < 100:
        raise ValueError("Invalid CPI range")
    if not ((100*(now-h)/(base+h)-100-h) <= reported <= (100*(now+h)/(base-h)-100+h)):
        raise ValueError("CPI growth does not reconcile")
    return reported


FOOD = "MoSPI · Food and beverages"
SERVICES = "MoSPI · Health and education"


def division_url(month, code):
    return ("https://api.mospi.gov.in/api/cpi/getCPIData?base_year=2024"
            f"&year={month.year}&month_code={month.month}&state_code=28&division_code={code}&limit=10")


def food_url(month):
    return division_url(month, 1)


def division_rows(raw, month, code="01", division="Food and beverages"):
    # Read only the three division totals. Never total the individual products.
    data = json.loads(raw)
    if data["statusCode"] is not True or data["meta_data"]["page"] != 1:
        raise ValueError("Missing division index")
    rows = {}
    for r in data["data"]:
        if any(r[k] is not None for k in ("group","class","sub_class","item")):
            continue
        if (r["series"] != "Current" or r["base_year"] != "2024" or r["state"] != "Punjab"
                or r["division"] != division or r["code"] != code
                or r["year"] != str(month.year) or r["month"] != calendar.month_name[month.month]
                or r["imputation"] is not None or r["sector"] in rows):
            raise ValueError("Unexpected division index")
        rows[r["sector"]] = r
    if set(rows) != {"Combined","Rural","Urban"}:
        raise ValueError("Missing sector")
    return rows


def services_card(general, get, known, today):
    """One statistical origin. Reconcile each annual rate with both underlying indices."""
    month = date.fromisoformat(general["period"]+"-01")
    earlier = month.replace(year=month.year-1)
    requests = [(m, code, name) for code, name in ((6, "Health"), (10, "Education services"))
                for m in (month, earlier)]
    urls = [division_url(m, code) for m, code, _ in requests]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = [division_rows(raw, m, f"{code:02}", name)
                for raw, (m, code, name) in zip(pool.map(get, urls), requests)]
    rates = [annual_rate(rows[i][sector], rows[i+1][sector])
             for i in (0, 2) for sector in ("Combined", "Rural", "Urban")]
    if general["period"] == "2026-11" and rates != list(map(Decimal, ("2.51","2.01","3.22","4.04","2.50","5.38"))):
        raise ValueError("Revised November service indices")
    health, rural_h, urban_h, education, rural_e, urban_e = rates
    evidence = json.dumps([[series[s]["index"] for s in ("Combined","Rural","Urban")] for series in rows])
    slug = "pb-services-"+general["period"]
    return dict(id=slug, period=general["period"], date=known.get(slug,today.isoformat()), observed=True,
                category="statistics", kind="official", related="services", evidence=sha256(evidence.encode()).hexdigest(),
                title=[f"Punjab health and education prices in {month:%B %Y}",
                       f"{MONTHS[month.month-1]} {month.year} ਵਿੱਚ ਪੰਜਾਬ ’ਚ ਸਿਹਤ ਅਤੇ ਸਿੱਖਿਆ ਦੀਆਂ ਕੀਮਤਾਂ"],
                summary=[f"Compared with a year earlier, Punjab’s education services price index changed by {education:.2f}% and its health index by {health:.2f}%. The education figures were {urban_e:.2f}% in urban areas and {rural_e:.2f}% in rural areas. For health, they were {urban_h:.2f}% and {rural_h:.2f}%. These are changes in consumer prices, not government spending.",
                         f"ਇੱਕ ਸਾਲ ਪਹਿਲਾਂ ਦੇ ਮੁਕਾਬਲੇ ਪੰਜਾਬ ਵਿੱਚ ਸਿੱਖਿਆ ਸੇਵਾਵਾਂ ਦੇ ਮੁੱਲ ਸੂਚਕ ਅੰਕ ਵਿੱਚ {education:.2f}% ਤੇ ਸਿਹਤ ਦੇ ਸੂਚਕ ਅੰਕ ਵਿੱਚ {health:.2f}% ਬਦਲਾਅ ਆਇਆ। ਸਿੱਖਿਆ ਲਈ ਸ਼ਹਿਰਾਂ ਵਿੱਚ ਇਹ ਦਰ {urban_e:.2f}% ਅਤੇ ਪਿੰਡਾਂ ਵਿੱਚ {rural_e:.2f}% ਸੀ। ਸਿਹਤ ਲਈ ਇਹ ਦਰਾਂ ਕ੍ਰਮਵਾਰ {urban_h:.2f}% ਤੇ {rural_h:.2f}% ਸਨ। ਇਹ ਅੰਕੜੇ ਖਪਤਕਾਰ ਕੀਮਤਾਂ ਦੇ ਹਨ, ਸਰਕਾਰੀ ਖ਼ਰਚੇ ਦੇ ਨਹੀਂ।"],
                sources=[dict(name=f"MoSPI · {name} {m.year}", url=url)
                         for url,(m,_,name) in zip(urls,requests)])


def food_card(general, get, known, today):
    month = date.fromisoformat(general["period"]+"-01")
    earlier = month.replace(year=month.year-1)
    current, prior = (division_rows(get(food_url(m)),m) for m in (month,earlier))
    all_pb, rural, urban = [annual_rate(current[s],prior[s]) for s in ("Combined","Rural","Urban")]
    if general["period"] == "2026-11" and (all_pb,rural,urban) != tuple(map(Decimal,("7.86","7.18","8.83"))):
        raise ValueError("Revised November series")
    slug = "pb-food-"+general["period"]
    en, pa = month.strftime("%B %Y"), f"{MONTHS[month.month-1]} {month.year}"
    evidence = json.dumps([[series[s]["index"] for s in ("Combined","Rural","Urban")] for series in (current,prior)])
    return dict(id=slug, date=known.get(slug,today.isoformat()), observed=True,
                category="economy", kind="official", period=general["period"], related="food",
                evidence=sha256(evidence.encode()).hexdigest(),
                title=[f"Punjab’s food and beverage inflation was {all_pb:.2f}% in {en}",
                       f"{pa} ਵਿੱਚ ਪੰਜਾਬ ’ਚ ਖਾਣ-ਪੀਣ ਦੀਆਂ ਚੀਜ਼ਾਂ ਦੀ ਮਹਿੰਗਾਈ ਦਰ {all_pb:.2f}% ਰਹੀ"],
                summary=[f"Compared with the same month a year earlier, the change was {rural:.2f}% in rural Punjab and {urban:.2f}% in towns and cities. These figures cover the food and beverages component of the consumer price index.",
                         f"ਇੱਕ ਸਾਲ ਪਹਿਲਾਂ ਦੇ ਇਸੇ ਮਹੀਨੇ ਦੇ ਮੁਕਾਬਲੇ ਪੇਂਡੂ ਪੰਜਾਬ ਵਿੱਚ ਕੀਮਤਾਂ ’ਚ {rural:.2f}% ਅਤੇ ਸ਼ਹਿਰਾਂ ਵਿੱਚ {urban:.2f}% ਬਦਲਾਅ ਆਇਆ। ਇਹ ਅੰਕੜੇ ਖਪਤਕਾਰ ਮੁੱਲ ਸੂਚਕ ਅੰਕ ਦੇ ਖਾਣ-ਪੀਣ ਵਾਲੇ ਹਿੱਸੇ ਦੇ ਹਨ।"],
                sources=[dict(name=f"MoSPI · {m.year}",url=food_url(m)) for m in (month,earlier)])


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
        return annual_rate(index[month,area,sector], index[month.replace(year=month.year-1),area,sector])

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
