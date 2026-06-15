#crawler.py 
import asyncio
import json
import time
from pathlib import Path
from urllib.parse import urlparse
from logging_config import log
from pools import _CPU_COUNT
from reporting import write_index_csv, write_report
from scrape_one import scrape_one
from state import CrawlState
from url_helpers import clean_url

#main crawl loop
async def crawl(start_url: str, max_pages: int, concurrency: int) -> None:
    """ runs the full crawling process for one starting website.
    This function will set up the output folder, load resume state from the JSON file and start Crawl4AI,
    and keep taking URLs from the queue until the crawl is done """
    
    from crawl4ai import AsyncWebCrawler, BrowserConfig

    domain  = urlparse(start_url).netloc.replace(".", "_").replace(":", "_")
    script_dir = Path(__file__).resolve().parent
    out_dir = script_dir / "output" / f"{domain}_scraped"
    out_dir.mkdir(parents=True, exist_ok=True)

    state = CrawlState(out_dir, start_url)
    #restore content hashes from state file so resume doesn't save duplicates of alr scraped pages
    _saved_hashes = []
    if state._path.exists():
        try:
            _saved_hashes = json.loads( state._path.read_text(encoding="utf-8") ).get("content_hashes", [])
        except Exception:
            pass
    state.init_seen(_saved_hashes)

    if state.is_fresh:
        start = clean_url(start_url)
        state.queue = [start]
        await state.seen.add_many([start])
        await state.save(force=True)

    print(f"\n{'─'*60}")
    print(f"  Scraping   : {start_url}")
    print(f"  Max pages  : {max_pages}   Concurrency: {concurrency}")
    print(f"  Workers    : {_CPU_COUNT} CPU processes + 8 IO threads")
    print(f"  Output dir : {out_dir.resolve()}")
    print(f"{'─'*60}\n")

    fetch_sem = asyncio.Semaphore(concurrency)
    proc_sem  = asyncio.Semaphore(_CPU_COUNT * 2)

    wall_start = time.time()

    async def worker(u: str, cr):
        """Handles one queued URL inside the current crawl batch."""
        if await state.is_done(u) or len(state.visited) >= max_pages:
            return
        try:
            await scrape_one(u, cr, start_url, state, out_dir, fetch_sem, proc_sem)
        except Exception as exc:
            log.info(f"  ERROR  {u}  ({type(exc).__name__}: {exc})")
            state.mark_failed(u)
            await state.save(force=True)

    async with AsyncWebCrawler(config=BrowserConfig(headless=True, verbose=False)) as crawler:
        while True:
            if len(state.visited) >= max_pages:
                log.info(f"\nReached max-pages limit ({max_pages}).")
                break

            batch = []
            for _ in range(concurrency * 3):
                u = state.pop()
                if u is None:
                    break
                batch.append(u)

            if not batch:
                gave_up = True
                for _ in range(30):          #30 × 0.2s = 6 seconds max wait per page 
                    await asyncio.sleep(0.2)
                    u = state.pop()
                    if u is not None:
                        batch = [u]
                        gave_up = False
                        break
                if gave_up:
                    log.info("\nQueue exhausted — crawl complete.")
                    break

            #Start all the worker processes in parallel and the semaphores inside scrape_one
            await asyncio.gather( *(worker(u, crawler) for u in batch), return_exceptions=True, )
            #manage the actual concurrency limits
    total_time = time.time() - wall_start

    if not state.visited:
        log.info("No pages scraped.")
        return

    write_index_csv(state, out_dir)
    write_report(state, out_dir, total_time)

    try:
        keep = input("\n  Delete resume state (start fresh next time)? [Y/n]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        keep = "y"
    if keep != "n":
        state.clear()
        print("  Resume state cleared.\n")