"""Checked Assembly bulletins. Require the dated NeVA entry and the exact reviewed PDF."""
from datetime import date
from hashlib import sha256
from notices import PDF

POSTED = "2026-12-18"
BASE = "https://cms.neva.gov.in/NeVA/PB/FileStructures/Notices/"
DOCUMENTS = {
    "aug": ("Debate 5 August 2026", "6da9ee2a-f168-440c-83da-97a70f3fac58.pdf",
            "6557f95fe85d71ee9de894eb001d9a06c23abd5e0cf3031ff0adb48e21b98360"),
    "oct": ("Debate 22 October 2026", "cff2e8b3-d888-495e-8841-4e7dee39cd0a.pdf",
            "803d07152dfdfa78dcd275a640b1295c3547497963b18fd4c896ba84c3c6424b"),
}

RECORDS = (
    ("investment-2026-08-05", "economy",
     [("aug",149,"Assembly · EN"),("aug",145,"ਵਿਧਾਨ ਸਭਾ · ਪੰਜਾਬੀ")],
     ["What Punjab’s ₹1,83,837 crore investment figure measures",
      "ਪੰਜਾਬ ਵਿੱਚ ₹1,83,837 ਕਰੋੜ ਦੇ ਨਿਵੇਸ਼ ਦੇ ਅੰਕੜੇ ਦਾ ਕੀ ਮਤਲਬ ਹੈ?"],
     ["The Assembly’s report, posted on 18 December, includes a 5 August motion citing 9,899 investment proposals received between 16 March 2022 and 31 July 2026. Their proposed value was ₹1,83,837 crore. The motion estimated 6,16,436 potential jobs. It did not establish how much money was invested or how many people were hired.",
      "ਵਿਧਾਨ ਸਭਾ ਨੇ 5 ਅਗਸਤ ਦੀ ਰਿਪੋਰਟ 18 ਦਸੰਬਰ ਨੂੰ ਜਾਰੀ ਕੀਤੀ। ਇਸ ਵਿੱਚ ਦਰਜ ਮਤੇ ਅਨੁਸਾਰ 16 ਮਾਰਚ 2022 ਤੋਂ 31 ਜੁਲਾਈ 2026 ਤੱਕ ₹1,83,837 ਕਰੋੜ ਦੇ ਨਿਵੇਸ਼ ਦੇ 9,899 ਪ੍ਰਸਤਾਵ ਮਿਲੇ। ਮਤੇ ਵਿੱਚ 6,16,436 ਨੌਕਰੀਆਂ ਦੀ ਸੰਭਾਵਨਾ ਦੱਸੀ ਗਈ। ਅਸਲ ਵਿੱਚ ਕਿੰਨਾ ਨਿਵੇਸ਼ ਹੋਇਆ ਤੇ ਕਿੰਨੇ ਲੋਕਾਂ ਨੂੰ ਕੰਮ ਮਿਲਿਆ, ਇਸ ਦੀ ਪੁਸ਼ਟੀ ਮਤੇ ਤੋਂ ਨਹੀਂ ਹੁੰਦੀ।"]),
    ("questions-2026-10-22", "politics",
     [("oct",11,"22 Oct · Assembly"),("aug",148,"5 Aug · Assembly")],
     ["Punjab Assembly deferred questions during ten-minute October sitting",
      "ਅਕਤੂਬਰ ਦੀ ਦਸ ਮਿੰਟ ਦੀ ਬੈਠਕ ਵਿੱਚ ਵਿਧਾਨ ਸਭਾ ਨੇ ਸਵਾਲ ਮੁਲਤਵੀ ਕੀਤੇ"],
     ["Records posted on 18 December show that the Assembly deferred starred questions from 22 to 23 October after a ten-minute sitting. On 5 August, the House listed 20 starred questions. It recorded 17 answers, one separate answer under Rule 38 and two postponements.",
      "18 ਦਸੰਬਰ ਨੂੰ ਜਾਰੀ ਰਿਪੋਰਟਾਂ ਅਨੁਸਾਰ 22 ਅਕਤੂਬਰ ਨੂੰ ਸਦਨ ਦੀ ਬੈਠਕ ਦਸ ਮਿੰਟ ਚੱਲੀ। ਤਾਰਾ ਲੱਗੇ ਸਵਾਲ 23 ਅਕਤੂਬਰ ਤੱਕ ਮੁਲਤਵੀ ਹੋਏ। 5 ਅਗਸਤ ਨੂੰ ਤਾਰਾ ਲੱਗੇ 20 ਸਵਾਲਾਂ ਵਿੱਚੋਂ 17 ਦੇ ਜਵਾਬ ਦਿੱਤੇ ਗਏ, ਇੱਕ ਦਾ ਜਵਾਬ ਨਿਯਮ 38 ਤਹਿਤ ਦਿੱਤਾ ਗਿਆ ਅਤੇ ਦੋ ਮੁਲਤਵੀ ਹੋਏ।"]),
)


def checked(links, today, get, flag, documents=DOCUMENTS, records=RECORDS, posted=POSTED):
    if not 0 <= (today-date.fromisoformat(posted)).days <= 7:
        return
    verified = {}
    for code,(title,filename,digest) in documents.items():
        url = BASE+filename
        matches = [u for u,t,d in links if t==title and d==posted]
        if not matches:
            continue
        if set(matches)!={url} or not PDF.fullmatch(url):
            flag(url, True)
            continue
        try:
            data = get(url,8_000_000)
            if not (data.startswith(b"%PDF-") and b"%%EOF" in data[-2048:]):
                flag(url, False)
                continue
        except Exception:
            flag(url, False)
            continue
        if sha256(data).hexdigest()!=digest:
            flag(url, True)
            continue
        verified[code] = url
    for slug,topic,refs,title,summary in records:
        if all(code in verified for code,_,_ in refs):
            yield dict(id="bulletin-"+slug,category=topic,kind="official",related="assembly",
                       date=posted,title=title,summary=summary,evidence=documents[refs[0][0]][2],
                       sources=[dict(name=name,url=verified[code]+"#page="+str(page))
                                for code,page,name in refs])


def member_guide(links, today, get, flag):
    """The listing date is the publication date. The rates are from 2015."""
    documents = {"guide": ("Manual of Acts & Rules concerning Members",
                           "0f143ad9-3103-4252-9fe6-78a76380e70c.pdf",
                           "88af9c98b5ddadf5cce85f4f406ed9a2dd935b53632eafec6f8cfa258800fbbb")}
    records = [("member-pay-2026-12", "politics",
                [("guide", 12, "Assembly · p. 12"), ("guide", 78, "§ 2A"), ("guide", 80, "§ 3A")],
                ["Punjab Assembly manual sets out MLA pay and allowances",
                 "ਵਿਧਾਨ ਸਭਾ ਦੀ ਨਿਯਮਾਵਲੀ ਵਿੱਚ ਵਿਧਾਇਕਾਂ ਦੀ ਤਨਖ਼ਾਹ ਤੇ ਭੱਤਿਆਂ ਦਾ ਵੇਰਵਾ"],
                ["The manual posted by the Punjab Assembly on 21 December lists a monthly salary of ₹25,000 for MLAs and a separate ₹25,000 monthly allowance for constituency, secretarial and postal facilities. Both rates date to 15 May 2015. The manual does not announce a pay rise or show individual payments.",
                 "ਪੰਜਾਬ ਵਿਧਾਨ ਸਭਾ ਨੇ 21 ਦਸੰਬਰ ਨੂੰ ਨਿਯਮਾਵਲੀ ਜਾਰੀ ਕੀਤੀ। ਇਸ ਮੁਤਾਬਕ ਵਿਧਾਇਕਾਂ ਦੀ ਮਹੀਨਾਵਾਰ ਤਨਖ਼ਾਹ ₹25,000 ਹੈ। ਹਲਕੇ, ਸਕੱਤਰੇਤ ਅਤੇ ਡਾਕ ਦੀਆਂ ਸਹੂਲਤਾਂ ਲਈ ਵੱਖਰਾ ₹25,000 ਮਹੀਨਾਵਾਰ ਭੱਤਾ ਦਰਜ ਹੈ। ਦੋਵੇਂ ਦਰਾਂ 15 ਮਈ 2015 ਤੋਂ ਲਾਗੂ ਹਨ। ਨਿਯਮਾਵਲੀ ਵਿੱਚ ਕਿਸੇ ਨਵੇਂ ਵਾਧੇ ਦਾ ਐਲਾਨ ਜਾਂ ਵਿਅਕਤੀਗਤ ਭੁਗਤਾਨ ਦਾ ਵੇਰਵਾ ਨਹੀਂ ਹੈ।"])]
    yield from checked(links, today, get, flag, documents, records, "2026-12-21")
