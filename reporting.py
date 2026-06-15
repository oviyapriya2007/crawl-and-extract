# reporting.py
import csv
from pathlib import Path
from logging_config import log
from state import CrawlState

#csv index
def write_index_csv(state: CrawlState, out_dir: Path) -> None:
    """writes the visited page records into '_index.csv'  in the output folder"""
    path = out_dir / "_index.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["#", "URL", "Title", "Filename", "Fetch Method","Text Source", "Quality", "Word Count", "Media",
                    "Scraped At", "Duration(s)", "Status"])
        for i, p in enumerate(state.visited, 1):
            w.writerow([ i, p["url"], p["title"], p["filename"], p["fetch_method"], p["text_source"], p["quality"],
                p["word_count"], p["media"], p["scraped_at"], p["duration_s"], p["status"], ])
    log.info(f"  CSV index saved to {path}")

#summary report
def write_report(state: CrawlState, out_dir: Path, total_time: float) -> None:
    """writes and prints the final crawl summary report including number of pages scraped, time taken, and text quality """
    pages_scraped = len([p for p in state.visited if p["status"] == "ok"])
    quality_counts = {"good": 0, "medium": 0, "low": 0, "minimal": 0, "empty": 0}
    for page in state.visited:
        q = page["quality"].lower()
        for label in quality_counts:
            if q.startswith(label):
                quality_counts[label] += 1
                break

    report_text = ( f"Pages scraped : {pages_scraped}\n"
        f"Failed        : {len(state.failed)}\n"
        f"Total time    : {total_time:.1f}s ({total_time/60:.1f} min)\n\n"
        f"Text quality breakdown:\n"
        + "\n".join(f"  {k:<8}: {v}" for k, v in quality_counts.items()) )
    (out_dir / "_REPORT.txt").write_text(report_text, encoding="utf-8")
    
    print("\n" + report_text)