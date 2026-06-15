# Main Trio Scraper

The scraper starts from one URL, crawls pages from the same site, extracts text and media links, and saves the results into text files, a CSV index, and a small report.

## What This Scraper Does

- Takes a starting URL from the command line.
- Uses Crawl4AI first to fetch pages.
- Uses Playwright as a fallback if Crawl4AI does not return HTML.
- Extracts page text using trafilatura.
- Finds links, images, videos, audio, iframes, and PDFs.
- Keeps only same-origin links for crawling.
- Avoids duplicate URLs and duplicate page content.
- Saves each scraped page as a '.txt' file.
- Creates '_index.csv' with page details.
- Creates '_REPORT.txt' with a small crawl summary.
- Supports resume state using '_state.json`'

## Folder Structure

main_trio/
  scraper.py          # command line entry point
  crawler.py          # main crawl loop
  scrape_one.py       # logic for scraping one page
  fetchers.py         # Crawl4AI and Playwright fetch functions
  processors.py       # link extraction, multimedia detection, trafilatura processing
  state.py            # seen URL tracking and resume state
  url_helpers.py      # URL cleanup, fingerprints, filename helpers
  helpers.py          # page title, media summary, text quality helpers
  reporting.py        # CSV index and final report writing
  patterns.py         # regular expressions used by the scraper
  pools.py            # process pool and thread pool setup
  logging_config.py   # logger setup
  output/             # scraped output is saved here in this folder

## Requirements

This project needs Python and these main packages:

- `crawl4ai`
- `playwright`
- `trafilatura`

The workspace already uses a virtual environment:

.venv\Scripts\python.exe

## Setup

From the workspace folder, activate the virtual environment:

Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
& ".venv\Scripts\Activate.ps1"


Install the required packages if they are not already installed:

python -m pip install crawl4ai playwright trafilatura

Install Playwright browser files if needed:

python -m playwright install chromium

## How To Run

Run from the workspace root:

python main_trio\scraper.py https://example.com

Run with custom page limit and concurrency:

python main_trio\scraper.py https://example.com --max-pages 100 --concurrency 5

Resume a previous crawl:

python main_trio\scraper.py https://example.com --resume

## Output

For a site like `https://example.com`, output is saved under:

main_trio/output/example_com_scraped/

Inside that folder you will usually see:

- One '.txt' file for each scraped page.
- '_index.csv' with all visited page records.
- '_REPORT.txt' with the final summary.
- '_state.json' while a crawl is resumable.

## How The Code Works

1. scraper.py reads command line arguments.
2. It calls crawl() from `crawler.py`.
3. `crawler.py` creates the output folder and resume state.
4. The queue gives URLs to workers in batches.
5. Each worker calls `scrape_one()` from `scrape_one.py`.
6. `scrape_one.py` fetches HTML, processes it, writes the page file, and adds new links to the queue.
7. `processors.py` runs the heavier parsing work in the process pool.
8. `state.py` saves visited, failed, queued, and content hash data.
9. At the end, `reporting.py` writes the CSV and text report.

## Notes

- The scraper skips URLs that look like downloads, exports, CSV, JSON, XML, Excel, or ZIP files.
- The scraper only follows same-origin links, so it does not crawl unrelated sites.
- If the crawl is interrupted, run again with `--resume` to continue from `_state.json`.
- At the end of a successful crawl, the script asks whether to delete the resume state.

## Quick Check

To check that the files can be imported and parsed:

```powershell
python -m py_compile main_trio\scraper.py main_trio\crawler.py main_trio\fetchers.py main_trio\helpers.py main_trio\logging_config.py main_trio\patterns.py main_trio\pools.py main_trio\processors.py main_trio\reporting.py main_trio\scrape_one.py main_trio\state.py main_trio\url_helpers.py
```

To check the command line help:

```powershell
python main_trio\scraper.py --help
```