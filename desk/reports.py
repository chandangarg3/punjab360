"""Rolling official statistics. Use only matched months on the same CPI base."""
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json

import prices

NAME = "MoSPI · Punjab price trend"


def trend(general, get, known, today):
    end = date.fromisoformat(general["period"]+"-01")
    months = [end]
    for _ in range(4):
        months.insert(0, prices.previous(months[0]))
    years = sorted({m.year-d for m in months for d in (0, 1)})
    url = ("https://api.mospi.gov.in/api/cpi/getCPIData?base_year=2024&year="
           + ",".join(map(str, years)) + "&month_code=" + ",".join(str(m.month) for m in months)
           + "&state_code=1,28&division_code=0&limit=100")
    raw = get(url)
    if prices.check(raw, today)[0] != end:
        raise ValueError("Different CPI periods")
    data = json.loads(raw)
    index = {(r["year"], r["month"], r["state"], r["sector"]): r for r in data["data"]}
    history, levels = [], []
    for month in months:
        values = []
        for area, sector in prices.SERIES:
            rows = [index[str(year), month.strftime("%B"), area, sector]
                    for year in (month.year, month.year-1)]
            values.append(prices.annual_rate(*rows))
            levels.extend(r["index"] for r in rows)
        history.append([month.strftime("%Y-%m"), *map(float, values)])
    if history[-1][1:] != general["rates"] or history[-2][1:] != general["prior"]:
        raise ValueError("Price bulletin and report disagree")
    first = Decimal(str(history[0][1]))
    pb, india, rural, urban = values
    start = months[0]
    slug = "pb-price-trend-"+general["period"]
    return dict(id=slug, period=general["period"], observed=True, date=known.get(slug,today.isoformat()),
                category="statistics", kind="official", related="price-trend", history=history,
                evidence=sha256(json.dumps(levels).encode()).hexdigest(),
                title=[f"Punjab’s inflation rate over five months to {end:%B %Y}",
                       f"{prices.MONTHS[end.month-1]} {end.year} ਤੱਕ ਪੰਜ ਮਹੀਨਿਆਂ ਦੌਰਾਨ ਪੰਜਾਬ ਦੀ ਮਹਿੰਗਾਈ ਦਰ"],
                summary=[f"Annual consumer inflation in Punjab went from {first:.2f}% in {start:%B %Y} to {pb:.2f}% in {end:%B %Y} ({pb-first:+.2f} percentage points). The latest rural rate was {rural:.2f}% and the urban rate {urban:.2f}%. Each month is compared with a year earlier.",
                         f"ਪੰਜਾਬ ਦੀ ਸਾਲਾਨਾ ਖਪਤਕਾਰ ਮਹਿੰਗਾਈ ਦਰ {prices.MONTHS[start.month-1]} {start.year} ਵਿੱਚ {first:.2f}% ਸੀ ਤੇ {prices.MONTHS[end.month-1]} {end.year} ਵਿੱਚ {pb:.2f}% ਰਹੀ। ਤਾਜ਼ਾ ਦਰ ਪਿੰਡਾਂ ਵਿੱਚ {rural:.2f}% ਤੇ ਸ਼ਹਿਰਾਂ ਵਿੱਚ {urban:.2f}% ਸੀ। ਹਰ ਮਹੀਨੇ ਦੀ ਤੁਲਨਾ ਪਿਛਲੇ ਸਾਲ ਦੇ ਉਸੇ ਮਹੀਨੇ ਨਾਲ ਹੈ।"],
                sources=[dict(name=NAME,url=url)])
