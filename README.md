# TorrentBD Metadata Analysis Package

A research package for `https://www.torrentbd.net/`: site/workflow map, normalized metadata sample, schema documentation, and a clean modular scraper that **only reads HTML metadata** (never `.torrent` payloads, media, or screenshots). Built to feed an Android app and to be used with Google AI Studio / Gemini.

> **Sample, not a crawl.** The site reported **618,920 torrents across 41,262 pages** when inspected; this package contains a stratified **57-record sample** across 12 categories. See [`docs/SCRAPE_REPORT.md`](docs/SCRAPE_REPORT.md) for methodology, validation, and gaps.

---

## 1. What's in this repository

```
torrentbd-analysis/
├── README.md                      ← you are here
├── data/
│   ├── dataset.json               # {meta, viewer, records[57]} — primary dataset
│   ├── dataset.csv                # flat export: 57 rows × 41 columns
│   ├── dataset.schema.json        # machine-readable schema
│   ├── scrape_summary.json        # run stats, query plan, validation, errors
│   └── raw/                       # 133 cached HTML responses (see sensitivity note)
├── docs/
│   ├── SITE_MAP.md                # human-readable site/workflow map
│   ├── site_map.json              # machine-readable site map (URLs, filters, endpoints)
│   ├── SCHEMA.md                  # dataset schema, types, nullability, examples
│   ├── dataset.schema.json        # copy of schema for docs consumers
│   └── SCRAPE_REPORT.md           # run report, validation, quirks, gaps
└── scraper/
    ├── scrape.py                  # CLI entry point
    ├── requirements.txt
    ├── torrentbd_scraper/
    │   ├── config.py              # defaults, query plan, safe output paths, env vars
    │   ├── rdp.py                 # minimal Firefox DevTools RDP client
    │   ├── transport.py           # RdpTransport (default) + optional RequestsTransport
    │   ├── client.py              # endpoint builders (ajsearch.php, detail, ajloaddescr.php…)
    │   ├── cache.py               # raw HTML cache + offline mode
    │   ├── parsers.py             # listing/detail/description/viewer parsers
    │   ├── schema.py              # record/viewer/meta field definitions + schema renderer
    │   └── scraper.py             # orchestration, validation, JSON/CSV/schema writers
    └── tests/test_parsers.py      # 16 offline unit tests
```

**Sensitive material:** `data/raw/` contains raw HTML captured from an authenticated browser session (including a profile page). Treat it as session-scoped research material and review before sharing. The normalized `data/dataset.json` contains only the fields documented in [`docs/SCHEMA.md`](docs/SCHEMA.md).

---

## 2. Quick start

### Inspect the shipped dataset (no dependencies)

```bash
python3 - <<'PY'
import json, csv
d = json.load(open("data/dataset.json"))
print(d["meta"]["record_count"], "records;", d["meta"]["categories"])
print("viewer:", d["viewer"]["username"], "ratio", d["viewer"]["ratio"])
r = d["records"][0]
print(r["id"], r["title"], r["category"], "/", r["subcategory"])
print("csv rows:", sum(1 for _ in csv.DictReader(open("data/dataset.csv"))))
PY
```

### Install and run the scraper

```bash
pip install -r scraper/requirements.txt   # lxml only

cd scraper

# 1) Offline reparse from cached raw HTML — zero network traffic
python3 scrape.py --out-dir ../data --docs-dir ../docs --offline --overwrite

# 2) Offline unit tests
python3 -m unittest tests.test_parsers -v

# 3) Live sample (requires an already-logged-in Firefox with DevTools RDP on 127.0.0.1:6000)
python3 scrape.py --out-dir ../data --docs-dir ../docs --overwrite \
  --delay 1.2 --jitter 0.3 --retries 3 --backoff 2.0

# Show the sampling query plan without fetching anything
python3 scrape.py --list-plan
```

### CLI options

| Option | Default | Meaning |
|---|---|---|
| `--out-dir` | `../data` | Output directory for `dataset.json/.csv/.schema.json/scrape_summary.json` |
| `--raw-dir` | `<out-dir>/raw` | Raw HTML cache directory |
| `--docs-dir` | none | If set, also writes `SCHEMA.md` and `dataset.schema.json` there |
| `--offline` | off | Parse cache only; **no network**; fails if a required cached response is missing |
| `--overwrite` | off | Required to replace an existing dataset in `--out-dir` |
| `--delay` | `1.2` | Base delay between requests (seconds) |
| `--jitter` | `0.25` | Random extra delay `0..jitter` seconds |
| `--retries` | `3` | Retry attempts per request |
| `--backoff` | `2.0` | Exponential backoff base (seconds) |
| `--desc-limit` | `1500` | Max characters in `description_or_notes` |
| `--max-records` | none | Cap detail records fetched (quick runs) |
| `--no-viewer` | off | Skip home/profile fetch; `viewer` becomes `null` |
| `--rdp-host` / `--rdp-port` | `127.0.0.1` / `6000` | Firefox DevTools RDP endpoint |
| `--tab-actor` | auto | Pin a specific RDP tab actor |
| `--list-plan` | — | Print the query plan and exit |
| `--quiet` | off | Suppress per-step progress lines |

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `TBD_DELAY` | `1.2` | Base delay between requests |
| `TBD_JITTER` | `0.25` | Jitter seconds |
| `TBD_RETRIES` | `3` | Retry attempts |
| `TBD_BACKOFF` | `2.0` | Backoff base seconds |
| `TBD_DESC_LIMIT` | `1500` | Description character limit |
| `TBD_SITE_TZ_OFFSET_HOURS` | `6` | Site clock offset for ISO-8601 timestamps |
| `TBD_RDP_HOST` / `TBD_RDP_PORT` | `127.0.0.1` / `6000` | Firefox RDP endpoint |
| `TBD_RDP_TAB_ACTOR` | unset | Pin a tab actor (same as `--tab-actor`) |

---

## 3. How the scraper works

1. **Sampling plan** (`config.DEFAULT_QUERY_PLAN`): 15 Kuddus queries — every major category, numeric-only subcategories (Apps Android `65`, Movies 4K Lossless `86`, Sports `48`, Other `40`, Documentaries `9`, Cartoons `49`), a second listing page, and a Freeleech filter — selecting only the first 3–7 rows of each 15-row fragment. 65 planned rows → 58 unique candidates → 57 records.
2. **Listing:** `POST ajsearch.php` (Kuddus form encoded by `client.listing_form`) returns an HTML fragment with `.kuddus-results-counter`, 15-row `table.kuddus-torrents-table`, and paginator page count.
3. **Detail:** `GET torrents-details.php?id=<id>` is mostly server-rendered (title, counters, `table.torrent-info`, `div.mimtb-container` index block, files, thanks, download link).
4. **Description:** `POST ajloaddescr.php` with `i=<id>` (the detail page's `#description` is only a spinner). Cleaned; MediaInfo raw duplicate removed; uploader images separated from `static.torrentbd.net` template artwork.
5. **Viewer (optional):** home sidebar + `account-details.php?id=<uid>` for exact ratio/upload/download/bonus values.
6. **Parse & validate:** `parsers.py` builds records; `validate_records()` checks unique IDs, required fields, coverage, and listing-vs-detail consistency (counter drift is reported, not treated as an error).
7. **Write:** atomic writes of JSON/CSV/schema/summary; every raw response is cached under `data/raw/` and reused on later runs or `--offline` reparses.

**Transport:** the default `RdpTransport` runs same-origin `fetch()` inside an authenticated Firefox tab via DevTools RDP, because direct HTTP receives Cloudflare's 403 challenge. It auto-picks a TorrentBD tab (background tab preferred, newest first), rotates tabs on challenge, retries with exponential backoff, and throttles every request with delay + jitter. `RequestsTransport` exists for programmatic use with a Netscape cookie jar but is not the validated path.

**Safety rails:**
- Never fetches `download.php` (the `.torrent` payload is likely passkey-bound; treat it as a credential), media files, or screenshot binaries.
- `safe_output_dir()` refuses `/`, `$HOME`, and the source package directory, and requires `--overwrite` to replace an existing dataset.
- `--offline` performs zero network requests.
- Retries, backoff, small sample caps, and cache-first behavior keep request volume tiny (the live run made 100 HTML requests total at ~193 s).

See [`docs/SITE_MAP.md`](docs/SITE_MAP.md) for the full URL/filter/AJAX inventory and [`docs/SCRAPE_REPORT.md`](docs/SCRAPE_REPORT.md) for the run report, validation numbers, edge cases, and gaps.

---

## 4. Dataset at a glance

- **Structure:** `{ "meta": {...}, "viewer": {...}|null, "records": [ {...} × 57 ] }`.
- **Per-record fields (41 keys in JSON):** `id, title, category, category_raw, subcategory, tags, size_text, size_bytes, seeders, leechers, snatched, uploaded_at, uploaded_at_raw, details_url, download_page_or_link_pattern, description_or_notes, screenshot_urls, description_template_images, freeleech, uploader, uploader_id, uploader_anonymous, uploader_reputation, seedbox_uploader, audio_languages, subtitle_languages, subtitle_languages_truncated, views, seedbonus_gifted, last_active_text, approved_at_raw, approved_at, comments_count, thanks_count, file_count, files_sample, index_metadata, description_clean_length, description_truncated, source_queries, source_listing`.
- **Viewer block:** `username`, `rank`, `user_id`, `ratio`, `uploaded_bytes`, `downloaded_bytes`, `bonus_points`, `uploaded_text`, `downloaded_text`, `bonus_points_text`; null for unauthenticated runs.
- **Categories:** Anime 5, Apps 3, Cartoons 3, Documentaries 3, E-books 5, Games 5, Movies 10, Music 5, Other 3, Sports 3, TV 7, Tutorials 5.
- **Coverage:** descriptions 57/57, screenshots 56/57 (326 unique uploader images), index metadata 38/57, named uploader 38 (+19 anonymous), freeleech 15, description truncated 18.
- **Nullability & edge cases (full detail in [`docs/SCHEMA.md`](docs/SCHEMA.md)):** `subcategory` may be null; `screenshot_urls` may be `[]`; `uploader_id` is null for Anonymous; `index_metadata` is null for non-media categories; `tags` is **derived**, not a native site field; `subtitle_languages` may be incomplete when `subtitle_languages_truncated=true`; descriptions may be truncated when `description_truncated=true`; timestamps carry the configured `+06:00` site offset.
- **Not included:** `.torrent` files, media, downloaded images, comments bodies, peers lists, or guest/login flows.

---

## 5. Android app integration

### 5.1 Getting the data into the app

Pick one depending on whether the app is a static catalog or a live client:

| Approach | Best for | How |
|---|---|---|
| **Bundle as asset (simplest)** | Offline catalog/browser over the sample | Put `dataset.json` (≈290 KB) in `app/src/main/assets/dataset.json`; parse once on first launch with `kotlinx.serialization`, Moshi, or Gson. |
| **CSV import** | Spreadsheet/analytics or lightweight SQL import | Put `dataset.csv` in assets and parse with a CSV reader, or pre-seed a Room database at build time. |
| **Backend/API (live)** | Fresh listings/counters | Re-run the scraper server-side on a schedule, expose a small JSON API, and have the app call it. Never put TorrentBD session cookies or scraping logic in the APK. |

Because the sample is static, filter and sort locally; don't paginate it as if it were the live 41k-page site.

### 5.2 Suggested data model (Kotlin)

```kotlin
@Serializable
data class Dataset(
    val meta: DatasetMeta,
    val viewer: Viewer? = null,          // strip before shipping public builds
    val records: List<TorrentRecord>,
)

@Serializable
data class TorrentRecord(
    val id: Long,
    val title: String,
    val category: String,                // canonical, e.g. "Movies", "E-books"
    val categoryRaw: String? = null,     // @SerialName("category_raw")
    val subcategory: String? = null,
    val tags: List<String> = emptyList(),
    val sizeText: String? = null,        // @SerialName("size_text")
    val sizeBytes: Long? = null,
    val seeders: Int? = null,
    val leechers: Int? = null,
    val snatched: Int? = null,
    val uploadedAt: String? = null,      // ISO-8601 with +06:00; parse with OffsetDateTime
    val uploadedAtRaw: String? = null,
    val detailsUrl: String,
    val downloadPageOrLinkPattern: String,
    val descriptionOrNotes: String? = null,
    val screenshotUrls: List<String> = emptyList(),
    val freeleech: Boolean = false,
    val uploader: String? = null,
    val uploaderId: Long? = null,
    val uploaderAnonymous: Boolean = false,
    val audioLanguages: List<String>? = null,
    val subtitleLanguages: List<String>? = null,
    val subtitleLanguagesTruncated: Boolean = false,
    val indexMetadata: JsonObject? = null,   // flexible movie/series block
    val descriptionTruncated: Boolean = false,
    // ...
)
```

Use `@SerialName("snake_case_name")` for the JSON keys. Parse `index_metadata` into a typed class once its shape stabilizes (fields: `index_title`, `year`, `index_url`, `genres`, `languages`, `ratings[]`, `imdb_id`, `imdb_rating`, `poster_url`, `details{...}`, `plot`) or keep it as raw JSON to stay forward-compatible.

### 5.3 Field mapping to app features

| App feature | Fields | Notes |
|---|---|---|
| Home list / card | `title`, `category`, `subcategory`, `size_text`, `seeders`, `leechers`, `snatched`, `freeleech`, `uploaded_at` | `seeders`/`leechers`/`snatched` can be 0; treat null as unknown |
| Category filter chips | `category` (12 canonical values) | Show `category_raw` in detail view if you want the site's spelling |
| Search | `title`, `tags`, `subcategory`, `uploader`, `description_or_notes` | `tags` are derived lowercase slugs (e.g. `1080p`, `web-dl`, `x265`, `freeleech`) — good for local token search |
| Detail screen | all of the above + `audio_languages`, `subtitle_languages`, `uploader`, `uploader_reputation`, `seedbox_uploader`, `views`, `comments_count`, `thanks_count`, `files_sample`, `description_or_notes` | Flag `subtitle_languages_truncated` / `description_truncated` in UI |
| Media header | `index_metadata` (`index_title`, `year`, `poster_url`, `genres`, `imdb_rating`, `plot`, `details`) | Null for non-movie/TV/anime records |
| Screenshot gallery | `screenshot_urls` | Load with Coil/Glide directly from URLs; don't bundle images; show placeholders on failure (third-party hosts can rot). Keep `description_template_images` out of the gallery. |
| External actions | `details_url`, `download_page_or_link_pattern` | Open `details_url` in a Custom Tab/WebView with the user's own session. Do **not** auto-download `.torrent` files or embed passkeys/cookies in the app. |

### 5.4 Storage, privacy and policy

- **Strip or replace `viewer`** before shipping a public APK: it is the logged-in account's personal stats. If the app has its own login, show viewer stats from the app's backend instead. In JSON it lives once under `viewer`; in CSV it repeats as `viewer_*` columns.
- **Room + repository:** seed Room from assets on first launch (`createFromAsset` or a one-time JSON import), expose `Flow<List<TorrentRecord>>` with local `LIKE` search over title/tags; store lists as JSON strings or join tables.
- **Deep links:** a `torrentbd://details/<id>` intent-filter mapping to `details_url` is convenient; resolving `download_page_or_link_pattern` should require explicit user action in a browser.
- **No scraping from the device:** don't call TorrentBD endpoints from the APK — Cloudflare, cookies, and rate limits make it brittle and exposes credentials. Keep scraping server-side or in the offline research pipeline.
- **Respect the site:** low request rates, no bulk downloads, no redistribution of `.torrent` payloads or passkey-bound links.

---

## 6. Google AI Studio integration

The dataset is small enough (~290 KB JSON) to attach directly in AI Studio as ground truth, or to send field subsets to Gemini from the app.

### 6.1 In Google AI Studio (prototyping / analysis)

1. Open AI Studio → **Create prompt** → attach `data/dataset.json` (or `data/dataset.csv`) as an input file. Attach `docs/SCHEMA.md` or paste its conventions section for field semantics.
2. Put the guardrails in the **system instructions**, e.g.:

   > You answer questions about a 57-record stratified sample of TorrentBD torrent metadata (a sample, not the full site). Use only the attached dataset. `tags` are derived slugs, not native site fields; `size_bytes` is authoritative over `size_text`; timestamps are ISO-8601 at UTC+06:00; `description_or_notes` may be truncated (`description_truncated=true`); `screenshot_urls` are image URLs only (not downloaded). Never invent torrent IDs, download links, cookies, or passkeys. If data is missing, say so.

3. Useful prompt patterns:
   - **Explore:** "Group records by category and list the top 3 by seeders, with size in GiB and upload year."
   - **Normalize/classify:** "For each record, propose 3 app-friendly tags beyond the derived `tags`, and return JSON matching this schema…" Use **Structured output** (response schema) so the output can be re-imported.
   - **Recommend:** "Given a user who likes 4K movies with Hindi audio, rank matching records using `audio_languages`, `tags`, `size_bytes`, and description text; explain each pick by field."
   - **Test fixtures:** "Generate 10 Android UI test fixtures (card title, category, size, seeders) from records where `freeleech=true`."
4. For larger scrapes later, switch from attaching files to the Gemini File API or a small RAG index (embeddings over `title + description_or_notes + tags`); the 57-record sample fits in a single prompt without retrieval.
5. Keep the `viewer` block out of shared prompts/screenshots — it contains a real account's ratio and transfer totals.

### 6.2 From the Android app (Gemini API)

- **Never embed a Gemini API key in the APK.** Call Gemini from your backend or use a restricted, quota-limited proxy; if you must call directly during development, use Android's per-app restrictions and never commit keys.
- **Minimize tokens and exposure:** send only the fields needed for the task — e.g. `{id, title, category, subcategory, tags, size_text, freeleech, seeders, leechers, description_or_notes(take 400 chars)}` for ranking, not the whole record. Strip `viewer`, `source_listing`, `source_queries`, and image lists unless needed.
- **Structured output:** set `responseMimeType = "application/json"` and a `responseSchema` (e.g. `{ "matches": [ { "id": "integer", "reason": "string" } ] }`) so suggestions are easy to parse and validate against your local records by `id`.
- **Grounding:** give the model a numbered list of candidate records and require it to cite IDs; validate that every returned ID exists in the dataset before displaying.
- **Offline/local alternative:** for on-device search over the sample, local Room + tag/title matching is faster and free; use Gemini for summaries, natural-language queries ("something light under 2 GB for tonight"), or generating curated collections.
- **Prompt/system instruction template (app side):**

  ```text
  System: You recommend items from a fixed TorrentBD metadata sample.
  Only use the provided records; never invent titles/IDs/links.
  Return JSON matching {"matches":[{"id":int,"reason":string}]} sorted by relevance.

  User: <preferences + compact candidate records with id,title,category,tags,size_text,description excerpt>
  ```

### 6.3 Reusable extraction/QA prompt

```text
Input: records from dataset.json (schema: see docs/SCHEMA.md).
Task: produce a compact catalog of the best pick per category for a mobile app.
Rules:
- Use only provided fields; no external facts about the titles.
- Treat tags as derived; prefer size_bytes over size_text.
- Note truncation flags and missing index_metadata honestly.
- Return JSON: {"picks":[{"category":str,"id":int,"title":str,"why":str,"size_gib":number}]}
```

---

## 7. Known limitations

- 57-record stratified **sample** of 618,920 torrents; not suitable for site-wide statistics.
- Live collection requires an authenticated browser session reachable over Firefox DevTools RDP; plain HTTP hits Cloudflare's 403 challenge.
- Guest/login/register routes were not mapped (`login.php` / `register.php` returned 404 while authenticated).
- No native torrent tags on the site; `tags` is derived and documented as such.
- `.torrent` payloads, media, and screenshots are never downloaded; `download_page_or_link_pattern` is a URL pattern only.
- One listed torrent (`1343799`) was banned and excluded; see the report.
- Timezone offset (+06:00) is inferred from clock comparison and configurable.

Full details, validation numbers, and reproduction commands: [`docs/SCRAPE_REPORT.md`](docs/SCRAPE_REPORT.md).
