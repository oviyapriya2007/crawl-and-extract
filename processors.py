#processors.py
import re
from urllib.parse import urljoin, urlparse

from patterns import (_RE_AUDIO, _RE_DATAHREF, _RE_DOWNLOAD_URL, _RE_HREF, _RE_IFRAME, _RE_IMG, _RE_JSON_PATH, _RE_LINK_TAG,
    _RE_PDF, _RE_SKIP_EXT,_RE_SPHINX_LINK, _RE_VIDEO, )
from url_helpers import clean_url, is_crawlable_url

def _extract_links_proc(html: str, base: str) -> list[str]:
    """finds crawlable links from a HTML page.
    This runs in a worker process so that it keeps the heavier regex work away from the async event loop.
    """
    #runs in a worker process
    candidates: set[str] = set()
    #1. normal <a href="...">
    for h in _RE_HREF.findall(html):
        candidates.add(h.strip())

    #2.data-href or data-url attributes
    for h in _RE_DATAHREF.findall(html):
        candidates.add(h.strip())

    #3. <link rel="..."> like sphinx next or prev or canonical
    for h in _RE_LINK_TAG.findall(html):
        candidates.add(h.strip())

    #4. sphinx JSON navigation : "link": "path/to/page.html"
    for h in _RE_SPHINX_LINK.findall(html):
        candidates.add(h.strip())

    #5. relative .html paths in JSON arrays or objects
    for h in _RE_JSON_PATH.findall(html):
        candidates.add(h.strip())

    #6. absolute URLs in that domain in any quoted context
    domain = urlparse(base).netloc
    re_abs = re.compile(r'["\'](https?://' + re.escape(domain) + r'/[^"\'<>\s]{2,})["\']')
    for h in re_abs.findall(html):
        candidates.add(h.strip())

    #drop URLs that are known download/exports before adding to queue
    candidates = {h for h in candidates if not _RE_DOWNLOAD_URL.search(h)}

    out = []
    for h in candidates:
        try:
            full = urljoin(base, h)
            p = urlparse(full)
            if (is_crawlable_url(full) and p.netloc
                   and "<" not in full and ">" not in full and " " not in full
                   and len(full) < 2000):
                out.append(clean_url(full))
        except Exception:
            pass
    return list(set(out))

def _detect_media_proc(html: str, base: str) -> dict:
    """finds multimedia URLs like images, videos, audio, iframes, and PDFs."""
    
    #runs in a worker process
    def abs_urls(pat):
        return list({urljoin(base, u) for u in pat.findall(html)})
    return { "images":  abs_urls(_RE_IMG), "videos":  abs_urls(_RE_VIDEO), "audio":   abs_urls(_RE_AUDIO),
        "iframes": abs_urls(_RE_IFRAME), "pdfs":    abs_urls(_RE_PDF),   }

def _trafilatura_proc(html: str, url: str) -> str | None:
    """extracts clean article text with trafilatura
    It first tries a cleaner extraction, then tries a more detailed fallback if the first text is too short or minimal  """
    
    #runs in a worker process
    try:
        import trafilatura
        text = trafilatura.extract( html, url=url, include_tables=True, include_comments=False, no_fallback=False,
            favor_recall=True, )
        if text and len(text.split()) >= 30:
            return text
        return trafilatura.extract(html, url=url,include_tables=True, include_comments=True, no_fallback=True, favor_recall=True,
            include_formatting=True, )
    except Exception:
        return None

def _process_html_proc(html: str, url: str, base: str) -> tuple:
    """Processes one HTML page and returns text, links, and media all together."""
    #worker process
    text   = _trafilatura_proc(html, url)
    links  = _extract_links_proc(html, base)
    media  = _detect_media_proc(html, base)
    return text, links, media
