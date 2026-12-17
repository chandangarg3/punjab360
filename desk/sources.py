"""Small, fixed network boundary for the publication's public records desk."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


ASSEMBLY = "Punjab Legislative Assembly"
RBI = "Reserve Bank of India"
TRIBUNE = "The Tribune Punjab"
ABP = "ABP Sanjha"
ABP_STATE = "ABP Sanjha · Punjab"
MOSPI = "MoSPI · CPI"
UKVI = "UK Visas and Immigration"
IRCC = "Immigration, Refugees and Citizenship Canada"
GV = "Global Voices India"
DIALOGUE = "Dialogue Earth"
SOURCES = {
    ASSEMBLY: "https://pvs.neva.gov.in/",
    RBI: "https://www.rbi.org.in/pressreleases_rss.xml",
    TRIBUNE: "https://publish.tribuneindia.com/state/punjab/feed/",
    ABP: "https://punjabi.abplive.com/district/feed",
    ABP_STATE: "https://punjabi.abplive.com/punjab/feed",
    GV: "https://globalvoices.org/-/world/south-asia/india/feed/",
    DIALOGUE: "https://dialogue.earth/en/feed/",
    UKVI: "https://www.gov.uk/search/news-and-communications.atom?organisations%5B%5D=uk-visas-and-immigration",
    IRCC: ("https://api.io.canada.ca/io-server/gc/news/en/v2?dept=departmentofcitizenshipandimmigration"
           "&sort=publishedDate&orderBy=desc&publishedDate%3E=2021-07-23&pick=50&format=atom"
           "&atomtitle=Immigration,%20Refugees%20and%20Citizenship%20Canada"),
}


class SameHost(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        if dest.scheme != "https" or dest.netloc != urlsplit(req.full_url).netloc:
            raise ValueError("Unexpected redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit=2_000_000):
    req = Request(url, headers={"User-Agent": "The Punjab Index/1.0 (+https://the-punjab-index.cg1.workers.dev/en/about)"})
    with build_opener(SameHost()).open(req, timeout=12) as response:
        raw = response.read(limit + 1)
        if response.status != 200 or not raw or len(raw) > limit:
            raise ValueError("Unexpected response")
        return raw


def collect(extra=None, only=None):
    results = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {name: pool.submit(fetch, url) for name, url in (SOURCES | (extra or {})).items()
                   if only is None or name in only}
        for name, job in futures.items():
            try:
                results[name] = job.result()
                print(name, "bytes", len(results[name]))
            except Exception as error:
                print(name, type(error).__name__, getattr(error, "code", ""))
    return results


if __name__ == "__main__":
    if not collect():
        raise SystemExit("No reachable sources")
