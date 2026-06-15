# url_helpers.py
import hashlib
import re
from urllib.parse import urlparse
from patterns import _TRACKING_PARAMS, _RE_DOWNLOAD_URL, _RE_SKIP_EXT

# URL helpers
def clean_url(url: str) -> str:
    """normalizes a URL so duplicates are easier to detect """
    p = urlparse(url)
    # normalises lowercase scheme+host, drop default ports and strip trailing slash
    scheme = p.scheme.lower()
    netloc = p.netloc.lower()
    # strip default ports
    netloc = re.sub(r':80$', '', netloc) if scheme == 'http'  else netloc
    netloc = re.sub(r':443$', '', netloc) if scheme == 'https' else netloc
    path   = p.path.rstrip('/') or '/'
    # collapse duplicate slashes
    path   = re.sub(r'/+', '/', path)
    # drop tracking query params
    query  = _strip_tracking_params(p.query)
    rebuilt = p._replace(scheme=scheme, netloc=netloc, path=path, query=query, fragment='').geturl()
    return rebuilt

def _strip_tracking_params(query: str) -> str:
    """removes common tracking parameters from a query string """
    if not query:
        return ''
    parts = [p for p in query.split('&')
             if p.split('=')[0].lower() not in _TRACKING_PARAMS]
    return '&'.join(parts)

def url_fingerprint(url: str) -> str:
    """ creates a fingerprint for a cleaned URL to help with deduplication """
    return hashlib.sha256(clean_url(url).encode()).hexdigest()

def same_origin(base: str, target: str) -> bool:
    """checks if the target URL belongs to the same site as the base URL """
    base_host   = urlparse(base).netloc.lower().lstrip("www.")
    target_host = urlparse(target).netloc.lower().lstrip("www.")
    return target_host == base_host or target_host.endswith("." + base_host)

def url_to_filename(url: str) -> str:
    """turns a URL into a safe-ish text filename with a short hash to prevent collisions """
    p = urlparse(url)
    slug = re.sub(r"[^\w\-]", "_", p.netloc + p.path)[:80]
    slug = re.sub(r"_+", "_", slug).strip("_")
    digest = hashlib.sha256(url.encode()).hexdigest()[:10]
    return f"{slug}__{digest}.txt"  #return the filename with unique id

def is_crawlable_url(url: str) -> bool:
    """Returns True if the URL appears to be a crawlable HTML page.
    Checks that the scheme is http/https, the URL does not contain blocked
    path patterns (/download/, /export/, /api/, /feed/, /rss/), and the URL
    does not point to a non-HTML file extension."""
    p = urlparse(url)
    if p.scheme not in ("http", "https"):
        return False
    if _RE_DOWNLOAD_URL.search(url):
        return False
    if _RE_SKIP_EXT.search(url):
        return False
    return True