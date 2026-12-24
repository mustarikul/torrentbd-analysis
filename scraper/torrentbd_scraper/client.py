"""Low-level HTTP calls against TorrentBD.

Only HTML endpoints are touched:

* ``ajsearch.php``   - POST, HTML fragment with listing rows
* ``torrents-details.php?id=<id>`` - server-rendered detail page
* ``ajloaddescr.php`` - POST ``i=<id>``, HTML fragment with description
* ``index.php?initK&all`` - home page (viewer sidebar)
* ``account-details.php?id=<uid>`` - profile page (exact viewer stats)

``download.php`` is deliberately *not* implemented here: the scraper records
the link pattern only and never requests ``.torrent`` payloads or media.
"""
from __future__ import annotations

from typing import Any

from .config import SITE_BASE, QuerySpec
from .transport import BaseTransport

AJAX_LISTING_PATH = "ajsearch.php"
DESCRIPTION_PATH = "ajloaddescr.php"
DETAIL_PATH = "torrents-details.php?id={tid}"
ACCOUNT_PATH = "account-details.php?id={uid}"
HOME_PATH = "index.php?initK&all"


def listing_form(query: QuerySpec) -> list[tuple[str, str]]:
    """Build the form body understood by ``ajsearch.php`` (Kuddus search).

    Field names mirror the home page's Kuddus filter form:
    ``page``, ``kuddus_searchtype``, ``kuddus_searchkey``,
    ``searchParams[sortBy]``, ``searchParams[special_filters]``,
    ``searchParams[torrentcats][N]``, ``searchParams[tertiary_filters][N]``.
    """
    fields: list[tuple[str, str]] = [
        ("page", str(query.page)),
        ("kuddus_searchtype", query.search_type),
        ("kuddus_searchkey", query.search_key),
    ]
    if query.sort_by:
        fields.append(("searchParams[sortBy]", query.sort_by))
    if query.special_filters:
        fields.append(("searchParams[special_filters]", query.special_filters))
    for i, cat in enumerate(query.torrentcats):
        fields.append((f"searchParams[torrentcats][{i}]", str(cat)))
    for i, tertiary in enumerate(query.tertiary_filters):
        fields.append((f"searchParams[tertiary_filters][{i}]", str(tertiary)))
    for key, value in query.extra_params.items():
        if isinstance(value, (list, tuple)):
            for i, item in enumerate(value):
                fields.append((f"{key}[{i}]", str(item)))
        elif value is not None:
            fields.append((str(key), str(value)))
    return fields


class TorrentBDClient:
    """HTML-only read client.  All session state lives inside the transport."""

    def __init__(self, transport: BaseTransport | None = None, base_url: str = SITE_BASE):
        self.transport = transport
        self.base_url = base_url

    def _require_transport(self) -> BaseTransport:
        if self.transport is None:
            raise RuntimeError("No network transport configured (offline cache miss?)")
        return self.transport

    def _get(self, path: str, *, timeout: float = 90.0) -> str:
        resp = self._require_transport().fetch_with_retries(path, "GET", None, ajax=False, timeout=timeout)
        return resp.text

    def _post(self, path: str, data: Any, *, timeout: float = 90.0) -> str:
        resp = self._require_transport().fetch_with_retries(path, "POST", data, ajax=True, timeout=timeout)
        return resp.text

    def listing_html(self, query: QuerySpec) -> str:
        return self._post(AJAX_LISTING_PATH, listing_form(query))

    def detail_html(self, tid: int) -> str:
        return self._get(DETAIL_PATH.format(tid=int(tid)))

    def description_html(self, tid: int) -> str:
        return self._post(DESCRIPTION_PATH, {"i": str(int(tid))})

    def home_html(self) -> str:
        return self._get(HOME_PATH)

    def account_html(self, uid: int) -> str:
        return self._get(ACCOUNT_PATH.format(uid=int(uid)))
