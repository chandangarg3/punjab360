"""Reconcile the RBI summary and security-level allotments. Values in INR crore."""
from decimal import Decimal
from html import unescape
import re


def plain(value):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", value)).split())


def rows(html):
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html, re.I | re.S):
        yield [plain(cell) for cell in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.I | re.S)]


def amount(value):
    if not re.fullmatch(r"\d{1,6}(?:\.\d{1,4})?", value):
        raise ValueError("Unexpected amount")
    return Decimal(value)


def reconcile(summary, full, date):
    if not all("₹ Crore" in plain(x) for x in (summary, full)):
        raise ValueError("Missing units")
    if date.strftime("%B %d, %Y").replace(" 0", " ") not in plain(full).replace(" 0", " "):
        raise ValueError("Auction date mismatch")
    summary_rows = list(rows(summary))
    headers = [r for r in summary_rows if r[1:4] == ["State", "Amount to be raised (₹ Crore)", "Amount Accepted (₹ Crore)"]]
    if len(headers) != 1:
        raise ValueError("Unexpected summary columns")
    short = []
    active = False
    for r in summary_rows:
        if len(r) == 6:
            active = bool(re.fullmatch(r"Punjab\s*[*#]?", r[1], re.I))
            if active and short:
                raise ValueError("Repeated Punjab group")
        elif len(r) != 4:
            active = False
        if active:
            short.append((amount(r[-4]), amount("0" if r[-3] == "-" else r[-3])))
    detail = []
    for table in re.findall(r"<table\b[^>]*>(.*?)</table>", full, re.I | re.S):
        columns = list(rows(table))
        if not columns:
            continue
        for pos, name in enumerate(columns[0]):
            if not re.fullmatch(r"PUNJAB SGS \d{4}\s*[*#]?", name, re.I):
                continue
            values = []
            for label in ("Notified Amount", "Total Allotment Amount"):
                candidates = [r for r in columns if r and r[0] == label]
                if len(candidates) != 1 or len(candidates[0]) != len(columns[0]):
                    raise ValueError("Ambiguous detail columns")
                values.append(amount(candidates[0][pos]))
            detail.append(tuple(values))
    if not short or sorted(short) != sorted(detail) or any(a <= 0 or b > a for a,b in short):
        raise ValueError("Punjab amounts need review")
    return sum(a for a,b in short), sum(b for a,b in short)


def display(number):
    return format(number, ",f").rstrip("0").rstrip(".") if "." in str(number) else format(number, ",f")


def auction_card(day, values, urls):
    announced, accepted = map(display, values)
    return dict(id=f"sgs-{day}", date=str(day), kind="official", category="economy",
                related="borrowing", amounts=list(map(float, values)),
                title=[f"Punjab securities auction sees ₹{accepted} crore allotted",
                       f"ਪੰਜਾਬ ਦੀਆਂ ਸਰਕਾਰੀ ਪ੍ਰਤੀਭੂਤੀਆਂ ਦੀ ਨਿਲਾਮੀ ਵਿੱਚ ₹{accepted} ਕਰੋੜ ਦੀ ਅਲਾਟਮੈਂਟ"],
                summary=[f"Punjab notified ₹{announced} crore for auction. The RBI recorded allotments of ₹{accepted} crore. This measures borrowing through this sale. Repayments and other financing also affect the change in state debt.",
                         f"ਪੰਜਾਬ ਨੇ ₹{announced} ਕਰੋੜ ਦੀ ਨਿਲਾਮੀ ਦਾ ਐਲਾਨ ਕੀਤਾ ਸੀ। ਰਿਜ਼ਰਵ ਬੈਂਕ ਅਨੁਸਾਰ ₹{accepted} ਕਰੋੜ ਦੀ ਅਲਾਟਮੈਂਟ ਹੋਈ। ਸੂਬੇ ਦੇ ਕੁੱਲ ਕਰਜ਼ੇ ਵਿੱਚ ਬਦਲਾਅ ਉੱਤੇ ਪੁਰਾਣੇ ਕਰਜ਼ੇ ਦੀ ਅਦਾਇਗੀ ਅਤੇ ਹੋਰ ਉਧਾਰ ਦਾ ਵੀ ਅਸਰ ਪੈਂਦਾ ਹੈ।"],
                sources=[dict(name=label, url=url) for label,url in zip(("RBI · summary", "RBI · allotments"), urls)])
