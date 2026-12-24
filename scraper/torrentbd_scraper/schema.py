"""Dataset schema: field definitions, observed examples and Markdown docs.

The schema is emitted next to the dataset (``dataset.schema.json``) so an app
built in Google AI Studio can validate or map records without guessing types.
"""
from __future__ import annotations

from typing import Any

SCHEMA_VERSION = "1.0"

CONVENTIONS = [
    "Sample, not exhaustive: records are a stratified sample of the live site (hundreds of thousands of torrents exist).",
    "uploaded_at is ISO-8601 with the site's local UTC offset (default +06:00, configurable with TBD_SITE_TZ_OFFSET_HOURS); the original clock string is kept in uploaded_at_raw. Listing relative times are never used.",
    "size_text is the human-readable string shown on the detail page (e.g. '4.59 GiB'); size_bytes is the exact integer parsed from the page's `var size = <bytes>;` JavaScript, falling back to converting size_text.",
    "tags is NOT a native TorrentBD upload field. It is a derived list of normalized slugs from category/subcategory, movie/series/anime genres and original languages, audio languages, a Freeleech flag, and quality/source/codec tokens found in the title.",
    "download_page_or_link_pattern is only the documented URL pattern from the detail page's download button; the scraper never requests .torrent payloads or media.",
    "category is normalized to canonical top-level labels (the site mixes 'E-books: All' and 'E-Books: Comics'); category_raw keeps the site's exact label. Known labels: Movies, TV, Games, Music, Anime, E-books, Tutorials, Apps, Sports, Other, Documentaries, Cartoons.",
    "Authenticated fields (username, ratio, uploaded_bytes, downloaded_bytes, bonus_points) describe the single logged-in viewer session and live once in the top-level `viewer` object rather than on every record. They are null/absent when scraping without a session.",
    "description_or_notes combines the media plot (when the detail page has an index metadata block) and the sanitized description HTML loaded from ajloaddescr.php; it is truncated to the configured character limit (1500 by default) and the full sanitized length is stored in description_clean_length.",
    "screenshot_urls lists uploader-provided description images and excludes images hosted on static.torrentbd.net: those are the site's own description template/separator artwork (a handful of URLs reused across many uploads) and are kept separately in description_template_images. Images are referenced by URL only and are never downloaded by the scraper.",
    "seeders/leechers/snatched come from the detail page. source_listing keeps the values seen on the listing page at listing-fetch time; small drift between listing and detail counts is expected for fast-moving torrents.",
]

META_FIELDS = [
    {"name": "site", "json_type": "string", "nullable": False, "description": "Site base URL.", "source": "constant"},
    {"name": "dataset_version", "json_type": "string", "nullable": False, "description": "Dataset format version.", "source": "constant"},
    {"name": "generated_at", "json_type": "string", "nullable": False, "description": "UTC timestamp when the dataset was assembled.", "source": "derived"},
    {"name": "scraper_version", "json_type": "string", "nullable": False, "description": "Version of the scraper package.", "source": "constant"},
    {"name": "sample_only", "json_type": "boolean", "nullable": False, "description": "Always true: this is a small stratified sample, not a full-site crawl.", "source": "constant"},
    {"name": "record_count", "json_type": "integer", "nullable": False, "description": "Number of records in this dataset.", "source": "derived"},
    {"name": "categories", "json_type": "object", "nullable": False, "description": "Count of records per top-level category.", "source": "derived"},
    {"name": "query_plan", "json_type": "array<object>", "nullable": False, "description": "Per-query results: filters submitted to ajsearch.php, total_results and page_count_hint reported by the site for that query, and sampled row count.", "source": "ajsearch.php HTML fragment"},
    {"name": "site_totals_observed", "json_type": "object", "nullable": False, "description": "Mapping of query name -> {total_results, page_count_hint} observed live.", "source": "ajsearch.php HTML fragment"},
    {"name": "notes", "json_type": "array<string>", "nullable": False, "description": "Methodology and caveat notes (tags, timezone, auth, download policy).", "source": "constant"},
]

VIEWER_FIELDS = [
    {"name": "username", "json_type": "string", "nullable": True, "description": "Logged-in viewer's username.", "source": "sidebar card / account-details page"},
    {"name": "rank", "json_type": "string", "nullable": True, "description": "Viewer class/rank label (e.g. 'Power User').", "source": "sidebar card / account-details page"},
    {"name": "user_id", "json_type": "integer", "nullable": True, "description": "Numeric user ID parsed from account-details.php?id=.", "source": "home top-bar account link"},
    {"name": "ratio", "json_type": "number", "nullable": True, "description": "Upload/download ratio, exact value from the account-details title attribute.", "source": "account-details.php Title='Ratio: ...'"},
    {"name": "uploaded_bytes", "json_type": "integer", "nullable": True, "description": "Total uploaded bytes.", "source": "account-details.php Title='Total Upload: ...' / sidebar"},
    {"name": "downloaded_bytes", "json_type": "integer", "nullable": True, "description": "Total downloaded bytes.", "source": "account-details.php Title='Total Download: ...' / sidebar"},
    {"name": "bonus_points", "json_type": "number", "nullable": True, "description": "Seedbonus balance (site currency).", "source": "account-details.php Title='Seedbonus: ...' / sidebar"},
    {"name": "uploaded_text", "json_type": "string", "nullable": True, "description": "Uploaded total as displayed (e.g. '1.0000 GiB').", "source": "account-details.php"},
    {"name": "downloaded_text", "json_type": "string", "nullable": True, "description": "Downloaded total as displayed (e.g. '0.5000 GiB').", "source": "account-details.php"},
    {"name": "bonus_points_text", "json_type": "string", "nullable": True, "description": "Seedbonus as compactly displayed (e.g. '123.45').", "source": "account-details.php"},
]

RECORD_FIELDS = [
    {"name": "id", "json_type": "integer", "nullable": False, "description": "Torrent ID (primary key); also the torrents-details.php?id= and download.php?id= parameter.", "source": "listing/detail links"},
    {"name": "title", "json_type": "string", "nullable": False, "description": "Torrent release name.", "source": "detail .content-title h6"},
    {"name": "category", "json_type": "string", "nullable": False, "description": "Canonical top-level category (Movies, TV, Games, Music, Anime, E-books, Tutorials, Apps, Sports, Other, Documentaries, Cartoons); case variants from the site are normalized (e.g. both 'E-books' and 'E-Books' map to 'E-books').", "source": "detail table Category row (left of ' / ')"},
    {"name": "category_raw", "json_type": "string", "nullable": True, "description": "Exact top-level category label as shown by the site (e.g. 'E-Books' for Comics uploads, 'E-books' for All), or the full Category text when no ' / ' separator exists.", "source": "detail table Category row"},
    {"name": "subcategory", "json_type": "string", "nullable": True, "description": "Second-level category as shown on the site (e.g. 'WEBRip', 'PC', 'Episodes - 720p | 1080p', 'Blu-Ray Lossless 4K', 'All'). The same spelling/casing as the site; null when the category row has no ' / ' separator.", "source": "detail table Category row (right of ' / ')"},
    {"name": "tags", "json_type": "array<string>", "nullable": False, "description": "Derived lowercase slugs (see conventions: not a native site field). Deduplicated, order preserved.", "source": "derived from category, subcategory, genres, languages, freeleech and title tokens"},
    {"name": "size_text", "json_type": "string", "nullable": True, "description": "Human-readable torrent size as displayed (e.g. '4.59 GiB').", "source": "detail table Size row"},
    {"name": "size_bytes", "json_type": "integer", "nullable": True, "description": "Exact size in bytes.", "source": "detail page JavaScript `var size = N;` (fallback: parse size_text)"},
    {"name": "seeders", "json_type": "integer", "nullable": True, "description": "Current seeders count at detail fetch time.", "source": "detail inline-item[data-tooltip='Seeders']"},
    {"name": "leechers", "json_type": "integer", "nullable": True, "description": "Current leechers count at detail fetch time.", "source": "detail inline-item[data-tooltip='Leechers']"},
    {"name": "snatched", "json_type": "integer", "nullable": True, "description": "Times completed / snatched count.", "source": "detail inline-item[data-tooltip='Times Completed']"},
    {"name": "uploaded_at", "json_type": "string", "nullable": True, "description": "Upload timestamp in ISO-8601 with site-local offset (e.g. '2026-12-23T22:43:00+06:00'). Null if the date row cannot be parsed.", "source": "detail table Uploaded row (before ', by')"},
    {"name": "uploaded_at_raw", "json_type": "string", "nullable": True, "description": "Original site clock string (e.g. '2026-12-23 10:43 PM').", "source": "detail table Uploaded row"},
    {"name": "details_url", "json_type": "string", "nullable": False, "description": "Canonical detail page URL.", "source": "constructed from id"},
    {"name": "download_page_or_link_pattern", "json_type": "string", "nullable": False, "description": "Documented download URL pattern (download.php?id=<id>). The scraper records the pattern only and never requests the payload.", "source": "detail #dl-btn href / listing download icon"},
    {"name": "description_or_notes", "json_type": "string", "nullable": True, "description": "Plot (if present) plus cleaned description text (MediaInfo raw duplicate and 'View raw' control removed), truncated to the configured limit.", "source": "ajloaddescr.php HTML + index metadata Plot"},
    {"name": "screenshot_urls", "json_type": "array<string>", "nullable": False, "description": "Absolute uploader-provided image URLs found in the description HTML (smilies and static.torrentbd.net template artwork excluded), deduplicated in document order; empty list when there are none.", "source": "ajloaddescr.php <img src>"},
    {"name": "description_template_images", "json_type": "array<string>", "nullable": False, "description": "Description artwork hosted on static.torrentbd.net. These repeat across unrelated uploads (separator/header images from uploader templates), so they are not treated as screenshots.", "source": "ajloaddescr.php <img src> on static.torrentbd.net"},
    {"name": "freeleech", "json_type": "boolean", "nullable": False, "description": "True when the detail page shows the Freeleech disclaimer/icon.", "source": "detail #fl-disclaimer or free.gif icon"},
    {"name": "uploader", "json_type": "string", "nullable": True, "description": "Uploader username, or literal 'Anonymous'.", "source": "detail table Uploaded row"},
    {"name": "uploader_id", "json_type": "integer", "nullable": True, "description": "Uploader numeric user ID when the uploader link is shown; null for Anonymous.", "source": "detail table Uploaded row account-details.php link"},
    {"name": "uploader_anonymous", "json_type": "boolean", "nullable": False, "description": "True when the upload row says Anonymous (also true when uploader_id is null because the row is anonymous).", "source": "detail table Uploaded row"},
    {"name": "uploader_reputation", "json_type": "integer", "nullable": True, "description": "Uploader reputation counter; null when not present.", "source": "detail #repu-counter"},
    {"name": "seedbox_uploader", "json_type": "boolean", "nullable": False, "description": "True when the upload row carries the SeedBox torrent icon.", "source": "detail table Uploaded row seedbox image"},
    {"name": "audio_languages", "json_type": "array<string>", "nullable": True, "description": "Audio/language badges (language names) shown in the Language/Audio row. Null when the row has none.", "source": "detail table Language or Audio row img[data-tippy-content]"},
    {"name": "subtitle_languages", "json_type": "array<string>", "nullable": True, "description": "Subtitle language badges shown on the page (the site itself may show only a few). Null when none.", "source": "detail table Subtitle row img[data-tippy-content]"},
    {"name": "subtitle_languages_truncated", "json_type": "boolean", "nullable": False, "description": "True when the Subtitle cell shows the more_horiz indicator, i.e. subtitle_languages is an incomplete list.", "source": "detail table Subtitle row"},
    {"name": "views", "json_type": "integer", "nullable": True, "description": "View count shown in the Stats row.", "source": "detail table Stats row visibility icon"},
    {"name": "seedbonus_gifted", "json_type": "integer", "nullable": True, "description": "Seedbonus gifted count shown in the Stats row; null when absent.", "source": "detail table Stats row gift counter"},
    {"name": "last_active_text", "json_type": "string", "nullable": True, "description": "Raw 'Last Active' text if the row is rendered (often missing/'-').", "source": "detail table Last Active row"},
    {"name": "approved_at_raw", "json_type": "string", "nullable": True, "description": "Raw 'Approved' text if the row is rendered.", "source": "detail table Approved row"},
    {"name": "approved_at", "json_type": "string", "nullable": True, "description": "Parsed ISO-8601 approval time if present and parseable.", "source": "detail table Approved row"},
    {"name": "comments_count", "json_type": "integer", "nullable": True, "description": "Number of comments shown in the comments counter; 0 when shown empty.", "source": "detail #comments-counter"},
    {"name": "thanks_count", "json_type": "integer", "nullable": False, "description": "Number of users listed in the thanks container.", "source": "detail #thanks-container spans"},
    {"name": "file_count", "json_type": "integer", "nullable": False, "description": "Number of files listed in the detail file table.", "source": "detail #files table tbody tr"},
    {"name": "files_sample", "json_type": "array<object>", "nullable": False, "description": "First five file rows: {name, size_text}. Truncated to keep records small.", "source": "detail #files table tbody tr"},
    {"name": "index_metadata", "json_type": "object", "nullable": True, "description": "Movie/series/anime index block (null for other categories): index_title, year, index_url, genres, languages, ratings[], imdb_id, imdb_rating, poster_url, details{Premiered, Seasons, Show Status, Platform, Network, Director, Writer, Stars, Plot, ...}, plot.", "source": "detail .mimtb-container"},
    {"name": "description_clean_length", "json_type": "integer", "nullable": False, "description": "Length of the full cleaned description (before truncation).", "source": "derived"},
    {"name": "description_truncated", "json_type": "boolean", "nullable": False, "description": "True when description_or_notes was truncated to the character limit.", "source": "derived"},
    {"name": "source_queries", "json_type": "array<string>", "nullable": False, "description": "Names of the sampling queries whose listing rows included this torrent.", "source": "scrape plan"},
    {"name": "source_listing", "json_type": "object", "nullable": True, "description": "Listing snapshot: {title, listing_category, flags, size_text, uploader, uploader_anonymous, uploaded_at_raw, seeders, leechers, snatched, download_link}. Useful for validating listing UI fields against the detail record.", "source": "ajsearch.php listing row (first query that returned the torrent)"},
]

CSV_COLUMNS = [
    "id", "title", "category", "category_raw", "subcategory", "tags", "size_text", "size_bytes",
    "seeders", "leechers", "snatched", "uploaded_at", "uploaded_at_raw",
    "details_url", "download_page_or_link_pattern", "description_or_notes",
    "screenshot_urls", "description_template_images", "freeleech", "uploader", "uploader_id", "uploader_anonymous",
    "uploader_reputation", "seedbox_uploader", "audio_languages", "subtitle_languages",
    "subtitle_languages_truncated", "views", "seedbonus_gifted", "comments_count",
    "thanks_count", "file_count", "files_sample", "index_metadata",
    "description_clean_length", "description_truncated",
    "viewer_username", "viewer_ratio", "viewer_uploaded_bytes", "viewer_downloaded_bytes",
    "viewer_bonus_points",
]


def _example_for(value: Any, max_len: int = 88) -> Any:
    if isinstance(value, str):
        return value if len(value) <= max_len else value[: max_len - 1] + "…"
    if isinstance(value, list):
        head = [_example_for(v, 40) for v in value[:3]]
        if len(value) > 3:
            head.append(f"…(+{len(value) - 3})")
        return head
    if isinstance(value, dict):
        keys = list(value.keys())
        return {k: _example_for(value[k], 50) for k in keys[:6]}
    return value


def _first_examples(records: list[dict[str, Any]], fields: list[dict[str, Any]]) -> None:
    for field in fields:
        name = field["name"]
        example = None
        seen = False
        for rec in records:
            val = rec.get(name)
            if val is None or val == [] or val == {}:
                continue
            example = _example_for(val)
            seen = True
            break
        field["example"] = example if seen else None


def build_schema(dataset: dict[str, Any]) -> dict[str, Any]:
    from datetime import datetime, timezone

    records = dataset.get("records") or []
    viewer = dataset.get("viewer") or {}
    meta = dataset.get("meta") or {}

    record_fields = [dict(f) for f in RECORD_FIELDS]
    viewer_fields = [dict(f) for f in VIEWER_FIELDS]
    meta_fields = [dict(f) for f in META_FIELDS]
    _first_examples(records, record_fields)
    _first_examples([viewer] if viewer else [], viewer_fields)
    _first_examples([meta] if meta else [], meta_fields)

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "title": "TorrentBD metadata sample dataset",
        "description": (
            "Normalized metadata for a stratified sample of torrents from https://www.torrentbd.net/. "
            "Records combine HTML-scraped listing rows (ajsearch.php) with server-rendered detail pages, "
            "AJAX description fragments (ajloaddescr.php), and optional authenticated viewer statistics."
        ),
        "conventions": CONVENTIONS,
        "structure": {
            "type": "object",
            "required": ["meta", "viewer", "records"],
            "properties": {
                "meta": {"type": "object", "description": "Dataset-level metadata; see meta_fields."},
                "viewer": {"type": "object|null", "description": "Authenticated viewer stats (optional); see viewer_fields."},
                "records": {"type": "array<object>", "description": "Torrent records; see record_fields."},
            },
        },
        "meta_fields": meta_fields,
        "viewer_fields": viewer_fields,
        "record_fields": record_fields,
        "field_order": [f["name"] for f in RECORD_FIELDS],
        "csv_columns": CSV_COLUMNS,
    }


def _md_table(fields: list[dict[str, Any]]) -> str:
    lines = ["| Field | JSON type | Nullable | Description | Example |", "|---|---|---|---|---|"]
    for f in fields:
        example = f.get("example")
        if isinstance(example, (list, dict)):
            import json

            ex = "`" + json.dumps(example, ensure_ascii=False) + "`"
        elif example is None:
            ex = "—"
        else:
            ex = "`" + str(example).replace("|", "\\|").replace("`", "'") + "`"
        if len(ex) > 150:
            ex = ex[:147] + "…`"
        desc = f["description"].replace("|", "\\|")
        lines.append(f"| `{f['name']}` | {f['json_type']} | {'yes' if f['nullable'] else 'no'} | {desc} | {ex} |")
    return "\n".join(lines)


def render_markdown(schema: dict[str, Any]) -> str:
    parts = [
        "# TorrentBD Dataset Schema",
        "",
        f"Schema version **{schema['schema_version']}** — generated {schema['generated_at']}.",
        "",
        schema["description"],
        "",
        "## Conventions & edge cases",
        "",
    ]
    parts += [f"- {c}" for c in schema["conventions"]]
    parts += [
        "",
        "## Dataset structure",
        "",
        "```json",
        '{ "meta": { ... }, "viewer": { ... } | null, "records": [ { ... }, ... ] }',
        "```",
        "",
        "## Record fields",
        "",
        _md_table(schema["record_fields"]),
        "",
        "## Viewer fields (optional, authenticated session)",
        "",
        "`viewer` is `null` for unauthenticated runs. The five requested authenticated fields are "
        "`username`, `ratio`, `uploaded_bytes`, `downloaded_bytes`, `bonus_points`; the remaining fields "
        "keep the original display strings and the numeric user ID.",
        "",
        _md_table(schema["viewer_fields"]),
        "",
        "## Meta fields",
        "",
        _md_table(schema["meta_fields"]),
        "",
        "## CSV export (`dataset.csv`)",
        "",
        "Flat columns:",
        "",
        "`" + "`, `".join(schema["csv_columns"]) + "`",
        "",
        "Encoding rules for the flat CSV:",
        "",
        "- Lists of strings (`tags`, `screenshot_urls`, language lists) are joined with `|`.",
        "- Objects (`index_metadata`, `files_sample`) are serialized as compact JSON strings; `source_queries` and `source_listing` are JSON-only provenance fields and are omitted from the CSV.",
        "- Booleans are `true`/`false`; missing values are empty cells.",
        "- The authenticated viewer columns (`viewer_*`) repeat the single session viewer on every row.",
        "",
        "## Parsing / nullability notes",
        "",
        "- `subcategory` may be `null` when the detail row shows only a top-level category (no ` / `).",
        "- `size_bytes` prefers the exact `var size = N;` value in the detail page markup; when that is absent it falls back to a binary-unit conversion of `size_text` (1 GiB = 1024³ bytes).",
        "- `seeders`, `leechers`, `snatched`, `views`, `comments_count` may legitimately be `0`; `null` only means the element was absent.",
        "- `subtitle_languages` can be incomplete: `subtitle_languages_truncated=true` means the page itself collapses the list.",
        "- `description_or_notes` may be `null` when neither a plot nor a description exists; `description_truncated=true` means it was cut to the configured limit.",
        "- `uploader_id` is `null` for Anonymous uploads (`uploader_anonymous=true`).",
        "- `index_metadata` is only present for movie/series/anime-style entries that display the media index block.",
        "- HTTP timestamps on the site are clock times without an offset; the dataset attaches the configured site UTC offset so consumers can re-render in any timezone.",
        "",
    ]
    return "\n".join(parts) + "\n"
