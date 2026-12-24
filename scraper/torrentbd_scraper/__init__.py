"""TorrentBD metadata research scraper (HTML metadata only)."""

__version__ = "1.0.0"

from .config import QuerySpec  # noqa: F401
from .parsers import parse_detail, parse_listing, parse_viewer  # noqa: F401
