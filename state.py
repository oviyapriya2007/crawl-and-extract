# state.py

import asyncio
import hashlib
import json
from pathlib import Path
from logging_config import log
from url_helpers import clean_url, url_fingerprint

# Deduplication
class SeenSet:
    """Keeps track of URLs and content and prevent the crawler from visiting the same URL or saving
    the same page text again and again """
    
    def __init__(self, urls: list[str] | None = None):
        """creates the seen sets and optionally fills them with saved URLs on resume """
        self._urls: set[str] = set()
        self._fps:  set[str] = set()
        self._content_hashes: set[str] = set()   #for content-level deduplication
        self._lock: asyncio.Lock     = asyncio.Lock()
        if urls:
            for u in urls:
                self._add_unsafe(u)

    def _add_unsafe(self, url: str):
        """Adds a URL without locking because it is only used during setup """
        self._urls.add(url)
        self._fps.add(url_fingerprint(url))

    async def add_many(self, urls: list[str]) -> list[str]:
        """adds only new URLs and returns the ones that were not seen before """
        #Add urls that haven't been seen. Returns the new ones
        async with self._lock:
            new = []
            for u in urls:
                cu = clean_url(u)
                fp = url_fingerprint(cu)
                if cu not in self._urls and fp not in self._fps:
                    self._urls.add(cu)
                    self._fps.add(fp)
                    new.append(cu)
            return new

    async def contains(self, url: str) -> bool:
        """checks if a URL or its fingerprint is already known, to prevent duplicates """
        async with self._lock:
            cu = clean_url(url)
            return cu in self._urls or url_fingerprint(cu) in self._fps

    def snapshot(self) -> list[str]:
        """returns the current URL list as a normal list """
        return list(self._urls)

    async def is_duplicate_content(self, text: str) -> bool:
        """checks if the extracted text was already saved before """
        if not text or len(text.split()) < 20:
            return False   # too short to deduplicate
        h = hashlib.sha256(text.strip().encode()).hexdigest()
        async with self._lock:
            if h in self._content_hashes:
                return True
            self._content_hashes.add(h)
            return False

    def add_content_hashes(self, hashes: list[str]):
        """restores old content hashes when resume mode loads state """
        self._content_hashes.update(hashes)

#  Resume state
class CrawlState:
    """stores the crawl progress for resume file.
    This keeps visited pages, failed URLs, queued URLs, and the seen tracker together so the rest of the scraper can update one object """
    def __init__(self, out_dir: Path, start_url: str):
        """creates a crawl state object and tries to load saved state """
        self.out_dir   = out_dir
        self.start_url = start_url
        self._path     = out_dir / "_state.json"
        self.visited:  list[dict] = []
        self.failed:   set[str]  = set()
        self.queue:    list[str] = []
        self._seen:    SeenSet | None = None   #initialised after _load
        self._loaded   = False
        self._dirty    = False
        self._save_lock = asyncio.Lock()       #prevents concurrent state writes
        self._load()

    def _load(self):
        """loads _state.json if it belongs to the same starting URL """
        if self._path.exists():
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
                if data.get("start_url") == self.start_url:
                    self.visited = data.get("visited", [])
                    self.failed  = set(data.get("failed", []))
                    self.queue   = data.get("queue", [])
                    self._loaded = True
                    log.info( f"Resuming: {len(self.visited)} done, "
                        f"{len(self.failed)} failed, {len(self.queue)} queued"  )
            except Exception:
                pass

    def init_seen(self, saved_content_hashes: list[str] | None = None):
        """builds the SeenSet after the async loop has started """
        #Call once after the event loop starts 
        all_known = ( [p["url"] for p in self.visited] + list(self.failed) + self.queue )
        self._seen = SeenSet(all_known)
        if saved_content_hashes:
            self._seen.add_content_hashes(saved_content_hashes)

    @property
    def seen(self) -> SeenSet:
        """returns the SeenSet being used by the crawl state """
        return self._seen

    async def save(self, force: bool = False):
        """writes the current crawl state to _state.json when needed """
        if not (force or self._dirty):
            return
        async with self._save_lock:
            try:
                self._path.write_text(
                    json.dumps({
                        "start_url":      self.start_url,
                        "visited":        self.visited,
                        "failed":         list(self.failed),
                        "queue":          self.queue,
                        "content_hashes": list(self._seen._content_hashes) if self._seen else [],
                    }, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                self._dirty = False
            except Exception as exc:
                log.warning(f"State save failed: {exc}")

    def clear(self):
        """deletes the saved resume state file """
        self._path.unlink(missing_ok=True)

    @property
    def visited_urls(self) -> set[str]:
        """returns only the URLs from the visited page records """
        return {p["url"] for p in self.visited}

    async def is_done(self, url: str) -> bool:
        """checks if a URL is already completed or failed """
        return await self._seen.contains(url) and (
            url in self.visited_urls or url in self.failed )

    def add(self, record: dict):
        """adds a successful page record to the visited list """
        self.visited.append(record)
        self._dirty = True

    def mark_failed(self, url: str):
        """marks a URL as failed so it is not retried forever """
        self.failed.add(url)
        self._dirty = True

    async def enqueue(self, urls: list[str]):
        """adds new URLs to the crawl queue after deduping them """
        new_urls = await self._seen.add_many(urls)
        if new_urls:
            self.queue.extend(new_urls)
            self._dirty = True

    def pop(self) -> str | None:
        """takes the next URL from the queue, or returns None if empty """
        while self.queue:
            u = self.queue.pop(0)
            return u
        return None

    @property
    def is_fresh(self) -> bool:
        """says whether this crawl started without loading old state """
        return not self._loaded