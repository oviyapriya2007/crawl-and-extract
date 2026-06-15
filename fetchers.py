#fetchers.py
import asyncio
from logging_config import log
from patterns import _RE_DOWNLOAD_URL

# Fetchers
_JS_SCROLL = """ (async () => { window.scrollTo(0, document.body.scrollHeight);
    await new Promise(r => setTimeout(r, 300)); 
    })(); """
    
async def fetch_crawl4ai(url: str, crawler) -> tuple[str | None, str | None]:
    """This function will try to fetch a page using Crawl4AI first.
    It will returns the HTML content of that page, markdown text, and status code when Crawl4AI succeeds.
    If the URL is a download file or something fails, it returns empty values.
    """
    #skip URLs that look like download/export trying to scrape
    if _RE_DOWNLOAD_URL.search(url):
        log.debug("Skipping download URL %s", url)
        return None, None, None
    try:
        from crawl4ai import CrawlerRunConfig
        from crawl4ai.extraction_strategy import NoExtractionStrategy
        cfg = CrawlerRunConfig( extraction_strategy=NoExtractionStrategy(), wait_until="domcontentloaded", page_timeout=12_000,
            js_code=_JS_SCROLL, delay_before_return_html=0.1, ) 
        r = await crawler.arun(url=url, config=cfg)
        if r and r.success and r.html:
            return r.html, r.markdown, r.status_code
        # Check if the failure itself is a download-triggered error
        if r and r.error:
            err_lower = r.error.lower()
            if any(s in err_lower for s in ("download is starting", "application/octet-stream", "attachment")):
                log.info("SKIP download resource: %s", url)
                return None, None, None
    except Exception as exc:
        #catch Playwright's "Download is starting" errors
        exc_str = str(exc).lower()
        if "download is starting" in exc_str or "page.goto: download" in exc_str:
            log.debug("Skipping download-triggered URL %s", url)
            return None, None, None
        log.debug("Crawl4AI error %s: %s", url, exc)
    return None, None, None

async def fetch_playwright(url: str) -> tuple[str | None, int | None]:
    """if Crawl4AI fails , use playwright as a backup to fetch page content.
    This will open Chromium, load the page, scrolls once, and returns the HTML content of that page  """
    
    #skip download URLs in the playwright fallback as well 
    if _RE_DOWNLOAD_URL.search(url):
        log.debug("Skipping download URL in Playwright fallback %s", url)
        return None, None
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            br = await pw.chromium.launch(headless=True)
            ctx = await br.new_context(user_agent=( "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ""AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"  ))
            page = await ctx.new_page()
            #intercept download events so that Playwright doesn't throw errors bc of download URLs
            page.on("download", lambda dl: asyncio.ensure_future(dl.cancel()) if hasattr(dl, "cancel") else None)
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=12_000)
            except Exception as nav_exc:
                nav_str = str(nav_exc).lower()
                if "download is starting" in nav_str or "page.goto: download" in nav_str:
                    log.debug("Skipping download-triggered URL in Playwright %s", url)
                    await br.close()
                    return None, None
                raise
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(300)
            html = await page.content()
            await br.close()
            return html, None   # Playwright will not expose status easily
    except Exception as exc:
        log.debug("Playwright fallback error %s: %s", url, exc)
    return None, None