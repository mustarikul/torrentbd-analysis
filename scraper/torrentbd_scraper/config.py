"""Configuration and sampling plan for the TorrentBD metadata sample."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SITE_BASE = "https://www.torrentbd.net/"
SITE_HOST = "www.torrentbd.net"
USER_AGENT = "TorrentBD-Metadata-Research/1.0 (+manual, low-rate, HTML metadata only)"
SITE_TZ_OFFSET_HOURS = float(os.environ.get("TBD_SITE_TZ_OFFSET_HOURS", "6"))
DEFAULT_DELAY = float(os.environ.get("TBD_DELAY", "1.2"))
DEFAULT_JITTER = float(os.environ.get("TBD_JITTER", "0.25"))
DEFAULT_RETRIES = int(os.environ.get("TBD_RETRIES", "3"))
DEFAULT_BACKOFF = float(os.environ.get("TBD_BACKOFF", "2.0"))
DEFAULT_RDP_HOST = os.environ.get("TBD_RDP_HOST", "127.0.0.1")
DEFAULT_RDP_PORT = int(os.environ.get("TBD_RDP_PORT", "6000"))

DESCRIPTION_CHAR_LIMIT = int(os.environ.get("TBD_DESC_LIMIT", "1500"))


@dataclass(frozen=True)
class QuerySpec:
    name: str
    take: int
    page: int = 1
    search_type: str = "torrents"
    search_key: str = ""
    sort_by: str = "time"
    special_filters: str | None = "all_torrent"
    torrentcats: tuple[str, ...] = ()
    tertiary_filters: tuple[str, ...] = ()
    extra_params: dict[str, Any] = field(default_factory=dict)


# Sampling plan aimed at breadth: every major category, numeric-only
# subcategories, special listings, pagination, freeleech and stale records.
DEFAULT_QUERY_PLAN: tuple[QuerySpec, ...] = (
    QuerySpec("latest_page_2", 4, page=2),
    QuerySpec("movies", 7, torrentcats=("Movies",)),
    QuerySpec("tv", 7, torrentcats=("TV",)),
    QuerySpec("games", 5, torrentcats=("Games",)),
    QuerySpec("music", 5, torrentcats=("Music",)),
    QuerySpec("anime", 5, torrentcats=("Anime",)),
    QuerySpec("ebooks", 5, torrentcats=("E-books",)),
    QuerySpec("tutorials", 5, torrentcats=("Tutorials",)),
    QuerySpec("apps_android", 3, torrentcats=("65",)),
    QuerySpec("movies_4k_lossless", 3, torrentcats=("86",)),
    QuerySpec("freeleech", 4, tertiary_filters=("freeleech",)),
    QuerySpec("sports", 3, torrentcats=("48",)),
    QuerySpec("other_misc", 3, torrentcats=("40",)),
    QuerySpec("documentaries", 3, torrentcats=("9",)),
    QuerySpec("cartoons", 3, torrentcats=("49",)),
)

# Filter values exposed by the Kuddus overlay on the home page.
SEARCH_TYPES = ["torrents", "movies", "series", "forums", "faq", "users"]
TORRENT_SORT_OPTIONS = ["time", "seeders", "leechers", "completed", "size_d", "size_a", "last_activity"]
TORRENT_SPECIAL_FILTERS = ["todays_torrent", "last_3_days", "trending", "all_torrent"]
MOVIE_SPECIAL_FILTERS = ["new_movies", "blockbuster_movies", "trending_movies"]
SERIES_SPECIAL_FILTERS = ["new_series", "trending_series"]
TERTIARY_FILTERS = ["freeleech", "internal", "active", "forum_deep_search"]
SECONDARY_LANGUAGE_FILTERS = {"1": "English", "8": "Bangla", "3": "Hindi"}


def safe_output_dir(raw: str | os.PathLike[str], *, overwrite: bool = False, protected: tuple[Path, ...] = ()) -> Path:
    """Resolve and create an output directory, refusing risky targets.

    * The output directory cannot be ``/`` or the user's home directory itself.
    * If ``overwrite`` is false and a dataset already exists there, raise.
    * It cannot be inside one of ``protected`` source-tree directories.
    """
    out = Path(raw).expanduser().resolve()
    home = Path.home().resolve()
    if out == out.parent or out == home:
        raise ValueError("Refusing to use a filesystem root or the home directory itself as output")
    for p in protected:
        try:
            out.relative_to(Path(p).resolve())
        except ValueError:
            continue
        raise ValueError(f"Refusing to write output inside the source directory {p}")
    if not overwrite and (out / "dataset.json").exists():
        raise FileExistsError(f"{out / 'dataset.json'} already exists; pass --overwrite to replace it")
    out.mkdir(parents=True, exist_ok=True)
    return out
