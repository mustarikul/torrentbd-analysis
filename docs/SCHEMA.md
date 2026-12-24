# TorrentBD Dataset Schema

Schema version **1.0** — generated 2026-12-26T02:05:44+00:00.

Normalized metadata for a stratified sample of torrents from https://www.torrentbd.net/. Records combine HTML-scraped listing rows (ajsearch.php) with server-rendered detail pages, AJAX description fragments (ajloaddescr.php), and optional authenticated viewer statistics.

## Conventions & edge cases

- Sample, not exhaustive: records are a stratified sample of the live site (hundreds of thousands of torrents exist).
- uploaded_at is ISO-8601 with the site's local UTC offset (default +06:00, configurable with TBD_SITE_TZ_OFFSET_HOURS); the original clock string is kept in uploaded_at_raw. Listing relative times are never used.
- size_text is the human-readable string shown on the detail page (e.g. '4.59 GiB'); size_bytes is the exact integer parsed from the page's `var size = <bytes>;` JavaScript, falling back to converting size_text.
- tags is NOT a native TorrentBD upload field. It is a derived list of normalized slugs from category/subcategory, movie/series/anime genres and original languages, audio languages, a Freeleech flag, and quality/source/codec tokens found in the title.
- download_page_or_link_pattern is only the documented URL pattern from the detail page's download button; the scraper never requests .torrent payloads or media.
- category is normalized to canonical top-level labels (the site mixes 'E-books: All' and 'E-Books: Comics'); category_raw keeps the site's exact label. Known labels: Movies, TV, Games, Music, Anime, E-books, Tutorials, Apps, Sports, Other, Documentaries, Cartoons.
- Authenticated fields (username, ratio, uploaded_bytes, downloaded_bytes, bonus_points) describe the single logged-in viewer session and live once in the top-level `viewer` object rather than on every record. They are null/absent when scraping without a session.
- description_or_notes combines the media plot (when the detail page has an index metadata block) and the sanitized description HTML loaded from ajloaddescr.php; it is truncated to the configured character limit (1500 by default) and the full sanitized length is stored in description_clean_length.
- screenshot_urls lists uploader-provided description images and excludes images hosted on static.torrentbd.net: those are the site's own description template/separator artwork (a handful of URLs reused across many uploads) and are kept separately in description_template_images. Images are referenced by URL only and are never downloaded by the scraper.
- seeders/leechers/snatched come from the detail page. source_listing keeps the values seen on the listing page at listing-fetch time; small drift between listing and detail counts is expected for fast-moving torrents.

## Dataset structure

```json
{ "meta": { ... }, "viewer": { ... } | null, "records": [ { ... }, ... ] }
```

## Record fields

| Field | JSON type | Nullable | Description | Example |
|---|---|---|---|---|
| `id` | integer | no | Torrent ID (primary key); also the torrents-details.php?id= and download.php?id= parameter. | `1343784` |
| `title` | string | no | Torrent release name. | `Beast Games S03E04 1080p AMZN WEBRip DUAL AAC2 0 x264-HDHub4u` |
| `category` | string | no | Canonical top-level category (Movies, TV, Games, Music, Anime, E-books, Tutorials, Apps, Sports, Other, Documentaries, Cartoons); case variants from the site are normalized (e.g. both 'E-books' and 'E-Books' map to 'E-books'). | `TV` |
| `category_raw` | string | yes | Exact top-level category label as shown by the site (e.g. 'E-Books' for Comics uploads, 'E-books' for All), or the full Category text when no ' / ' separator exists. | `TV / Episodes - 720p \| 1080p` |
| `subcategory` | string | yes | Second-level category as shown on the site (e.g. 'WEBRip', 'PC', 'Episodes - 720p \| 1080p', 'Blu-Ray Lossless 4K', 'All'). The same spelling/casing as the site; null when the category row has no ' / ' separator. | `Episodes - 720p \| 1080p` |
| `tags` | array<string> | no | Derived lowercase slugs (see conventions: not a native site field). Deduplicated, order preserved. | `["tv", "episodes-720p-1080p", "game-show", "…(+6)"]` |
| `size_text` | string | yes | Human-readable torrent size as displayed (e.g. '4.59 GiB'). | `1.18 GiB` |
| `size_bytes` | integer | yes | Exact size in bytes. | `1266051540` |
| `seeders` | integer | yes | Current seeders count at detail fetch time. | `4` |
| `leechers` | integer | yes | Current leechers count at detail fetch time. | `0` |
| `snatched` | integer | yes | Times completed / snatched count. | `7` |
| `uploaded_at` | string | yes | Upload timestamp in ISO-8601 with site-local offset (e.g. '2026-12-23T22:43:00+06:00'). Null if the date row cannot be parsed. | `2026-12-23T17:49:00+06:00` |
| `uploaded_at_raw` | string | yes | Original site clock string (e.g. '2026-12-23 10:43 PM'). | `2026-12-23 05:49 PM` |
| `details_url` | string | no | Canonical detail page URL. | `https://www.torrentbd.net/torrents-details.php?id=1343784` |
| `download_page_or_link_pattern` | string | no | Documented download URL pattern (download.php?id=<id>). The scraper records the pattern only and never requests the payload. | `https://www.torrentbd.net/download.php?id=1343784` |
| `description_or_notes` | string | yes | Plot (if present) plus cleaned description text (MediaInfo raw duplicate and 'View raw' control removed), truncated to the configured limit. | `Plot: A reality-competition show, in which over 1,000 contestants play for a single $5 …` |
| `screenshot_urls` | array<string> | no | Absolute uploader-provided image URLs found in the description HTML (smilies and static.torrentbd.net template artwork excluded), deduplicated in document order; empty list when there are none. | `["https://676780085.xyz/i/e705ae9761a1419…", "https://676780085.xyz/i/de8402ed347a48d…", "https://676780085.xyz/i/ab694a67569c471…"]` |
| `description_template_images` | array<string> | no | Description artwork hosted on static.torrentbd.net. These repeat across unrelated uploads (separator/header images from uploader templates), so they are not treated as screenshots. | `["https://static.torrentbd.net/7237d132c2…", "https://static.torrentbd.net/820b835e0c…", "https://static.torrentbd.net/5028052310…"]` |
| `freeleech` | boolean | no | True when the detail page shows the Freeleech disclaimer/icon. | `False` |
| `uploader` | string | yes | Uploader username, or literal 'Anonymous'. | `Anonymous` |
| `uploader_id` | integer | yes | Uploader numeric user ID when the uploader link is shown; null for Anonymous. | `268895` |
| `uploader_anonymous` | boolean | no | True when the upload row says Anonymous (also true when uploader_id is null because the row is anonymous). | `True` |
| `uploader_reputation` | integer | yes | Uploader reputation counter; null when not present. | `609` |
| `seedbox_uploader` | boolean | no | True when the upload row carries the SeedBox torrent icon. | `True` |
| `audio_languages` | array<string> | yes | Audio/language badges (language names) shown in the Language/Audio row. Null when the row has none. | `["Hindi", "English"]` |
| `subtitle_languages` | array<string> | yes | Subtitle language badges shown on the page (the site itself may show only a few). Null when none. | `["English"]` |
| `subtitle_languages_truncated` | boolean | no | True when the Subtitle cell shows the more_horiz indicator, i.e. subtitle_languages is an incomplete list. | `False` |
| `views` | integer | yes | View count shown in the Stats row. | `29` |
| `seedbonus_gifted` | integer | yes | Seedbonus gifted count shown in the Stats row; null when absent. | `0` |
| `last_active_text` | string | yes | Raw 'Last Active' text if the row is rendered (often missing/'-'). | `2m ago` |
| `approved_at_raw` | string | yes | Raw 'Approved' text if the row is rendered. | `2026-12-23 04:48 PM` |
| `approved_at` | string | yes | Parsed ISO-8601 approval time if present and parseable. | `2026-12-23T16:48:00+06:00` |
| `comments_count` | integer | yes | Number of comments shown in the comments counter; 0 when shown empty. | `0` |
| `thanks_count` | integer | no | Number of users listed in the thanks container. | `4` |
| `file_count` | integer | no | Number of files listed in the detail file table. | `1` |
| `files_sample` | array<object> | no | First five file rows: {name, size_text}. Truncated to keep records small. | `[{"name": "Beast.Games.S03E04.1080p.WEB-DL.Hindi.2.0-English…", "size_text": "1.18 GiB"}]` |
| `index_metadata` | object | yes | Movie/series/anime index block (null for other categories): index_title, year, index_url, genres, languages, ratings[], imdb_id, imdb_rating, poster_url, details{Premiered, Seasons, Show Status, Platform, Network, Director, Writer, Stars, Plot, ...}, plot. | `{"index_title": "Beast Games (2024)", "year": 2024, "index_url": "https://www.torrentbd.net/movies.php?module=torre…", "genres": ["Game-Show", "Re…` |
| `description_clean_length` | integer | no | Length of the full cleaned description (before truncation). | `484` |
| `description_truncated` | boolean | no | True when description_or_notes was truncated to the character limit. | `False` |
| `source_queries` | array<string> | no | Names of the sampling queries whose listing rows included this torrent. | `["latest_page_2", "tv"]` |
| `source_listing` | object | yes | Listing snapshot: {title, listing_category, flags, size_text, uploader, uploader_anonymous, uploaded_at_raw, seeders, leechers, snatched, download_link}. Useful for validating listing UI fields against the detail record. | `{"title": "Beast Games S03E04 1080p AMZN WEBRip DUAL AAC2 0 …", "listing_category": "TV: Episodes - 720p | 1080p", "flags": [], "size_text": "1.18…` |

## Viewer fields (optional, authenticated session)

`viewer` is `null` for unauthenticated runs. The five requested authenticated fields are `username`, `ratio`, `uploaded_bytes`, `downloaded_bytes`, `bonus_points`; the remaining fields keep the original display strings and the numeric user ID.

| Field | JSON type | Nullable | Description | Example |
|---|---|---|---|---|
| `username` | string | yes | Logged-in viewer's username. | `sample_user` |
| `rank` | string | yes | Viewer class/rank label (e.g. 'Power User'). | `Power User` |
| `user_id` | integer | yes | Numeric user ID parsed from account-details.php?id=. | `1000001` |
| `ratio` | number | yes | Upload/download ratio, exact value from the account-details title attribute. | `2.0` |
| `uploaded_bytes` | integer | yes | Total uploaded bytes. | `1073741824` |
| `downloaded_bytes` | integer | yes | Total downloaded bytes. | `536870912` |
| `bonus_points` | number | yes | Seedbonus balance (site currency). | `123.45` |
| `uploaded_text` | string | yes | Uploaded total as displayed (e.g. '1.0000 GiB'). | `1.0000 GiB` |
| `downloaded_text` | string | yes | Downloaded total as displayed (e.g. '0.5000 GiB'). | `0.5000 GiB` |
| `bonus_points_text` | string | yes | Seedbonus as compactly displayed (e.g. '123.45'). | `123.45` |

## Meta fields

| Field | JSON type | Nullable | Description | Example |
|---|---|---|---|---|
| `site` | string | no | Site base URL. | `https://www.torrentbd.net/` |
| `dataset_version` | string | no | Dataset format version. | `1.0` |
| `generated_at` | string | no | UTC timestamp when the dataset was assembled. | `2026-12-26T02:05:44+00:00` |
| `scraper_version` | string | no | Version of the scraper package. | `1.0.0` |
| `sample_only` | boolean | no | Always true: this is a small stratified sample, not a full-site crawl. | `True` |
| `record_count` | integer | no | Number of records in this dataset. | `57` |
| `categories` | object | no | Count of records per top-level category. | `{"Anime": 5, "Apps": 3, "Cartoons": 3, "Documentaries": 3, "E-books": 5, "Games": 5}` |
| `query_plan` | array<object> | no | Per-query results: filters submitted to ajsearch.php, total_results and page_count_hint reported by the site for that query, and sampled row count. | `[{"name": "latest_page_2", "page": 2, "search_type": "torrents", "search_key": "", "sort_by": "time", "special_filters": "all_torrent"}, {"name": …` |
| `site_totals_observed` | object | no | Mapping of query name -> {total_results, page_count_hint} observed live. | `{"latest_page_2": {"total_results": 618920, "page_count_hint": 41262}, "movies": {"total_results": 253786, "page_count_hint": 16920}, "tv": {"tota…` |
| `notes` | array<string> | no | Methodology and caveat notes (tags, timezone, auth, download policy). | `["Stratified sample only: each query in q…", "Tags are derived slugs (category, subca…", "uploaded_at uses the site's local clock…", "…(+3)"]` |

## CSV export (`dataset.csv`)

Flat columns:

`id`, `title`, `category`, `category_raw`, `subcategory`, `tags`, `size_text`, `size_bytes`, `seeders`, `leechers`, `snatched`, `uploaded_at`, `uploaded_at_raw`, `details_url`, `download_page_or_link_pattern`, `description_or_notes`, `screenshot_urls`, `description_template_images`, `freeleech`, `uploader`, `uploader_id`, `uploader_anonymous`, `uploader_reputation`, `seedbox_uploader`, `audio_languages`, `subtitle_languages`, `subtitle_languages_truncated`, `views`, `seedbonus_gifted`, `comments_count`, `thanks_count`, `file_count`, `files_sample`, `index_metadata`, `description_clean_length`, `description_truncated`, `viewer_username`, `viewer_ratio`, `viewer_uploaded_bytes`, `viewer_downloaded_bytes`, `viewer_bonus_points`

Encoding rules for the flat CSV:

- Lists of strings (`tags`, `screenshot_urls`, language lists) are joined with `|`.
- Objects (`index_metadata`, `files_sample`) are serialized as compact JSON strings; `source_queries` and `source_listing` are JSON-only provenance fields and are omitted from the CSV.
- Booleans are `true`/`false`; missing values are empty cells.
- The authenticated viewer columns (`viewer_*`) repeat the single session viewer on every row.

## Parsing / nullability notes

- `subcategory` may be `null` when the detail row shows only a top-level category (no ` / `).
- `size_bytes` prefers the exact `var size = N;` value in the detail page markup; when that is absent it falls back to a binary-unit conversion of `size_text` (1 GiB = 1024³ bytes).
- `seeders`, `leechers`, `snatched`, `views`, `comments_count` may legitimately be `0`; `null` only means the element was absent.
- `subtitle_languages` can be incomplete: `subtitle_languages_truncated=true` means the page itself collapses the list.
- `description_or_notes` may be `null` when neither a plot nor a description exists; `description_truncated=true` means it was cut to the configured limit.
- `uploader_id` is `null` for Anonymous uploads (`uploader_anonymous=true`).
- `index_metadata` is only present for movie/series/anime-style entries that display the media index block.
- HTTP timestamps on the site are clock times without an offset; the dataset attaches the configured site UTC offset so consumers can re-render in any timezone.

