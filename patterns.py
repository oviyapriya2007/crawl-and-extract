#patterns.py
import re

'''Regular expression patterns used to extract links and multimedia '''
#page title
_RE_TITLE    = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
#href in <a> tags
_RE_HREF     = re.compile(r'<a\b[^>]+?\bhref=["\']((?:/|https?://|\.)[^"\'<>\s#][^"\'<>\s]*)["\']', re.I)
#data-href or data-urls in any tags
_RE_DATAHREF = re.compile(r'data-(?:href|url)=["\']((?:/|https?://|\.)[^"\'<>\s#][^"\'<>\s]*)["\']', re.I)
#skip uncessary links
_RE_SKIP_EXT = re.compile(
    r'\.(jpg|jpeg|png|gif|svg|webp|ico|css|js|woff2?|ttf|eot|mp4|mp3'
    r'|json|xml|csv|zip|gz|pdf|xlsx?|docx?)(\?|$)', re.I)
#patterns to extract multimedia like images, videos, audio, iframes, and PDFs
_RE_IMG    = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
_RE_VIDEO  = re.compile(r'<(?:video|source)[^>]+src=["\']([^"\']+)["\']', re.I)
_RE_AUDIO  = re.compile(r'<audio[^>]+src=["\']([^"\']+)["\']', re.I)
_RE_IFRAME = re.compile(r'<iframe[^>]+src=["\']([^"\']+)["\']', re.I)
_RE_PDF    = re.compile(r'href=["\']([^"\']+\.pdf)["\']', re.I)

#pattern to detect download/exports that trigger file downloads
_RE_DOWNLOAD_URL = re.compile(
    r'/download/|/export/|/api/|/feed/|/rss/'
    r'|\.json(\?|$)|\.csv(\?|$)|\.xml(\?|$)|\.xlsx?(\?|$)'
    r'|\.zip(\?|$)|\.gz(\?|$)|\.pdf(\?|$)|\.docx?(\?|$)', re.I)
_TRACKING_PARAMS = frozenset({ 'utm_source','utm_medium','utm_campaign','utm_term','utm_content', 'fbclid','gclid','msclkid','ref',
                              'source','_ga','mc_cid','mc_eid', })

#worker processes that will run in ProcessPoolExecutor
_RE_SPHINX_LINK = re.compile(r'"(?:link|href|url|filename)"\s*:\s*"([^"<>\s]+)"', re.I)
#canonical or next or prev tags
_RE_LINK_TAG    = re.compile(r'<link[^>]+href=["\']((?:/|https?://|\.)[^"\'<>\s]+)["\']', re.I)
#sitemap / data tables which are bare relative paths in JSON arrays
_RE_JSON_PATH   = re.compile(r'"((?:\.{0,2}/)[\w\-/]+\.html?(?:\?[^"\'<>\s]*)?)"')