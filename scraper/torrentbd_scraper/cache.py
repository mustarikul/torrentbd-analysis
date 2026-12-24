"""On-disk raw response cache so scrape runs are resumable and re-parsable."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable

from .client import TorrentBDClient
from .config import QuerySpec


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


class CachedClient:
    """Wrap ``TorrentBDClient`` and cache every raw response as ``raw/<key>.html``.

    * A cache hit (file exists, even when empty) avoids all network traffic.
    * ``offline=True`` forbids network calls: a missing cache entry raises
      ``FileNotFoundError`` instead of fetching.
    * Cache keys are generated from the query name / integer ID only, so no
      user-supplied path component can escape ``raw_dir``.
    """

    def __init__(self, client: TorrentBDClient, raw_dir: str | os.PathLike[str], offline: bool = False):
        self.client = client
        self.raw_dir = Path(raw_dir).expanduser().resolve()
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.cache_hits = 0
        self.network_fetches = 0

    def _path_for(self, key: str) -> Path:
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", key).strip("._") or "item"
        return self.raw_dir / f"{safe}.html"

    def _get(self, key: str, fetch: Callable[[], str]) -> str:
        path = self._path_for(key)
        if path.exists():
            self.cache_hits += 1
            return path.read_text(encoding="utf-8")
        if self.offline:
            raise FileNotFoundError(f"offline mode: missing raw cache file {path}")
        text = fetch()
        if text is None:
            text = ""
        self.network_fetches += 1
        _atomic_write(path, text)
        return text

    def listing_html(self, query: QuerySpec) -> str:
        return self._get(f"list_{query.name}", lambda: self.client.listing_html(query))

    def detail_html(self, tid: int) -> str:
        return self._get(f"detail_{int(tid)}", lambda: self.client.detail_html(int(tid)))

    def description_html(self, tid: int) -> str:
        return self._get(f"desc_{int(tid)}", lambda: self.client.description_html(int(tid)))

    def home_html(self) -> str:
        return self._get("home", self.client.home_html)

    def account_html(self, uid: int) -> str:
        return self._get(f"account_{int(uid)}", lambda: self.client.account_html(int(uid)))
