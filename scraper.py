# scraper.py

"""In terminal, run:
python scraper.py https://example.com
python scraper.py https://example.com --max-pages 100 --concurrency 5
python scraper.py https://example.com --resume """

import argparse
import asyncio
import multiprocessing as mp
import sys
from pathlib import Path
from urllib.parse import urlparse
from crawler import crawl

#Entry point for the scraper
def main():
    """ to start the scraper from the command line.
    This will read the URL and arguments and checks whether to resume from a former crawl and then
    sends everything to the main crawl function (in crawler.py)"""
    
    p = argparse.ArgumentParser( description="Resumable site scraper → per-page .txt + CSV index + report" )
    p.add_argument("url", help="Starting URL, e.g. https://example.com")
    p.add_argument("--max-pages",   "-m", type=int, default=100, help="Max pages to scrape (default: 100)" )
    p.add_argument("--concurrency", "-c", type=int, default=5, help="Concurrent browser tabs (default: 5)" )
    p.add_argument("--resume",      "-r", action="store_true", help="Resume a previous crawl of the same URL")
    args = p.parse_args()

    if args.resume:
        domain  = urlparse(args.url).netloc.replace(".", "_").replace(":", "_")
        script_dir = Path(__file__).resolve().parent
        state_f = script_dir / "output" / f"{domain}_scraped" / "_state.json"
        if not state_f.exists():
            print(f"No resume state found at {state_f}")
            sys.exit(1)
        print(f"Resume mode: loading state from {state_f}")

    try:
        asyncio.run(crawl(args.url, args.max_pages, args.concurrency))
    except KeyboardInterrupt:
        print("\nInterrupted. Re-do with --resume to continue.\n")
        sys.exit(0)

if __name__ == "__main__":
    mp.freeze_support()
    main()