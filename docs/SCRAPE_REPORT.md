# TorrentBD Scrape & Validation Report

Date: **2026-12-24** (UTC). Site examined: `https://www.torrentbd.net/` while logged in as `sample_user` (Power User). Companion documents: [`SITE_MAP.md`](SITE_MAP.md) / [`site_map.json`](site_map.json), [`SCHEMA.md`](SCHEMA.md), and the top-level [`../README.md`](../README.md).

---

## 1. Deliverables

| Path | What it is |
|---|---|
| `data/dataset.json` | 57 metadata records in the normalized structure `{meta, viewer, records}` |
| `data/dataset.csv` | Flat export (57 rows, 41 columns; lists joined with `\|`, objects as JSON, `viewer_*` repeated per row) |
| `data/dataset.schema.json`, `docs/dataset.schema.json` | Machine-readable schema (field types, nullability, descriptions, examples, CSV column list) |
| `docs/SCHEMA.md` | Human-readable schema summary, examples, nullability and edge cases |
| `data/scrape_summary.json` | Per-run stats, per-query results, validation output, recorded errors |
| `data/raw/` | 133 cached raw HTML responses (15 listing fragments, 58 detail pages, 58 description fragments, 1 home shell, 1 profile page) |
| `docs/SITE_MAP.md`, `docs/site_map.json` | Site/URL/workflow map, Kuddus filter model, AJAX inventory, SSR-vs-XHR matrix, quirks |
| `scraper/` | Modular scraper package, CLI, and offline unit tests |

---

## 2. Collection method

- **Transport:** same-origin `fetch()` executed through DevTools RDP inside an already-loaded, authenticated Firefox tab (`127.0.0.1:6000`). The tab is auto-selected (prefers a background TorrentBD tab, newest first), can be pinned with `--tab-actor` / `TBD_RDP_TAB_ACTOR`, and rotates to another TorrentBD tab if a challenge page is detected.
- **Why not plain HTTP:** direct `curl` / `requests` received **HTTP 403 Cloudflare challenge** HTML ("Just a moment..."). `RequestsTransport` is included as an optional, cookie-jar-capable backend, but it is not the working path in this environment.
- **What was fetched (live run):**
  - 15 `POST ajsearch.php` listing fragments (or replayed from cache when seeded),
  - 1 GET per selected torrent detail page (`torrents-details.php?id=<id>`),
  - 1 POST per selected torrent description (`ajloaddescr.php`, `i=<id>`),
  - 1 home shell (`index.php?initK&all`) and 1 profile page (`account-details.php?id=1000001`) for viewer statistics.
- **What was never fetched:** `.torrent` payloads (`download.php`), media files, screenshot/image binaries, tracker announces, or torrent content. Only HTML metadata and image URLs were read.
- **Pacing:** base delay `1.2 s` + random jitter `0–0.3 s` (configurable `--delay`, `--jitter`), `3` retries, exponential backoff with base `2.0 s`, and raw-response caching to avoid repeat requests. Listing rows were capped per query (`rows_planned`) to keep the sample small and stratified.

### Run history

| Run | Network fetches | Cache hits | Elapsed | Result |
|---|---|---|---|---|
| Live collection (2026-12-24, ~13:00 UTC) | **100** (50 detail GETs + 50 description POSTs) | 33 (15 listings, 8 seeded detail + 8 seeded description, home, profile) | **~193 s** | 58 candidate IDs → **57 records**; 1 banned torrent excluded |
| Final offline reparse (`--offline --overwrite`) | **0** | 133 | ~1.5 s | Identical 57 records, viewer, and meta (except `generated_at`) — the seed for `data/dataset.json` and `data/scrape_summary.json` |

The `run` block in `data/scrape_summary.json` reflects the final offline reparse (`offline_reparse: true`, `network_fetches: 0`, `cache_hits: 133`). The live run's pacing used jitter `0.3`; the shipped defaults are jitter `0.25`.

---

## 3. Sampling query plan

All 15 Kuddus queries returned rows and a total counter. Rows returned per fragment are 15; only the first `rows_planned` rows per query were selected.

| Query | Filters sent to `ajsearch.php` | Rows planned | Site total | Pages hint |
|---|---|---:|---:|---:|
| `latest_page_2` | page 2, `sortBy=time`, `special_filters=all_torrent`, no category | 4 | 618,920 | 41,262 |
| `movies` | `torrentcats[]=Movies` | 7 | 253,786 | 16,920 |
| `tv` | `torrentcats[]=TV` | 7 | 148,059 | 9,871 |
| `games` | `torrentcats[]=Games` | 5 | 47,745 | 3,183 |
| `music` | `torrentcats[]=Music` | 5 | 19,034 | 1,269 |
| `anime` | `torrentcats[]=Anime` | 5 | 59,528 | 3,969 |
| `ebooks` | `torrentcats[]=E-books` | 5 | 21,058 | 1,404 |
| `tutorials` | `torrentcats[]=Tutorials` | 5 | 30,466 | 2,032 |
| `apps_android` | `torrentcats[]=65` (Apps: Android) | 3 | 1,340 | 90 |
| `movies_4k_lossless` | `torrentcats[]=86` (Movies: Blu-Ray Lossless 4K) | 3 | 1,587 | 106 |
| `freeleech` | `tertiary_filters[]=freeleech` | 4 | 100,371 | 6,692 |
| `sports` | `torrentcats[]=48` (Sports: All) | 3 | 956 | 64 |
| `other_misc` | `torrentcats[]=40` (Other: Miscellaneous) | 3 | 5,876 | 392 |
| `documentaries` | `torrentcats[]=9` (Documentaries: All) | 3 | 9,493 | 633 |
| `cartoons` | `torrentcats[]=49` (Cartoons: All) | 3 | 1,758 | 118 |

- Planned row selections: **65**; unique candidate IDs after de-duplication: **58**; records kept: **57**.
- The live site holds **618,920 torrents across 41,262 pages of 15** at observation time. This dataset is a **stratified sample of 57**, not a crawl.
- Every query returned `total_results` and a paginator `page_count_hint`; there were **no query errors**.

---

## 4. Dataset composition

**57 records, 57 unique IDs**, 12 top-level categories, 19 distinct `category / subcategory` pairs:

| Category | Records | Subcategories observed |
|---|---:|---|
| Anime | 5 | All |
| Apps | 3 | Android |
| Cartoons | 3 | All |
| Documentaries | 3 | All |
| E-books | 5 | All (3), Comics (2) — raw labels `E-books` vs `E-Books` |
| Games | 5 | PC |
| Movies | 10 | WEBRip (4), Blu-Ray Lossless 4K (3), CAM \| TS \| DVDScr \| Pre-DVD (2), WEB-DL (1) |
| Music | 5 | Lossless (3), Video (2) |
| Other | 3 | Miscellaneous |
| Sports | 3 | All |
| TV | 7 | Episodes - 720p \| 1080p (5), Packs - 4K (1), Packs - 720p \| 1080p (1) |
| Tutorials | 5 | All |

### Coverage and field observations

| Metric | Value |
|---|---:|
| Records with description/notes | 57 / 57 |
| Records with uploader screenshots | 56 / 57 (334 URLs, 326 unique) |
| Template artwork URLs filtered out (`static.torrentbd.net`) | 41 references, 7 unique URLs |
| Records with `index_metadata` (movie/series/anime block) | 38 / 57 |
| Named uploader / anonymous uploader | 38 / 19 |
| Freeleech records | 15 / 57 |
| Seedbox uploader | 16 / 57 |
| Description truncated to 1500 chars | 18 / 57 |
| Full cleaned description length | median 750, max 26,388 chars |
| Subtitle list collapsed by the site (`more_horiz`) | 8 / 57 |
| Records with comments (`comments_count > 0`) | 5 / 57 |
| Total thanks counted | 260 |
| Total files listed (`file_count` across records) | 2,199 (only first 5 per record kept in `files_sample`) |
| Size range | 5,620,211 B (~5.4 MiB) to 81,794,072,576 B (~76.2 GiB) |
| Upload time range (site clock, +06:00) | 2020-06-04T14:21:00+06:00 to 2026-12-23T22:43:00+06:00 |
| Screenshot hosts (top) | `i.ibb.co` 152, `t3.pixhost.to` 40, `shared.akamai.steamstatic.com` 30, `i.postimg.cc` 25, `thumbs4.imgbox.com` 20, plus 10+ smaller hosts |

### Authenticated viewer block

Parsed from the home sidebar and confirmed against the profile page's exact title attributes:

| Field | Value |
|---|---|
| `username` / `rank` / `user_id` | `sample_user` / `Power User` / `1000001` |
| `ratio` | `2.0000` |
| `uploaded_bytes` (`uploaded_text`) | `1073741824` (`1.0000 GiB`) |
| `downloaded_bytes` (`downloaded_text`) | `536870912` (`0.5000 GiB`) |
| `bonus_points` (`bonus_points_text`) | `123.45` (`123.45`) |

The viewer block is stored **once** at the top level of `dataset.json`; CSV repeats it as `viewer_username`, `viewer_ratio`, `viewer_uploaded_bytes`, `viewer_downloaded_bytes`, `viewer_bonus_points`. It is `null` when scraping without an authenticated session (`--no-viewer` or unauthenticated transport).

---

## 5. Validation results

From `data/scrape_summary.json` → `validation`:

- **Uniqueness:** 57 IDs, 57 unique, `duplicate_ids: []`.
- **Required fields:** no missing required field on any record (`id`, `title`, `category`, `tags`, `size_bytes`, `seeders`, `leechers`, `snatched`, `uploaded_at`, `details_url`, `download_page_or_link_pattern`, `screenshot_urls`). `screenshot_urls` is an empty list (not missing) for one record.
- **Listing vs detail cross-check (57/57 compared):**
  - `title`, `size_text`, `uploaded_at_raw`: **0 mismatches** each.
  - Live counters drifted between the listing fetch and the detail fetch for `seeders` (11 records), `leechers` (7), `snatched` (4) — expected for an active swarm; detail values are authoritative in the record, listing values are preserved under `source_listing`.
- **Deterministic reparse:** after the parser fixes, re-running from `data/raw/` with `--offline --overwrite` reproduced identical records, viewer, and meta (modulo `generated_at`); a repeat verification produced the same.
- **Unit tests:** 16 offline tests in `scraper/tests/test_parsers.py` pass (`python3 -m unittest tests.test_parsers -v`), covering listing parsing, filter form encoding, detail/description/tag/index parsing, truncation, viewer parsing, banned-page errors, listing-vs-detail validation, CSV cell rules, and output-path safety.

---

## 6. Edge cases and how they were handled

1. **Banned torrent in listing (`1343799`).** The listing fragment for `latest_page_2` included ID 1343799 (Freeleech BluRay remux). Its detail page returned HTTP 200 with `<title>Error - TorrentBD</title>` and `Torrent has been banned.`; its `ajloaddescr.php` fragment still returned 200 HTML. The parser raises a clear error with page title + message, the record is excluded, and the run records it under `errors.records` (57 of 58 candidates kept). This is the only record-level error.
2. **Description is not in SSR HTML.** `#description` on the detail page is only a spinner; the scraper fetches the `ajloaddescr.php` fragment. The cleaned text drops the hidden duplicate MediaInfo raw block (`bbcc-cspoilerblock miraw`), the "View raw" control, scripts/styles, and collapses whitespace at block boundaries. Plot from the index metadata block is prepended when present.
3. **Static template images vs uploader screenshots.** Seven `static.torrentbd.net` image URLs repeated 41 times across unrelated uploads (site/uploader template separators) were moved to `description_template_images`; `screenshot_urls` contains only uploader/third-party images (326 unique). Smiley images (`/images/smilies/`) are excluded.
4. **Category casing and subcategory labels.** The site mixes `E-books / All` and `E-Books / Comics`, and uses `All` literally for several categories. `category` is canonicalized (`E-books`), `subcategory` is kept as shown, and `category_raw` keeps the full raw Category string (e.g. `E-Books / Comics`).
5. **Size bytes.** `size_text` is the displayed string; `size_bytes` uses the exact integer from the detail page's `var size = N;` script, falling back to binary-unit conversion only if absent. This avoids rounding drift from GiB display strings.
6. **Timestamps.** Site clocks carry no zone. `uploaded_at` and `approved_at` are ISO-8601 with `+06:00` (inferred by comparing the site clock with UTC; configurable via `TBD_SITE_TZ_OFFSET_HOURS`); the raw strings are preserved in `uploaded_at_raw` / `approved_at_raw`. Relative listing text ("42m ago") is never parsed.
7. **Truncated subtitles.** Long subtitle lists are collapsed behind `more_horiz`; `subtitle_languages_truncated=true` flags the 8 affected records so consumers know the list is partial.
8. **Anonymous uploaders.** 19 records have `uploader: "Anonymous"`, `uploader_id: null`, `uploader_anonymous: true`.
9. **Tags are derived.** TorrentBD has no native torrent tag field. `tags` is a deduplicated, order-preserving list of lowercase slugs built from category/subcategory, index genres and languages, audio languages, `freeleech`, and quality/source/codec tokens in the title; placeholder values (`all`, `n-a`, `na`, `none`, `unknown`, `null`) are skipped.
10. **No MediaInfo raw dump.** Full raw MediaInfo duplication is removed from `description_or_notes`; `description_clean_length` records the cleaned length before truncation so consumers can tell how much was cut.

---

## 7. Auth, rendering, anti-bot and rate-limit findings (summary)

- **Auth:** cookie-based PHP session. Every mapped page was seen authenticated. `login.php` and `register.php` returned **404** while authenticated, so the guest/login/register flow is **unmapped**; verify logged-out behavior separately before building login UI.
- **Cloudflare:** plain HTTP clients get **403 + challenge HTML**. Same-origin browser `fetch()` through the authenticated Firefox DevTools session works (HTTP 200). The transport detects challenge pages and rotates tabs/retries with backoff; on exhaustion it reports an error instead of storing challenge HTML as data.
- **Rendering split:** listing rows come from `POST ajsearch.php` (HTML fragment) on shell pages; detail pages are mostly SSR but description, comments, peers, and swarm attributes are XHR. See the SSR-vs-XHR matrix in [`SITE_MAP.md`](SITE_MAP.md#12-ssr-vs-jsxhr-dependency-matrix).
- **Rate limits:** no HTTP 429 or rate-limit page was observed across ~115 paced requests (1.2 s base + up to 0.3 s jitter, ~193 s live run). This is an observation, **not** a published limit. The scraper defaults to ≥1 s spacing, low sample counts, retries with backoff, and cache-first behavior.

---

## 8. Limitations and gaps

| Gap | Detail |
|---|---|
| Sample only | 57 of 618,920 torrents (41,262 pages); no full/partial bulk crawl was attempted by design. |
| No payloads | `.torrent` files, media, and images were intentionally not downloaded; download links are recorded only as `download.php?id=<id>` patterns. |
| No guest flow | `login.php` / `register.php` 404s while authenticated; logged-out scraping and login are unverified. |
| No native tags | Dataset `tags` are derived; documented as such in schema and meta notes. |
| Cloudflare dependence | Live collection needs an authenticated browser session reachable via RDP; `RequestsTransport` is untested against a passing challenge and will likely fail from data-center IPs. |
| Non-torrent search types | Movies/series/forums/FAQ/users Kuddus searches were smoke-tested during exploration (e.g. 52,497 movie index titles, 14,585 series) but only torrent search types feed the dataset. |
| Interactive data not collected | Comments bodies, peers lists, shoutbox, swarm-speed JSON, and per-file hashes are not in the dataset (only `comments_count`, `thanks_count`, file names/sizes sample). |
| Timezone inferred | UTC+06:00 is inferred from clock comparison and configurable; not stated in site HTML. |
| Banned/invalid listings | Listing rows may point to banned torrents; the scraper excludes them and reports them in `errors.records`. |

---

## 9. Reproduce / verify

```bash
cd scraper

# Offline tests (no network)
python3 -m unittest tests.test_parsers -v

# Reparse cached raw HTML (no network; reproduces shipped dataset)
python3 scrape.py --out-dir ../data --docs-dir ../docs --offline --overwrite --quiet

# Live collection (requires authenticated Firefox with DevTools RDP on 127.0.0.1:6000)
python3 scrape.py --out-dir ../data --docs-dir ../docs --overwrite \
  --delay 1.2 --jitter 0.3 --retries 3 --backoff 2.0
```

Quick verification:

```bash
python3 - <<'PY'
import json, csv
d = json.load(open("../data/dataset.json"))
assert len(d["records"]) == 57 == len({r["id"] for r in d["records"]})
rows = list(csv.DictReader(open("../data/dataset.csv")))
assert len(rows) == 57 and len(rows[0]) == 41
s = json.load(open("../data/scrape_summary.json"))
assert s["validation"]["duplicate_ids"] == [] and s["validation"]["missing_required_fields"] == []
print("ok", d["meta"]["record_count"], d["meta"]["categories"])
PY
```

**Handling note:** `data/raw/` holds raw HTML captured from an authenticated browser session (including a profile page). Treat that folder as session-scoped research material and review it before publishing; the normalized dataset itself contains only the metadata fields listed in `SCHEMA.md`.
