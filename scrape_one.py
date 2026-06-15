# scrape_one.py
import asyncio
import time
from pathlib import Path
from fetchers import fetch_crawl4ai, fetch_playwright
from helpers import media_summary_line, page_title, text_quality
from logging_config import log
from pools import _IO_POOL, _PROC_POOL
from processors import _process_html_proc
from state import CrawlState
from url_helpers import same_origin, url_to_filename, is_crawlable_url

#scraping only one page 
async def scrape_one( url: str, crawler, base_url: str, state: CrawlState, out_dir: Path,
    fetch_sem: asyncio.Semaphore, proc_sem:  asyncio.Semaphore, ) -> None:
    """scrapes one URL and stores the result.
    It fetches the page, extracts the text and media and links, writes the text file,  updates the crawl state, and adds 
    new same-site links to the queue """
    
    t0 = time.time()

    # Early guard: skip non-HTML resources before any network activity
    if not is_crawlable_url(url):
        log.info("SKIP download resource: %s", url)
        await state.seen.add_many([url])
        await state.save()
        return

    #fetch (limited by fetch_sem semaphore to control concurrency)
    _is_download_skip = False
    async with fetch_sem:
        html, c4ai_text, fetch_method, http_status = None, None, "—", None
        try:
            html, c4ai_text, http_status = await fetch_crawl4ai(url, crawler)
            if html:
                fetch_method = "Crawl4AI"
        except Exception as exc:
            exc_str = str(exc).lower()
            if any(s in exc_str for s in ("download is starting", "application/octet-stream", "attachment")):
                _is_download_skip = True
            log.debug("Crawl4AI outer: %s", exc)

        if not html and not _is_download_skip:
            try:
                html, http_status = await fetch_playwright(url)
                if html:
                    fetch_method = "Playwright-fallback"
            except Exception as exc:
                exc_str = str(exc).lower()
                if any(s in exc_str for s in ("download is starting", "application/octet-stream", "attachment")):
                    _is_download_skip = True
                log.debug("Playwright outer: %s", exc)

    if not html:
        if _is_download_skip:
            log.info("SKIP download resource: %s", url)
            await state.seen.add_many([url])
            await state.save()
        else:
            log.info(f"  FAILED  {url}")
            state.mark_failed(url)
            await state.save(force=True)
        return

    #don't save 404s as real content 
    if http_status and http_status >= 400:
        log.info(f"  SKIP  HTTP {http_status}  {url}")
        await state.seen.add_many([url])   # prevent re-queuing
        await state.save()
        return
    
    _title_check = page_title(html, url).strip().lower()
    _SOFT404 = ("404 not found", "404 - not found", "404 - page not found", "page not found", "error 404", "not found")
    if _title_check in _SOFT404:
        log.info(f"  SKIP  soft-404  {url}")
        state.mark_failed(url)
        await state.save(force=True)
        return

    #CPU WORK in ProcessPoolExecutor (limited by proc_sem semaphore to control concurrency)
    loop = asyncio.get_event_loop()
    async with proc_sem:
        trafilatura_text, links, media = await loop.run_in_executor(
            _PROC_POOL, _process_html_proc, html, url, url  ) #using page URL for link resolution 

    text        = trafilatura_text or c4ai_text or ""
    text_source = ("trafilatura" if trafilatura_text
                   else "crawl4ai-md" if c4ai_text else "none")
    title       = page_title(html, url)
    dur         = round(time.time() - t0, 2)
    quality     = text_quality(text)

    #skip pages with similar text 
    if await state.seen.is_duplicate_content(text):
        log.info(f"  SKIP  duplicate content  {url}")
        await state.seen.add_many([url])   # mark URL seen so it wont be re-queued
        await state.save()
        return

    #write text file in IO thread
    fname    = url_to_filename(url)
    txt_path = out_dir / fname

    media_lines = []
    for mtype, urls in media.items():
        if urls:
            media_lines.append(f"\n[{mtype.upper()}]")
            media_lines.extend(f"  {mu}" for mu in urls[:20])
            if len(urls) > 20:
                media_lines.append(f"  ... and {len(urls)-20} more")

    content = (
        f"URL        : {url}\n"
        f"TITLE      : {title}\n"
        f"SCRAPED    : {time.strftime('%Y-%m-%dT%H:%M:%S')}\n"
        f"FETCH VIA  : {fetch_method}\n"
        f"TEXT VIA   : {text_source}\n"
        f"QUALITY    : {quality}\n"
        f"MEDIA      : {media_summary_line(media)}\n"
        f"{'─'*60}\n\n"
        + (text or "(no text extracted)")
        + ("\n\n" + "─"*60 + "\nMEDIA REFERENCES\n" + "─"*60
           + "\n".join(media_lines) if media_lines else "")  )

    #write file in IO thread so it doesn't block the event loop
    await loop.run_in_executor(
        _IO_POOL,
        lambda: txt_path.write_text(content, encoding="utf-8")  )

    #enqueue new links
    same_origin_links = [u for u in links if same_origin(base_url, u)]
    await state.enqueue(same_origin_links)

    state.add(dict( url=url, title=title, filename=fname, fetch_method=fetch_method, text_source=text_source,
        quality=quality, media=media_summary_line(media),
        word_count=len(text.split()) if text else 0,
        scraped_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
        duration_s=dur, status="ok",  ))
    await state.save()

    log.info( f"  OK [{len(state.visited):>4}]  {title[:55]:<55}  "
        f"({quality}, {media_summary_line(media)}, {dur}s)"    )