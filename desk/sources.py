"""Small, fixed network boundary for the publication's public records desk."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


ASSEMBLY = "Punjab Legislative Assembly"
RBI = "Reserve Bank of India"
TRIBUNE = "The Tribune Punjab"
ABP = "ABP Sanjha"
DAILY = "ECB reference rates"
HISTORY = "ECB historical rates"
SOURCES = {
    ASSEMBLY: "https://pvs.neva.gov.in/",
    RBI: "https://www.rbi.org.in/pressreleases_rss.xml",
    TRIBUNE: "https://publish.tribuneindia.com/state/punjab/feed/",
    ABP: "https://punjabi.abplive.com/district/feed",
    DAILY: "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml",
    HISTORY: "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml",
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


def collect():
    results = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {name: pool.submit(fetch, url) for name, url in SOURCES.items()}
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
