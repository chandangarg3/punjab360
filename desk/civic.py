"""Punjab election offices. Public administrative facts only, never personal records."""
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from html import unescape
import re
from urllib.parse import urlsplit

RUP = "Rupnagar district"
FAZ = "Fazilka election office"
GUR = "Gurdaspur election office"
DISTRICTS = {
    RUP: "https://rupnagar.nic.in/category/press-release/",
    FAZ: "https://fazilka.nic.in/vidhan-sabha-election-2027/",
    GUR: "https://gurdaspur.nic.in/vidhan-sabha-elections-2027/",
}
CITIES = {"Tribune · "+city: "https://publish.tribuneindia.com/city/"+city.lower()+"/feed/"
          for city in ("Amritsar","Chandigarh","Jalandhar","Ludhiana")}
LOCAL = re.compile(r"\b(?:Punjab|Ludhiana|Jalandhar|Amritsar|Mohali|Kharar|SAS Nagar|Zirakpur|Rupnagar)\b",re.I)
STOP = re.compile(r"correcti|cancel|dispute|alleg|postpon|rumou?r|controvers|withdraw|ਮੁਲਤਵੀ|ਗ਼ਲਤ|ਗਲਤ|ਰੱਦ|ਸੋਧ|ਖੰਡਨ|ਸ਼ਿਕਾਇਤ|ਇਲਜ਼ਾਮ|ਵਿਵਾਦ|ਨਾਮਜ਼ਦ|ਗ੍ਰਿਫ਼ਤਾਰ|ਵਿਰੋਧ",re.I)


def plain(s):
    safe = re.sub(r"(?is)<!--.*?-->|<(script|style)\b[^>]*>.*?</\1>", " ", s)
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", safe)).split())


def entries(raw, today):
    s = raw.decode("utf8")
    if "Rupnagar" not in s or 'class="pressRelease-content"' not in s:
        raise ValueError("District publication listing changed")
    for block in s.split('class="pressRelease-content"')[1:41]:
        header = re.search(r"<h2\b[^>]*>(.*?)</h2>",block,re.S)
        stamp = re.search(r"Published on:</strong>\s*(\d{2}/\d{2}/\d{4})",block)
        link = re.search(r'href="(https://rupnagar\.nic\.in/[a-z0-9-]{6,240}/)"',block[:3000])
        if not (stamp and link and header):
            continue
        day = datetime.strptime(stamp[1],"%d/%m/%Y").date()
        headline = plain(header[1])
        if 0 <= (today-day).days <= 14 and re.search(r"\b(elections?|voters?|assembly|EVMs?|SVEEP)\b",headline,re.I):
            yield day,headline,link[1]


def event(day, headline, url, get):
    if urlsplit(url).hostname != "rupnagar.nic.in" or not url.startswith("https://rupnagar.nic.in/"):
        raise ValueError("Unexpected district link")
    page = plain(get(url).decode("utf8"))
    stamp = re.search(r"Publish Date\s*:\s*(\d\d/\d\d/\d{4})",page)
    if not stamp or stamp[1]!=day.strftime("%d/%m/%Y") or headline not in page[:stamp.start()]:
        raise ValueError("Election record changed")
    body = page[stamp.end():].split("Useful Links")[0].strip()
    if "ਰੂਪਨਗਰ" not in body[:110] or STOP.search(headline+" "+body):
        return None
    title = headline.lower()
    if ("sveep" in title and "mobile van" in title and "mock votes" in title
            and "chamkaur sahib" in title and "evm" in title and "ਚਮਕੌਰ ਸਾਹਿਬ" in body
            and "ਸਵੀਪ" in body and "ਮੌਕ ਵੋਟ" in body and "ਮੋਬਾਈਲ ਵੈਨ" in body):
        nums = {"one":"ਇੱਕ","two":"ਦੋ","three":"ਤਿੰਨ","four":"ਚਾਰ","five":"ਪੰਜ",
                "six":"ਛੇ","seven":"ਸੱਤ","eight":"ਅੱਠ","nine":"ਨੌਂ","ten":"ਦਸ"}
        matches = re.findall(r"\b([a-z]+|\d+) villages?\b",title)
        if len(matches)!=1:
            return None
        n = list(nums).index(matches[0])+1 if matches[0] in nums else int(matches[0]) if matches[0].isdigit() else 0
        counts = set(re.findall(r"(\S+) ਪਿੰਡਾਂ",body[:360])) - {"ਵੱਖ-ਵੱਖ"}
        listed = re.search(r"ਹਲਕੇ ਦੇ ਪਿੰਡ (.{3,350}?) ਦੇ ਵੱਖ-ਵੱਖ ਪੋਲਿੰਗ ਬੂਥਾਂ",body)
        villages = re.split(r",\s*| ਅਤੇ ",listed[1]) if listed else []
        if (1<=n<=10 and len(set(villages))==len(villages)==n and all(villages)
                and counts and counts <= {str(n),list(nums.values())[n-1]}):
            return ("van",n)
    if ("evm awareness exhibition" in title and "inspected" in title and "sewa kendra" in title
            and "rupnagar" in title and all(t in body for t in ("ਈਵੀਐਮ","ਸੇਵਾ ਕੇਂਦਰ","ਪ੍ਰਦਰਸ਼ਨੀ","ਨਿਰੀਖਣ"))):
        return ("exhibit",0)
    if ("training" in title and "master trainers" in title and "sector officers" in title and "2027" in title
            and "2027" in body and "ਸਿਖਲਾਈ" in body and "ਸੈਕਟਰ" in body and "ਮਾਸਟਰ" in body):
        return ("training",0)
    return None


def staffing(raw, source):
    # These are separate administrations. Neither page certifies appointments or a poll date.
    s = plain(raw.decode("utf8"))
    if not re.search(r"vidhan sabha elections?[\s-]+2027",s,re.I):
        return False
    if source == FAZ:
        return "Fazilka" in s and "Enter Polling Staff Data" in s and "nextgendise.punjab.gov.in" in s
    return source == GUR and "Gurdaspur" in s and "Data entry of Polling Personnel in NextGen DISE" in s


def reports(raw, today, get, review, health, disputed, entry):
    offices = set()
    for source in (FAZ,GUR):
        try:
            ok = source in raw and staffing(raw[source],source)
        except UnicodeError:
            ok = False
        health.append(dict(name=source,ok=ok))
        if ok:
            offices.add(source)
    verified = {}
    healthy = True
    try:
        rows = list(entries(raw[RUP],today))
    except Exception:
        health.append(dict(name=RUP,ok=False))
        return
    def read(row):
        try:
            return True,event(*row,get)
        except Exception:
            return False,None
    with ThreadPoolExecutor(max_workers=2) as readers:
        results = list(readers.map(read,rows[:6]))
    for (day,title,url),(checked,fields) in zip(rows,results):
        healthy = healthy and checked
        if fields:
            tag,n = fields
            verified.setdefault(tag,[]).append((day,url,n))
        else:
            review.append(entry(RUP,"elections",day.isoformat(),"Check district election notice",url))
            if disputed is not None and checked:
                disputed.add(url)
    health.append(dict(name=RUP,ok=healthy))
    # Require two separate dated records. Attribute each claim to its actual origin.
    for day,url,n in verified.get("van",[]):
        supporting = [x for x in verified.get("exhibit",[]) if 0 <= (day-x[0]).days<=7 and x[1]!=url]
        if not supporting or (today-day).days>7 or sum(d==day for d,_,_ in verified["van"])!=1:
            continue
        other = max(supporting)
        yield make("demo",day,[url,other[1]],
                   [f"Mock voting in {n} Chamkaur Sahib villages",f"ਚਮਕੌਰ ਸਾਹਿਬ ਦੇ {n} ਪਿੰਡਾਂ ਵਿੱਚ ਵੋਟ ਪਾਉਣ ਦਾ ਅਭਿਆਸ"],
                   [f"Rupnagar district reports that new voters tried voting machines during a mobile demonstration across {n} villages. A separate district notice records an inspection of an EVM exhibition at the Sewa Kendra. These outreach records give no measure of turnout.",
                    f"ਰੂਪਨਗਰ ਪ੍ਰਸ਼ਾਸਨ ਮੁਤਾਬਕ ਮੋਬਾਈਲ ਵੈਨ ਦੇ ਦੌਰੇ ਦੌਰਾਨ {n} ਪਿੰਡਾਂ ਵਿੱਚ ਨਵੇਂ ਵੋਟਰਾਂ ਨੇ ਮਸ਼ੀਨਾਂ ਰਾਹੀਂ ਵੋਟ ਪਾਉਣ ਦਾ ਅਭਿਆਸ ਕੀਤਾ। ਜ਼ਿਲ੍ਹੇ ਦੇ ਇਕ ਹੋਰ ਬਿਆਨ ਵਿੱਚ ਸੇਵਾ ਕੇਂਦਰ ’ਚ ਲੱਗੀ ਪ੍ਰਦਰਸ਼ਨੀ ਦੇ ਨਿਰੀਖਣ ਦਾ ਜ਼ਿਕਰ ਹੈ। ਇਸ ਤੋਂ ਮਤਦਾਨ ਦੀ ਦਰ ਦਾ ਅੰਦਾਜ਼ਾ ਨਹੀਂ ਲਾਇਆ ਜਾ ਸਕਦਾ।"])
    if offices == {FAZ,GUR} and verified.get("training"):
        day,url,_ = max(verified["training"])
        yield make("staff",day,[url,DISTRICTS[FAZ],DISTRICTS[GUR]],
                   ["How three districts are preparing for the 2027 Assembly election",
                    "2027 ਦੀਆਂ ਵਿਧਾਨ ਸਭਾ ਚੋਣਾਂ ਲਈ ਤਿੰਨ ਜ਼ਿਲ੍ਹਿਆਂ ਵਿੱਚ ਕੀ ਤਿਆਰੀ ਹੋ ਰਹੀ ਹੈ?"],
                   ["Rupnagar reported training for master trainers and sector officers. Fazilka and Gurdaspur separately list NextGen DISE for recording polling staff details. These are administrative preparations. The records establish neither final staff assignments nor a voting date.",
                    "ਰੂਪਨਗਰ ਨੇ ਮਾਸਟਰ ਟਰੇਨਰਾਂ ਤੇ ਸੈਕਟਰ ਅਫ਼ਸਰਾਂ ਦੀ ਸਿਖਲਾਈ ਬਾਰੇ ਜਾਣਕਾਰੀ ਦਿੱਤੀ। ਫ਼ਾਜ਼ਿਲਕਾ ਅਤੇ ਗੁਰਦਾਸਪੁਰ ਦੇ ਚੋਣ ਦਫ਼ਤਰਾਂ ਨੇ ਪੋਲਿੰਗ ਅਮਲੇ ਦੇ ਵੇਰਵੇ ਦਰਜ ਕਰਨ ਲਈ ਨੈਕਸਟਜੈਨ ਡਾਈਸ ਦਾ ਜ਼ਿਕਰ ਕੀਤਾ ਹੈ। ਇਨ੍ਹਾਂ ਤਿਆਰੀਆਂ ਤੋਂ ਅੰਤਿਮ ਡਿਊਟੀਆਂ ਜਾਂ ਵੋਟਾਂ ਦੀ ਤਾਰੀਖ਼ ਤੈਅ ਨਹੀਂ ਹੁੰਦੀ।"])


def make(tag,day,urls,title,summary):
    names = [RUP,FAZ,GUR] if tag=="staff" else [RUP+" · SVEEP",RUP+" · EVM"]
    return dict(id=f"district-{tag}-{day}",kind="official",related="preparation",date=day.isoformat(),
                title=title,summary=summary,category="elections",
                sources=[dict(name=a,url=b) for a,b in zip(names,urls)])
