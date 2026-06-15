#helpers.py
import re
from urllib.parse import urlparse
from patterns import _RE_TITLE

#miscellanous helper functions to process text and metadata from pages scraped 

def page_title(html: str, url: str) -> str:
    """gets the page title from HTML or uses the URL path as fallback."""
    m = _RE_TITLE.search(html)
    if m:
        t = re.sub(r"\s+", " ", m.group(1)).strip()
        if t:
            return t
    return urlparse(url).path or url

def media_summary_line(media: dict) -> str:
    """creates a small summary of how much media was found."""
    parts = [f"{len(v)} {k}" for k, v in media.items() if v]
    return ", ".join(parts) if parts else "none"

def text_quality(text: str) -> str:
    """labels extracted text quality using word and line count"""
    if not text:
        return "empty"
    wc    = len(text.split())
    lines = text.count("\n") + 1
    if wc < 20:   
        return f"minimal ({wc} words)"
    if wc < 100:  
        return f"low ({wc} words, {lines} lines)"
    if wc < 500:  
        return f"medium ({wc} words, {lines} lines)"
    return f"good ({wc} words, {lines} lines)"