"""Scrape orchestration: cached fetching, parsing, dataset assembly, validation.

Typical use::

    from torrentbd_scraper.config import DEFAULT_QUERY_PLAN
    from torrentbd_scraper.scraper import ScrapeOptions, run_scrape

    summary = run_scrape(ScrapeOptions(out_dir="data", docs_dir="docs"))

The run is polite: one configurable delay+jitter per HTTP request, exponential
backoff up to a small retry count, and every raw HTML response is cached in
``<out>/raw`` so reruns (or ``offline=True`` reparses) cost zero requests.
"""
from __future__ import annotations

import csv
import io
import json
import os
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .cache import CachedClient
from .client import TorrentBDClient
from .config import (
    DEFAULT_BACKOFF,
    DEFAULT_DELAY,
    DEFAULT_JITTER,
    DEFAULT_QUERY_PLAN,
    DEFAULT_RDP_HOST,
    DEFAULT_RDP_PORT,
    DEFAULT_RETRIES,
    DESCRIPTION_CHAR_LIMIT,
    SITE_BASE,
    QuerySpec,
    safe_output_dir,
)
from .parsers import parse_detail, parse_listing, parse_viewer
from .schema import CSV_COLUMNS, build_schema, render_markdown
from .transport import BaseTransport, RdpTransport


@dataclass
class ScrapeOptions:
    out_dir: str | os.PathLike[str]
    raw_dir: str | os.PathLike[str] | None = None
    docs_dir: str | os.PathLike[str] | None = None
    offline: bool = False
    overwrite: bool = False
    delay: float = DEFAULT_DELAY
    jitter: float = DEFAULT_JITTER
    retries: int = DEFAULT_RETRIES
    backoff: float = DEFAULT_BACKOFF
    desc_limit: int = DESCRIPTION_CHAR_LIMIT
    max_records: int | None = None
    fetch_viewer: bool = True
    rdp_host: str = DEFAULT_RDP_HOST
    rdp_port: int = DEFAULT_RDP_PORT
    tab_actor: str | None = None
    plan: tuple[QuerySpec, ...] = DEFAULT_QUERY_PLAN
    transport: BaseTransport | None = None
    log: Any = None


def _log(options: "ScrapeOptions", message: str) -> None:
    if options.log is not None:
        try:
            options.log(message)
        except Exception:
            pass


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _display_path(path: Path) -> str:
    """Return a portable path string for run summaries (never an absolute home path)."""
    try:
        return os.path.relpath(path.resolve(), Path.cwd().resolve())
    except ValueError:
        return path.name


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _write_json(path: Path, payload: Any) -> None:
    _atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------
def _csv_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        if all(isinstance(v, (str, int, float)) for v in value):
            return "|".join(str(v) for v in value)
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return str(value)


def build_csv_rows(records: list[dict[str, Any]], viewer: dict[str, Any] | None) -> list[dict[str, str]]:
    viewer = viewer or {}
    rows: list[dict[str, str]] = []
    for rec in records:
        row: dict[str, str] = {}
        for col in CSV_COLUMNS:
            if col.startswith("viewer_"):
                value = viewer.get(col[len("viewer_"):])
            else:
                value = rec.get(col)
            row[col] = _csv_cell(value)
        rows.append(row)
    return rows


def render_csv(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def _clean(text: str | None) -> str | None:
    return " ".join((text or "").split()) if text is not None else None


def validate_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    ids = [r["id"] for r in records]
    id_counts = Counter(ids)
    duplicates = sorted(tid for tid, n in id_counts.items() if n > 1)

    def non_null_count(key: str) -> int:
        return sum(1 for r in records if r.get(key) not in (None, "", [], {}))

    required = ["id", "title", "category", "tags", "size_bytes", "seeders", "leechers", "snatched", "uploaded_at", "details_url", "download_page_or_link_pattern", "screenshot_urls"]
    missing_required: list[dict[str, Any]] = []
    for rec in records:
        missing = []
        for key in required:
            val = rec.get(key)
            if val is None or val == "":
                missing.append(key)
        if missing:
            missing_required.append({"id": rec["id"], "missing": missing})

    # Listing-vs-detail consistency (title, size_text and uploaded_at_raw are
    # expected to be identical; live counters may drift between requests).
    stable_keys = ["title", "size_text", "uploaded_at_raw"]
    mismatch_counts = {k: 0 for k in stable_keys}
    counter_drift = {k: 0 for k in ["seeders", "leechers", "snatched"]}
    mismatch_examples: list[dict[str, Any]] = []
    drift_examples: list[dict[str, Any]] = []
    compared = 0
    for rec in records:
        lst = rec.get("source_listing")
        if not lst:
            continue
        compared += 1
        for key in stable_keys:
            a, b = _clean(rec.get(key)), _clean(lst.get(key))
            if a != b:
                mismatch_counts[key] += 1
                if len(mismatch_examples) < 8:
                    mismatch_examples.append({"id": rec["id"], "field": key, "detail": a, "listing": b})
        for key in counter_drift:
            if rec.get(key) != lst.get(key):
                counter_drift[key] += 1
                if len(drift_examples) < 8:
                    drift_examples.append({"id": rec["id"], "field": key, "detail": rec.get(key), "listing": lst.get(key)})

    completeness = {key: non_null_count(key) for key in [
        "title", "category", "subcategory", "tags", "size_text", "size_bytes",
        "seeders", "leechers", "snatched", "uploaded_at", "uploaded_at_raw",
        "description_or_notes", "screenshot_urls", "uploader", "uploader_id",
        "audio_languages", "subtitle_languages", "index_metadata", "comments_count",
    ]}
    n = len(records)
    return {
        "record_count": n,
        "unique_ids": len(id_counts),
        "duplicate_ids": duplicates,
        "missing_required_fields": missing_required,
        "completeness": completeness,
        "completeness_pct": {k: (round(100.0 * v / n, 1) if n else 0.0) for k, v in completeness.items()},
        "coverage": {
            "with_description": sum(1 for r in records if r.get("description_or_notes")),
            "with_screenshots": sum(1 for r in records if r.get("screenshot_urls")),
            "with_index_metadata": sum(1 for r in records if r.get("index_metadata")),
            "with_named_uploader": sum(1 for r in records if r.get("uploader_id") is not None),
            "with_anonymous_uploader": sum(1 for r in records if r.get("uploader_anonymous")),
            "freeleech": sum(1 for r in records if r.get("freeleech")),
            "description_truncated": sum(1 for r in records if r.get("description_truncated")),
        },
        "listing_comparison": {
            "records_compared": compared,
            "stable_field_mismatches": mismatch_counts,
            "counter_drift": counter_drift,
            "mismatch_examples": mismatch_examples,
            "drift_examples": drift_examples,
        },
        "categories": dict(sorted(Counter(r.get("category") for r in records).items())),
        "subcategories_sample": sorted({r.get("subcategory") for r in records if r.get("subcategory")})[:25],
    }


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def run_scrape(options: ScrapeOptions) -> dict[str, Any]:
    started = _now_utc()
    t0 = time.monotonic()
    source_dir = Path(__file__).resolve().parent

    out_dir = safe_output_dir(options.out_dir, overwrite=options.overwrite, protected=(source_dir,))
    raw_dir = Path(options.raw_dir).expanduser().resolve() if options.raw_dir else out_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    docs_dir = Path(options.docs_dir).expanduser().resolve() if options.docs_dir else None

    created_transport = False
    transport = options.transport
    if transport is None and not options.offline:
        transport = RdpTransport(
            base_url=SITE_BASE,
            host=options.rdp_host,
            port=options.rdp_port,
            tab_actor=options.tab_actor,
            delay=options.delay,
            jitter=options.jitter,
            retries=options.retries,
            backoff=options.backoff,
        )
        created_transport = True

    client = TorrentBDClient(transport, SITE_BASE)
    cache = CachedClient(client, raw_dir, offline=options.offline)

    try:
        listing_meta: list[dict[str, Any]] = []
        query_errors: list[dict[str, Any]] = []
        candidates: dict[int, dict[str, Any]] = {}
        origins: dict[int, list[str]] = {}

        for query in options.plan:
            meta: dict[str, Any] = {
                "name": query.name,
                "page": query.page,
                "search_type": query.search_type,
                "search_key": query.search_key,
                "sort_by": query.sort_by,
                "special_filters": query.special_filters,
                "torrentcats": list(query.torrentcats),
                "tertiary_filters": list(query.tertiary_filters),
                "rows_planned": query.take,
            }
            try:
                text = cache.listing_html(query)
                parsed = parse_listing(text)
            except Exception as exc:  # keep going; partial plans are reported
                meta["error"] = f"{type(exc).__name__}: {exc}"
                query_errors.append({"query": query.name, "error": meta["error"]})
                listing_meta.append(meta)
                continue

            meta.update({
                "total_results": parsed["total_results"],
                "page_count_hint": parsed["page_count_hint"],
                "rows_returned": len(parsed["rows"]),
                "rows_planned": min(query.take, len(parsed["rows"])),
            })
            listing_meta.append(meta)
            _log(options, f"[query] {query.name}: rows={len(parsed['rows'])} total={parsed['total_results']} candidates={len(candidates)}")

            for row in parsed["rows"][: max(0, query.take)]:
                tid = row["id"]
                if tid not in candidates:
                    candidates[tid] = row
                    origins[tid] = []
                if query.name not in origins[tid]:
                    origins[tid].append(query.name)

        # Detail + description fetch per unique torrent.
        records: list[dict[str, Any]] = []
        detail_errors: list[dict[str, Any]] = []
        selected_ids = list(candidates.keys())
        if options.max_records is not None:
            selected_ids = selected_ids[: max(0, int(options.max_records))]

        consecutive_failures = 0
        for tid in selected_ids:
            try:
                detail_html = cache.detail_html(tid)
                desc_html = cache.description_html(tid)
                rec = parse_detail(detail_html, desc_html, tid, desc_limit=options.desc_limit)
            except Exception as exc:
                detail_errors.append({"id": tid, "error": f"{type(exc).__name__}: {exc}"})
                _log(options, f"[detail] FAILED id={tid}: {type(exc).__name__}: {exc}")
                consecutive_failures += 1
                if consecutive_failures >= 3:
                    detail_errors.append({"id": None, "error": "aborted detail loop after 3 consecutive failures"})
                    break
                continue
            consecutive_failures = 0
            lst = candidates[tid]
            rec["source_queries"] = origins[tid]
            rec["source_listing"] = {
                "title": lst.get("title"),
                "listing_category": lst.get("listing_category"),
                "flags": lst.get("flags") or [],
                "size_text": lst.get("size_text"),
                "uploader": lst.get("uploader"),
                "uploader_anonymous": lst.get("uploader_anonymous"),
                "uploaded_at_raw": lst.get("uploaded_at_raw"),
                "seeders": lst.get("seeders"),
                "leechers": lst.get("leechers"),
                "snatched": lst.get("snatched"),
                "download_link": lst.get("download_link"),
            }
            records.append(rec)
            _log(options, f"[detail] {len(records)}/{len(selected_ids)} id={tid} cat={rec.get('category')}/{rec.get('subcategory')} shots={len(rec.get('screenshot_urls') or [])}")

        # Authenticated viewer context (optional).
        viewer: dict[str, Any] | None = None
        viewer_error: str | None = None
        if options.fetch_viewer:
            try:
                home = cache.home_html()
                first = parse_viewer(home)
                account_html = None
                if first and first.get("user_id"):
                    try:
                        account_html = cache.account_html(first["user_id"])
                    except Exception as exc:
                        viewer_error = f"account-details fetch failed: {type(exc).__name__}: {exc}"
                viewer = parse_viewer(home, account_html) or first
            except Exception as exc:
                viewer_error = f"{type(exc).__name__}: {exc}"

        validation = validate_records(records)
        finished = _now_utc()

        query_plan_meta = []
        for m in listing_meta:
            item = {k: v for k, v in m.items() if k != "error"}
            if "error" in m:
                item["error"] = m["error"]
            query_plan_meta.append(item)

        notes = [
            "Stratified sample only: each query in query_plan contributed its first rows (see rows_planned); the site reports totals in the hundreds of thousands.",
            "Tags are derived slugs (category, subcategory, index genres/languages, audio languages, Freeleech, title quality/source/codec tokens); TorrentBD has no native torrent tag field.",
            "uploaded_at uses the site's local clock with the configured UTC offset (default +06:00); uploaded_at_raw keeps the site string. Listing relative timestamps are not used.",
            "Authenticated viewer statistics live once under `viewer` (username, rank, ratio, uploaded_bytes, downloaded_bytes, bonus_points) because one session has one viewer; they are null when no session is available.",
            "download_page_or_link_pattern is a documented URL pattern; no .torrent payloads, media files or screenshot images were downloaded by the scraper.",
            "Description text comes from the ajloaddescr.php HTML fragment; screenshots are image URLs referenced by that fragment (not fetched).",
        ]

        meta = {
            "site": SITE_BASE,
            "dataset_version": "1.0",
            "generated_at": finished,
            "scraper_version": __version__,
            "sample_only": True,
            "record_count": len(records),
            "unique_ids": validation["unique_ids"],
            "categories": validation["categories"],
            "query_plan": query_plan_meta,
            "site_totals_observed": {
                m["name"]: {"total_results": m.get("total_results"), "page_count_hint": m.get("page_count_hint")}
                for m in listing_meta if "error" not in m
            },
            "authenticated_viewer_included": viewer is not None,
            "notes": notes,
        }

        dataset = {"meta": meta, "viewer": viewer, "records": records}
        schema = build_schema(dataset)

        # ---- write outputs -------------------------------------------------
        files: dict[str, str] = {}
        _write_json(out_dir / "dataset.json", dataset)
        files["dataset.json"] = _display_path(out_dir / "dataset.json")

        csv_text = render_csv(build_csv_rows(records, viewer))
        _atomic_write_text(out_dir / "dataset.csv", csv_text)
        files["dataset.csv"] = _display_path(out_dir / "dataset.csv")

        _write_json(out_dir / "dataset.schema.json", schema)
        files["dataset.schema.json"] = _display_path(out_dir / "dataset.schema.json")

        if docs_dir is not None:
            docs_dir.mkdir(parents=True, exist_ok=True)
            _write_json(docs_dir / "dataset.schema.json", schema)
            _atomic_write_text(docs_dir / "SCHEMA.md", render_markdown(schema))
            files["docs/SCHEMA.md"] = _display_path(docs_dir / "SCHEMA.md")
            files["docs/dataset.schema.json"] = _display_path(docs_dir / "dataset.schema.json")

        summary = {
            "ok": len(records) > 0,
            "run": {
                "started_at": started,
                "finished_at": finished,
                "elapsed_seconds": round(time.monotonic() - t0, 2),
                "offline_reparse": bool(options.offline),
                "out_dir": _display_path(out_dir),
                "raw_dir": _display_path(raw_dir),
                "network_fetches": cache.network_fetches,
                "cache_hits": cache.cache_hits,
                "delay_seconds": options.delay,
                "jitter_seconds": options.jitter,
                "retries": options.retries,
                "backoff_seconds": options.backoff,
                "max_records": options.max_records,
            },
            "record_count": len(records),
            "viewer_included": viewer is not None,
            "queries": listing_meta,
            "errors": {"queries": query_errors, "records": detail_errors, "viewer": viewer_error},
            "validation": validation,
            "files": files,
        }
        _write_json(out_dir / "scrape_summary.json", summary)
        return summary
    finally:
        if created_transport and transport is not None:
            transport.close()
