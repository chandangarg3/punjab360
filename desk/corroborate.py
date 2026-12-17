"""Small, closed bilingual fact grammar. No free-form feed text is published."""
from collections import defaultdict
from hashlib import sha256
import re
import unicodedata
from urllib.parse import urlsplit

from sources import ABP, TRIBUNE


PARTIES = {
    "AAP": ("ਆਮ ਆਦਮੀ ਪਾਰਟੀ",r"(?:ਆਮ ਆਦਮੀ ਪਾਰਟੀ|['‘’]ਆਪ['’])"),
    "Congress": ("ਕਾਂਗਰਸ",r"ਕਾਂਗਰਸ"),
    "BJP": ("ਭਾਜਪਾ",r"(?:ਭਾਜਪਾ|ਬੀਜੇਪੀ)"),
    "SAD": ("ਸ਼੍ਰੋਮਣੀ ਅਕਾਲੀ ਦਲ",r"(?:ਸ਼੍ਰੋਮਣੀ )?ਅਕਾਲੀ ਦਲ"),
    "BSP": ("ਬਸਪਾ",r"ਬਸਪਾ"),
}
PLACES = dict(zip(
    "Amritsar Ludhiana Patiala Jalandhar Bathinda Sangrur Mohali Hoshiarpur Moga Barnala Faridkot Gurdaspur Pathankot Fazilka Ferozepur Mansa Malerkotla Rupnagar Kapurthala".split(),
    "ਅੰਮ੍ਰਿਤਸਰ ਲੁਧਿਆਣਾ ਪਟਿਆਲਾ ਜਲੰਧਰ ਬਠਿੰਡਾ ਸੰਗਰੂਰ ਮੋਹਾਲੀ ਹੁਸ਼ਿਆਰਪੁਰ ਮੋਗਾ ਬਰਨਾਲਾ ਫ਼ਰੀਦਕੋਟ ਗੁਰਦਾਸਪੁਰ ਪਠਾਨਕੋਟ ਫ਼ਾਜ਼ਿਲਕਾ ਫ਼ਿਰੋਜ਼ਪੁਰ ਮਾਨਸਾ ਮਾਲੇਰਕੋਟਲਾ ਰੂਪਨਗਰ ਕਪੂਰਥਲਾ".split()))
PLACES.update({"Tarn Taran":"ਤਰਨ ਤਾਰਨ","Fatehgarh Sahib":"ਫ਼ਤਹਿਗੜ੍ਹ ਸਾਹਿਬ",
               "Sri Muktsar Sahib":"ਸ੍ਰੀ ਮੁਕਤਸਰ ਸਾਹਿਬ","Nawanshahr":"ਨਵਾਂਸ਼ਹਿਰ"})
# Reviewed spellings only. A name in this dictionary does not establish an event.
NAMES = {"Ashwani Pappu":"ਅਸ਼ਵਨੀ ਪੱਪੂ"}
HOLD = re.compile(
    r"\?|(?:\b(?:not|never|may|might|likely|could|will|would|expected|plans?|proposed|denies|denied|"
    r"false|fake|dispute\w*|withdraw\w*|withdrawn|cancel\w*|protest\w*|speculation|clash\w*|"
    r"reportedly|denial|retract\w*|clarif\w*|correct\w*|revised|rumour\w*|replaced|"
    r"polling|survey|result\w*|turnout|nomination\w*|FIR|crime|threat\w*|killed|shooting|"
    r"MLA|MP|if|never|didn.t|won.t|denies|reportedly|supposedly|allegedly|rumor\w*|falsehood|"
    r"PTI|ANI|IANS|Reuters|press release|agencies)\b)|ਨਹੀਂ|ਦਾਅਵਾ|ਹੋ ਸਕ|ਸੰਭਾਵਨਾ|ਖੰਡਨ|ਰੱਦ|"
    r"ਕਰੇਗ|ਹੋਵੇਗ|ਝੂਠ|ਸੁਧਾਰ|ਸੋਧ|ਵਿਰੋਧ|ਵਾਪਸ|ਧਮਕੀ|ਖਤਰਾ|ਨਤੀਜ|ਨਾਮਜ਼ਦ|ਸਰਵੇ|ਸ਼ੱਕ|ਅਟਕਲ|ਵਿਧਾਇਕ|ਸੰਸਦ ਮੈਂਬਰ",re.I)


def normal(text):
    return unicodedata.normalize("NFC",text).translate(str.maketrans("੦੧੨੩੪੫੬੭੮੯","0123456789"))


def text(row):
    return normal(row["title"]+" "+row["description"])


def contested(row,risk):
    return (risk.search(text(row)) or HOLD.search(text(row)) or
            re.search(r"\b(?:PTI|ANI|IANS|Reuters|correction|retracted|denied|clarification)\b|ਸੋਧ|ਖੰਡਨ|ਏਜੰਸੀ",
                      row.get("context",""),re.I))


def attributed(row):
    author = normal(row["author"])
    return (2 <= len(author.split()) <= 5 and len(author)<80
            and re.fullmatch(r"[A-Za-z. \u0a00-\u0a7f]+",author)
            and not re.search("bureau|desk|team|staff|news|agency|ਬਿਊਰੋ|ਡੈਸਕ|ਟੀਮ",author,re.I)
            and not HOLD.search(author))


def facts(row):
    """Return (event key, comparable fields). Each outlet must assert the action."""
    en = row["publisher"] == TRIBUNE
    title, body, lead = normal(row["title"]),text(row), normal(row["description"])
    parties = [p for p,(_,pa) in PARTIES.items()
               if re.search(r"\b"+p+r"\b" if en else pa,title)]
    places = [p for p,v in PLACES.items() if (p if en else normal(v)) in title]
    when = row["date"]
    if (re.search(r"\bPunjab (?:Cabinet|Council of Ministers) (?:met|meets) in Chandigarh\b",title,re.I)
            if en else re.search(r"ਪੰਜਾਬ (?:ਕੈਬਨਿਟ|ਮੰਤਰੀ ਮੰਡਲ) ਦੀ (?:ਚੰਡੀਗੜ੍ਹ (?:ਵਿੱਚ|’ਚ) ਮੀਟਿੰਗ|ਮੀਟਿੰਗ ਚੰਡੀਗੜ੍ਹ (?:ਵਿੱਚ|’ਚ)) ਹੋਈ",title)):
        if re.search(r"Punjab (?:Cabinet|Council of Ministers)" if en else "ਪੰਜਾਬ (?:ਕੈਬਨਿਟ|ਮੰਤਰੀ ਮੰਡਲ)",lead,re.I):
            yield ("cabinet",when,"Punjab Cabinet"),("Chandigarh",)
    if len(places)==1 and len(parties)==2:
        place=places[0]
        for person,local in NAMES.items():
            if (person if en else normal(local)) not in body:
                continue
            if not en:
                # Disambiguate the individual across scripts using the publisher's own slug.
                tokens = urlsplit(row["url"]).path.lower().split("-")
                if not all(n.lower() in tokens for n in person.split()):
                    continue
            for dest in parties:
                source = next(p for p in parties if p!=dest)
                if en:
                    match = (re.search(r"\b"+person+r" joins "+dest+r"\b",title)
                             and re.search(r"\b"+source+r"\b",row["description"])
                             and re.search(r"\bjoined (?:the )?(?:"+dest+"|"+{
                                 "AAP":"Aam Aadmi Party","BJP":"Bharatiya Janata Party","SAD":"Shiromani Akali Dal",
                                 "BSP":"Bahujan Samaj Party","Congress":"Congress party"}[dest]+r")\b",row["description"]))
                else:
                    match = (re.search(PARTIES[source][1]+r"(?:ੀ)?[^।]{0,60}(?:ਛੱਡਿਆ|ਅਲਵਿਦਾ)",body)
                             and re.search(PARTIES[dest][1]+r" (?:ਵਿੱਚ|’ਚ|'ਚ) ਸ਼ਾਮਲ ਹੋ",title)
                             and PARTIES[dest][0] in row["description"])
                if match:
                    yield ("move",when,person),(place,source,dest)
    if len(parties)!=1:
        return
    party = parties[0]
    if not re.search(r"\b"+party+r"\b" if en else PARTIES[party][1],lead):
        return
    if len(places)==1 and re.search(r"2027",body) and re.search(
            r"Punjab (?:Assembly )?(?:polls|elections)" if en else r"ਪੰਜਾਬ (?:ਵਿਧਾਨ ਸਭਾ )?ਚੋਣ",body,re.I):
        rally = (party+r" (?:holds|organises|stages) (?:a )?(?:campaign |election )?rally in "+places[0]+r"\b"
                 if en else PARTIES[party][1]+r" ਨੇ "+PLACES[places[0]]+r" (?:ਵਿੱਚ|’ਚ|'ਚ) (?:ਚੋਣ )?ਰੈਲੀ ਕੀਤੀ")
        if re.search(rally,title) and (places[0] if en else normal(PLACES[places[0]])) in lead:
            yield ("rally",when,party),(places[0],)
    if not (re.search(r"2027",body) and re.search(
            r"Punjab Assembly (?:polls|elections)" if en else r"ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਚੋਣ",body,re.I)):
        return
    # Require a single list size and the list release itself, never a cumulative total.
    pat = (party+r" (?:releases|issues|announces) (?:a |its )?(?:first |second |third |fourth )?list of (\d{1,3}) candidates\b"
           if en else PARTIES[party][1]+r" ਨੇ (\d{1,3}) ਉਮੀਦਵਾਰਾਂ ਦੀ (?:ਪਹਿਲੀ |ਦੂਜੀ |ਤੀਜੀ |ਚੌਥੀ )?ਸੂਚੀ ਜਾਰੀ ਕੀਤੀ")
    m = re.search(pat,title)
    if m and 0<int(m[1])<=117 and re.findall(r"\b\d+\b",title.replace("2027",""))==[m[1]]:
        counts = re.findall(r"\b(\d{1,3}) (?:candidates|ਉਮੀਦਵਾਰ)",lead)
        sequence = next((i for i,s in enumerate(["first|ਪਹਿਲੀ","second|ਦੂਜੀ","third|ਤੀਜੀ","fourth|ਚੌਥੀ"],1)
                         if re.search(s,title,re.I)),0)
        if counts==[m[1]]:
            yield ("list",when,party),(int(m[1]),sequence)


def copy(key, fields):
    action,_,subject=key
    if action=="cabinet":
        return ("politics",["Punjab Cabinet meets in Chandigarh","ਪੰਜਾਬ ਕੈਬਨਿਟ ਦੀ ਚੰਡੀਗੜ੍ਹ ਵਿੱਚ ਮੀਟਿੰਗ ਹੋਈ"],
                ["The Tribune and ABP Sanjha reported the meeting. Details of any new spending require a separate sanction or budget record.",
                 "ਦਿ ਟ੍ਰਿਬਿਊਨ ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਨੇ ਮੀਟਿੰਗ ਦੀ ਜਾਣਕਾਰੀ ਦਿੱਤੀ। ਨਵੇਂ ਖ਼ਰਚੇ ਦੀ ਪੁਸ਼ਟੀ ਲਈ ਵੱਖਰੀ ਮਨਜ਼ੂਰੀ ਜਾਂ ਬਜਟ ਰਿਕਾਰਡ ਦੀ ਲੋੜ ਹੈ।"])
    if action=="move":
        place,src,dest = fields
        return ("politics",[f"{place} · {subject} joins {dest}",f"{PLACES[place]} · {NAMES[subject]} {PARTIES[dest][0]} ਵਿੱਚ ਸ਼ਾਮਲ"],
                [f"The Tribune and ABP Sanjha report that {subject} moved from {src} to {dest}. A change of party does not establish a candidacy for the Punjab Assembly.",
                 f"ਦਿ ਟ੍ਰਿਬਿਊਨ ਅਤੇ ਏਬੀਪੀ ਸਾਂਝਾ ਮੁਤਾਬਕ {NAMES[subject]} {PARTIES[src][0]} ਛੱਡ ਕੇ {PARTIES[dest][0]} ਵਿੱਚ ਸ਼ਾਮਲ ਹੋਏ ਹਨ। ਪਾਰਟੀ ਬਦਲਣ ਨਾਲ ਵਿਧਾਨ ਸਭਾ ਚੋਣ ਲਈ ਉਮੀਦਵਾਰੀ ਦੀ ਪੁਸ਼ਟੀ ਨਹੀਂ ਹੁੰਦੀ।"])
    pa=PARTIES[subject][0]
    if action=="list":
        n=fields[0]
        return ("elections",[f"{subject} names {n} in Punjab Assembly candidate list",f"{pa} ਨੇ ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਲਈ {n} ਉਮੀਦਵਾਰਾਂ ਦੀ ਸੂਚੀ ਜਾਰੀ ਕੀਤੀ"],
                ["Both reports refer to the same party list for 2027. The figure covers this release only. Formal nomination and scrutiny are separate steps.",
                 "ਦੋਵੇਂ ਰਿਪੋਰਟਾਂ 2027 ਲਈ ਪਾਰਟੀ ਦੀ ਇੱਕੋ ਸੂਚੀ ਬਾਰੇ ਹਨ। ਇਹ ਗਿਣਤੀ ਸਿਰਫ਼ ਇਸ ਸੂਚੀ ਦੀ ਹੈ। ਨਾਮਜ਼ਦਗੀ ਅਤੇ ਕਾਗਜ਼ਾਂ ਦੀ ਪੜਤਾਲ ਵੱਖਰੇ ਪੜਾਅ ਹਨ।"])
    place=fields[0]
    return ("elections",[f"{subject} holds a campaign rally in {place}",f"{pa} ਨੇ {PLACES[place]} ਵਿੱਚ ਚੋਣ ਰੈਲੀ ਕੀਤੀ"],
            ["Both outlets covered the rally ahead of the 2027 Punjab Assembly elections. Rally attendance cannot measure constituency-wide voter support.",
             "ਦੋਵਾਂ ਅਖ਼ਬਾਰੀ ਸਰੋਤਾਂ ਨੇ 2027 ਦੀਆਂ ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਚੋਣਾਂ ਤੋਂ ਪਹਿਲਾਂ ਹੋਈ ਰੈਲੀ ਬਾਰੇ ਜਾਣਕਾਰੀ ਦਿੱਤੀ। ਰੈਲੀ ਦੀ ਹਾਜ਼ਰੀ ਤੋਂ ਪੂਰੇ ਹਲਕੇ ਦੇ ਵੋਟਰਾਂ ਦਾ ਰੁਝਾਨ ਨਹੀਂ ਮਾਪਿਆ ਜਾ ਸਕਦਾ।"])


def briefs(pool,risk):
    grouped=defaultdict(list)
    for row in pool:
        for key,values in facts(row):
            grouped[key].append((row,values))
    for key,rows in grouped.items():
        _,when,subject=key
        if {row["publisher"] for row,_ in rows}!={TRIBUNE,ABP} or len({v for _,v in rows})!=1:
            continue
        terms=(subject,normal(NAMES.get(subject,PARTIES.get(subject,("ਪੰਜਾਬ ਕੈਬਨਿਟ",))[0])))
        cues={"list":"list|ਉਮੀਦਵਾਰ|ਸੂਚੀ","rally":"rally|ਰੈਲੀ","move":".","cabinet":"cabinet|ਕੈਬਨਿਟ"}
        related=[r for r in pool if any(t in text(r) for t in terms)
                 and re.search(cues[key[0]],text(r),re.I)]
        if key[0]=="list" and any(re.search(r"\b\d{1,3}\b",normal(r["title"])) and
                                   not any(k==key for k,_ in facts(r)) for r in related):
            continue
        if any(contested(r,risk) for r in related):
            continue
        pair = [next(r for r,_ in rows if r["publisher"]==p) for p in (TRIBUNE,ABP)]
        if (not all(attributed(r) and r["description"] for r in pair) or len({r["author"].casefold() for r in pair})!=2
                or len({r["description"].casefold() for r in pair})!=2
                or len({urlsplit(r["url"]).hostname for r in pair})!=2):
            continue
        category,title,summary=copy(key,rows[0][1])
        slug=sha256("|".join(key).encode()).hexdigest()[:20]
        yield dict(id="paired-"+slug,category=category,date=when,kind="approved",
                   verification="paired-reports",title=title,summary=summary,
                   sources=[dict(name=r["publisher"],url=r["url"]) for r in pair])
