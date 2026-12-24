#!/usr/bin/env python3
"""Command-line entry point for the TorrentBD metadata scraper.

Examples
--------
Live sample via the authenticated Firefox DevTools session on 127.0.0.1:6000::

    python3 scrape.py --out-dir ../data --docs-dir ../docs --overwrite

Re-parse the cached raw HTML without any network traffic::

    python3 scrape.py --out-dir ../data --offline --overwrite

Offline + custom limit, slower/faster pacing, different RDP port::

    python3 scrape.py --delay 2.0 --jitter 0.4 --rdp-port 6000 --overwrite
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from torrentbd_scraper.config import (  # noqa: E402
    DEFAULT_BACKOFF,
    DEFAULT_DELAY,
    DEFAULT_JITTER,
    DEFAULT_QUERY_PLAN,
    DEFAULT_RDP_HOST,
    DEFAULT_RDP_PORT,
    DEFAULT_RETRIES,
    DESCRIPTION_CHAR_LIMIT,
)
from torrentbd_scraper.scraper import ScrapeOptions, run_scrape  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scrape.py",
        description="Scrape a small stratified TorrentBD metadata sample (HTML metadata only; never .torrent payloads).",
    )
    p.add_argument("--out-dir", default=str(HERE.parent / "data"), help="output directory for dataset.json / dataset.csv / schema / summary")
    p.add_argument("--raw-dir", default=None, help="raw HTML cache directory (default: <out-dir>/raw)")
    p.add_argument("--docs-dir", default=None, help="optional docs directory for SCHEMA.md + dataset.schema.json copy")
    p.add_argument("--offline", action="store_true", help="do not touch the network; parse cached raw HTML only")
    p.add_argument("--overwrite", action="store_true", help="allow replacing an existing dataset in --out-dir")
    p.add_argument("--delay", type=float, default=DEFAULT_DELAY, help=f"base delay between requests in seconds (default {DEFAULT_DELAY})")
    p.add_argument("--jitter", type=float, default=DEFAULT_JITTER, help="random extra delay 0..jitter seconds")
    p.add_argument("--retries", type=int, default=DEFAULT_RETRIES, help="retry attempts per request")
    p.add_argument("--backoff", type=float, default=DEFAULT_BACKOFF, help="exponential backoff base in seconds")
    p.add_argument("--desc-limit", type=int, default=DESCRIPTION_CHAR_LIMIT, help="max characters kept in description_or_notes")
    p.add_argument("--max-records", type=int, default=None, help="cap the number of detail records fetched (for a quick run)")
    p.add_argument("--no-viewer", action="store_true", help="skip the logged-in viewer/profile fetch")
    p.add_argument("--rdp-host", default=DEFAULT_RDP_HOST, help="Firefox DevTools RDP host")
    p.add_argument("--rdp-port", type=int, default=DEFAULT_RDP_PORT, help="Firefox DevTools RDP port")
    p.add_argument("--tab-actor", default=None, help="explicit RDP tab actor to fetch through (default: auto-pick a TorrentBD tab)")
    p.add_argument("--list-plan", action="store_true", help="print the sampling query plan and exit")
    p.add_argument("--quiet", action="store_true", help="suppress per-step progress lines")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_plan:
        for q in DEFAULT_QUERY_PLAN:
            print(f"{q.name:20s} take={q.take:2d} page={q.page} cats={','.join(q.torrentcats) or '-'} "
                  f"tertiary={','.join(q.tertiary_filters) or '-'} sort={q.sort_by} special={q.special_filters}")
        return 0

    def log(msg: str) -> None:
        if not args.quiet:
            print(msg, file=sys.stderr, flush=True)

    options = ScrapeOptions(
        out_dir=args.out_dir,
        raw_dir=args.raw_dir,
        docs_dir=args.docs_dir,
        offline=args.offline,
        overwrite=args.overwrite,
        delay=args.delay,
        jitter=args.jitter,
        retries=args.retries,
        backoff=args.backoff,
        desc_limit=args.desc_limit,
        max_records=args.max_records,
        fetch_viewer=not args.no_viewer,
        rdp_host=args.rdp_host,
        rdp_port=args.rdp_port,
        tab_actor=args.tab_actor,
        plan=DEFAULT_QUERY_PLAN,
        log=log,
    )

    try:
        summary = run_scrape(options)
    except (FileExistsError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    v = summary["validation"]
    print(f"records={summary['record_count']} unique_ids={v['unique_ids']} network_fetches={summary['run']['network_fetches']} "
          f"cache_hits={summary['run']['cache_hits']} elapsed={summary['run']['elapsed_seconds']}s")
    print(f"categories={v['categories']}")
    print(f"coverage={v['coverage']}")
    print(f"errors: queries={len(summary['errors']['queries'])} records={len(summary['errors']['records'])}")
    for path in summary["files"].values():
        print(f"wrote {path}")
    if not summary["ok"]:
        print("no records produced", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
