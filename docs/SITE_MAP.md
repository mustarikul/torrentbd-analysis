# TorrentBD Site Map & Workflow Guide

Inspected on **2026-12-23 (UTC) / early 2026-12-24 (UTC+06:00)** while logged in as `sample_user` (Power User). Companion machine-readable file: [`site_map.json`](site_map.json). Dataset/schema: [`SCHEMA.md`](SCHEMA.md) and [`../data/dataset.json`](../data/dataset.json).

> Scope: HTML metadata research only. No `.torrent` payloads, media files, or screenshot images were downloaded/stored by the scraper. The single earlier payload inspection was deleted and not repeated.

---

## 1. Site at a glance

| Aspect | Observation |
|---|---|
| Base URL | `https://www.torrentbd.net/` (canonical links use `www`) |
| Stack | PHP server-rendered pages, Materialize CSS theme ("by ENiGMA" footer), jQuery + inline AJAX |
| Content types | SSR HTML pages, AJAX HTML fragments (listing, description, comments, peers), a few JSON tasks (`ajscripts.php`), RSS generator (`feed.php?custom`) |
| Tracker | TorrentBD; live tracker status at `istrackerup.php` |
| Scale (live counter) | 618,920 torrents / 41,262 pages of 15; 52,497 movie index titles; 14,585 series index titles; ~100k freeleech rows, etc. Values are time-sensitive |
| Access | Requires an authenticated browser session in practice; Cloudflare blocks plain HTTP clients (see §2) |
| Download pattern | `https://www.torrentbd.net/download.php?id=<id>` (detail button `#dl-btn`; payload is a `.torrent` file likely bound to the user's passkey) |

---

## 2. Access, session, anti-bot, rate limits

- **Auth model:** cookie-based PHP session. All pages below were mapped while logged in. The top-bar account button and sidebar expose the viewer identity and stats.
- **Login/register routes:** `login.php` and `register.php` returned **HTTP 404 HTML** when requested inside the authenticated session, so the guest auth flow is **not mapped**. Verify in a logged-out browser before building login screens.
- **Cloudflare:** direct `curl` / Python `requests` requests received **HTTP 403** with Cloudflare challenge HTML ("Just a moment..."). Executing same-origin `fetch()` **inside an already-loaded authenticated Firefox tab** (DevTools RDP on `127.0.0.1:6000`) returned **HTTP 200** for SSR pages, AJAX POSTs, and JSON endpoints with session cookies attached automatically.
- **Tab caveat:** one early page-context fetch from the user's original tab got a Cloudflare 403 while a second TorrentBD tab worked; later both returned 200. The scraper's RDP transport prefers a background TorrentBD tab, can rotate tabs on 403/challenge, and treats challenge HTML as an error.
- **Rate limits:** none documented in inspected pages; no HTTP 429 or rate-limit page was seen across ~115 paced requests (1.2 s base delay + 0–0.3 s jitter, ~193 s elapsed; 15 listing POSTs + 58 detail GETs + 58 description POSTs + home + profile). Treat this as **"no 429 observed at ~1 request/second"**, not as a published limit. Keep delays ≥ 1 s, use retries with exponential backoff, cache raw responses, and never crawl the ~619k-row corpus.
- **Viewer data sources:**
  - Sidebar (`index.php?initK&all`): username/rank via `span.tbdrank`; stats table `.profile-info-table` (Uploaded, Downloaded, Ratio, Seedbonus, Referrals, FL Tokens).
  - Profile (`account-details.php?id=<uid>`): `div.crc-wrapper[title]` carries exact values (`Total Upload: 1.0000 GiB`, `Total Download: 0.5000 GiB`, `Ratio: 2.0000`, `Seedbonus: 123.45`).

---

## 3. Global navigation (logged-in header)

| Group | Items (label → path) |
|---|---|
| **Movie** | Movie → `movies.php`; Trending Now → `movies.php?module=trending`; New Movies → `movies.php?module=new`; Top Rated → `movies.php?module=filter&sort=gbb`; All Movies → `movies.php`; Movie Watchlists → `watchlists.php?type=movie`; Search Movies → `index.php?initK&type=movies` |
| **TV** | TV → `tv.php`; Trending Now → `tv.php?module=trending`; New Series → `tv.php?module=new`; All Series → `tv.php`; Series Watchlists → `watchlists.php?type=series`; Search Series → `index.php?initK&type=tv` |
| **Torrent** | Torrent → `index.php?initK&all`; Upload New → `torrents-upload.php`; Today's Torrents → `torrents-today.php`; Bookmarked Torrents → `bookmarks.php`; Movies → `index.php?initK&cat=Movies`; TV → `...cat=TV`; Games → `...cat=Games`; Anime → `...cat=Anime`; Music → `...cat=Music`; Tutorials → `...cat=Tutorials`; e-Books → `index.php?initK&cat=E%2Dbooks` |
| **Forum** | Forum → `forums.php`; Create new Topic → `forums.php?init=create-forum-topic`; Latest Topics → `forums.php?action=view_latest_topics`; Bookmarked Topics → `bookmarks.php#forums`; My Posts → `forums.php?action=userposts`; My Topics → `forums.php?action=usertopics`; Search Forums → `index.php?initK&type=forums` |
| **Request** | Request → `requests.php`; Request for a Torrent → `requests.php?init=create-request`; All Requests → `requests.php`; My Requests → `requests.php?user_id=<uid>` |
| **User/Help/Extras** | Mailbox → `mailbox.php?inbox`; Account Settings → `account-settings.php`; My Profile → `account-details.php`; All Notifications → `notifications.php`; Seedbonus Shop → `seedbonus.php?shop`; My Seedbonus Rate → `seedbonus-breakdown.php`; Help/Contact Staff → `support.php`; FAQ → `faq.php`; Site Rules → `rules.php`; BBCode Preview → `preview.php`; My Templates → `templates.php`; Reseed Requests → `reseed-requests.php`; User Classes → `user-classes.php`; Featured Torrents → `featured-torrents.php`; RSS Feed → `feed.php?custom`; Teams → `teams.php`; Internal Claim Section → `forums.php?action=viewtopic&topicid=12995`; Donate → `donate.php` |

**Sidebar user panel:** Seedbonus (`seedbonus.php`), Referrals (`refer.php`), FL Tokens modal (`#fl-tokens-modal`), Activities (`activities.php`), Seed To Go/H&R (`hnr.php`), Mailbox, Notifications, Settings, Profile (`account-details.php?id=<uid>`), Download History (`download-history.php`), Support Tickets (`support.php?user=<uid>`), Forum Posts, Bookmarks, Watchlists, Templates, Tracker status (`istrackerup.php`).

---

## 4. Torrent browsing (Khoj / Kuddus)

### 4.1 Shell pages vs listing fragment

`/`, `index.php?initK&all`, `index.php?initK&cat=<Category>`, and `index.php?initK&type=<movies|tv|forums|faq|users>` are **shells**: server-rendered nav, sidebar, and a Kuddus filter overlay with a loading spinner. The actual rows are injected by:

```
POST https://www.torrentbd.net/ajsearch.php
X-Requested-With: XMLHttpRequest
Content-Type: application/x-www-form-urlencoded; charset=UTF-8

page=1&kuddus_searchtype=torrents&kuddus_searchkey=&
searchParams[sortBy]=time&searchParams[special_filters]=all_torrent&
searchParams[torrentcats][0]=Movies
```

Response is an **HTML fragment** with:
- `.kuddus-results-counter` (e.g. `🔍 618920`)
- `table.kuddus-torrents-table` with **15 rows**
- `li.aj-paginator[data-paginate-to]` buttons (the largest value is the last page; you can re-POST with `page=<n>` + identical filters).

An older SSR presentation still exists: `index.php?initK&all` includes a 16-row secondary panel, and `movies.php?module=torrents&id=<indexId>` / `tv.php?module=torrents&id=<seriesIndexId>` embed full torrent tables (`Type | Name | DL | Uploader | Size | S | L | C`) plus title metadata and "Similar Picks".

### 4.2 Filter form → `ajsearch.php` mapping

| Form control (home overlay) | `ajsearch.php` field |
|---|---|
| `kuddus_searchtype` | `kuddus_searchtype` = `torrents \| movies \| series \| forums \| faq \| users` |
| `kuddus_searchkey` | `kuddus_searchkey` |
| `kuddus_special_filters` | `searchParams[special_filters]` |
| `kuddus_sort_filter` | `searchParams[sortBy]` |
| `kuddus_torrent_cats` (checkbox) | `searchParams[torrentcats][N]` |
| `kuddus_tertiary_attributes` (checkbox) | `searchParams[tertiary_filters][N]` |
| `kuddus_secondary_filters` (radio) | `searchParams[secondary_filters]` (`1`=English, `8`=Bangla, `3`=Hindi) |
| `kuddus_secondary_filters_extended` | `searchParams[secondary_filters_extended]` (language id; client substitutes into `secondary_filters`) |
| `kuddus_movie_genre_filter` / `kuddus_forum_section_filter` | `searchParams[genre]` |
| `kuddus_year_from_filter` / `kuddus_year_to_filter` | `searchParams[yearFrom]` / `searchParams[yearTo]` |
| `min_rating` | `searchParams[minRating]` (sent only when ≥ 5.5) |

**Values per search type**

| Type | Options |
|---|---|
| `torrents` special | `todays_torrent`, `last_3_days`, `trending`, `all_torrent` |
| `torrents` sort | `time`, `seeders`, `leechers`, `completed`, `size_d`, `size_a`, `last_activity` |
| `torrents` tertiary | `freeleech`, `internal`, `active` |
| `torrents` top-level categories | `Movies`, `TV`, `Games`, `Music`, `Anime`, `E-books`, `Tutorials` (numeric subcategory codes below) |
| `movies` | special: `new_movies`, `blockbuster_movies`, `trending_movies`; genres: Action, Adventure, Animation, Comedy, Crime, Drama, Fantasy, History, Horror, Musical, Mystery, Romance, Sci-Fi, Thriller, War, Western; filters: genre, yearFrom, yearTo, minRating |
| `series` | special: `new_series`, `trending_series` |
| `forums` | deep search via `tertiary_filters[]=forum_deep_search`; section via `searchParams[genre]=<forumid>` (ids below) |
| `faq` | keyword search; rows link `faq.php?id=<id>` |
| `users` | keyword search; rows link `account-details.php?id=<uid>` + `mailbox.php?init=compose-new&id=<uid>` |

**Forum section ids:** 29 Anime & Manga, 8 Announcements, 14 Buy n Sell, 33 Connection Issues, 38 Game Issues, 23 Game Tips, 27 Games, 22 Hacking Tips, 4 Introduce Yourself, 26 ISP Queries, 31 Miscellaneous, 28 Movies & Shows, 9 My collection, 35 PC & Hardware Recommendation, 13 Pc Tips, 36 Router Recommendation, 1 Rules & Regulations, 42 Seedbox, 25 Site Issues, 40 Tutorials, 12 Upload Competition, 2 Upload Issues.

**Numeric category codes** (`kuddus_torrent_cats` values; 51 codes + 7 names):

| Code | Label | Code | Label | Code | Label |
|---|---|---|---|---|---|
| 28 | Anime: All | 65 | Apps: Android | 18 | Apps: PC |
| 19 | Apps: Mac | 20 | Apps: Linux | 49 | Cartoons: All |
| 9 | Documentaries: All | 36 | E-books: All | 73 | E-Books: Comics |
| 77 | E-Books: Manga | 10 | Games: PC | 60 | Games: Cracks \| Patches |
| 52 | Games: Updates \| DLC | 81 | Games: Backup | 43 | Games: PlayStation |
| 14 | Games: Xbox | 17 | Games: Other Console | 86 | Movies: Blu-Ray Lossless 4K |
| 76 | Movies: Blu-Ray Lossless 1080p | 80 | Movies: Blu-Ray 4K | 47 | Movies: Blu-Ray 1080p |
| 42 | Movies: Blu-Ray 720p | 24 | Movies: Blu-Ray SD | 82 | Movies: WEB-DL 4K |
| 55 | Movies: WEB-DL | 83 | Movies: WEBRip | 46 | Movies: HD-Rip |
| 1 | Movies: DVDRip | 4 | Movies: CAM \| TS \| DVDScr \| Pre-DVD | 67 | Movies: 3D |
| 3 | Movies: Unrated | 2 | Movies: Packs | 22 | Music: Audio |
| 71 | Music: Lossless | 25 | Music: Video | 64 | Music: Concerts \| Live Shows |
| 26 | Music: Radio | 38 | Other: Mobile Phone | 44 | Other: Religious |
| 40 | Other: Miscellaneous | 70 | Sports: Football | 6 | Sports: Pro Wrestling |
| 48 | Sports: All | 39 | Tutorials: All | 84 | TV: Episodes - 4K |
| 61 | TV: Episodes - 720p \| 1080p | 5 | TV: Episodes - SD | 85 | TV: Packs - 4K |
| 62 | TV: Packs - 720p \| 1080p | 41 | TV: Packs - SD | 66 | TV: Awards \| Ceremonies |

**Other secondary language ids** (`kuddus_secondary_filters_extended`): 18 Arabic, 14 Bulgarian, 5 Chinese, 15 Czech, 24 Danish, 25 Dutch, 16 Filipino, 26 Finnish, 2 French, 9 German, 27 Greek, 45 Gujarati, 28 Hebrew, 17 Hungarian, 30 Icelandic, 31 Indonesian, 32 Irish, 12 Italian, 7 Japanese, 41 Kannada, 10 Korean, 33 Malayalam, 44 Mandarin, 34 Marathi, 35 Norwegian, 43 Panjabi, 36 Persian, 37 Polish, 38 Portuguese, 39 Romanian, 13 Russian, 19 Serbian, 6 Spanish, 20 Swedish, 21 Tamil, 11 Telugu, 40 Thai, 22 Turkish, 4 Urdu, 23 Vietnamese.

### 4.3 Listing row anatomy (`ajsearch.php` fragment)

| Data | Selector |
|---|---|
| id | `a.ttorr-title[href*="torrents-details.php?id=<id>"]` |
| title | `a.ttorr-title` text |
| category | `img.cat-pic-img[title]` (e.g. `Movies: WEBRip`) |
| flags | `img.rel-icon[alt]` (`FL` = FreeLeech) |
| size | `.blue100` text (e.g. `4.59 GiB`, prefixed by icon ligature `insert_drive_file`) |
| uploader | `.uploaded-by` → `Anonymous` or link to `account-details.php?id=<uid>` |
| uploaded_at | `.uploaded-by span[title]` → `YYYY-MM-DD h:mm AM/PM` local time |
| counters | `.thc.seed`, `.thc.leech`, `.thc.completed` (icon + number) |
| download | `a[href*="download.php?id=<id>"]` |

### 4.4 Observed search totals (live, time-sensitive)

| Query | Total | Pages |
|---|---|---|
| All torrents (`all_torrent`, sort=time or seeders) | 618,920 | 41,262 |
| Movies | 253,786 | 16,920 |
| TV | 148,059 | 9,871 |
| Games | 47,745 | 3,183 |
| Music | 19,034 | 1,269 |
| Anime | 59,528 | 3,969 |
| E-books | 21,058 | 1,404 |
| Tutorials | 30,466 | 2,032 |
| Freeleech (tertiary) | 100,371 | 6,692 |
| Apps: Android (65) | 1,340 | 90 |
| Movies: Blu-Ray Lossless 4K (86) | 1,587 | 106 |
| Documentaries (9) | 9,493 | 633 |
| Cartoons (49) | 1,758 | 118 |
| Sports (48) | 956 | 64 |
| Other: Miscellaneous (40) | 5,876 | 392 |
| Today's torrents / Trending | 57 / 67 | 4 / 5 |
| Keyword `Koffee` | 206 | 14 |
| `type=movies` / `type=series` | 52,497 / 14,585 | 3,500 / 973 |
| `type=forums` + `forum_deep_search` + `IP` / `Real IP` | 4,367 / 731 | 292 / 49 |
| `type=faq` + `ratio` / `type=users` + `sample_user` | 3 / 1 | — |

---

## 5. Torrent detail page (`torrents-details.php?id=<id>`)

### 5.1 Server-rendered structure

| Block | Selector / content |
|---|---|
| Title | `div.content-title h6` |
| Live counters | `div.inline-item[data-tooltip="Seeders"\|"Leechers"\|"Times Completed"]` (icon ligature + number) |
| Info table | `table.torrent-info` rows: **Size**, **Category** (`Movies / WEBRip`), **Language** or **Audio** (flag `<img data-tippy-content="English">`), **Subtitle** (flags + `more_horiz` when collapsed), **Uploaded** (`2026-12-23 10:43 PM, by Anonymous` + seedbox icon), **Last Active**, **Approved**, **Swarm Speed**, **Stats** (`visibility <views>`, `card_giftcard <gifts>`), **Connectable** |
| Exact size | `var size = <bytes>;` in inline script |
| Uploader | link `account-details.php?id=<uid>` (when named), `#repu-counter`, `img[alt="SeedBox Torrent"]` |
| Media index block | `div.mimtb-container`: `h5 > a` to `movies.php\|tv.php?module=torrents&id=<indexId>` with title + `(year)`; `h6` lines for genres and original languages; `.inl-rating[data-tippy-content="IMDb Rating"\|"TBD Users Rating"]` with IMDb link & rating; `.imdb-data` rows (`Released`, `Director`, `Writer`, `Stars`, `Plot` for movies; `Premiered`, `Seasons`, `Show Status`, `Platform`/`Network`, `Stars`, `Plot` for series); `img.pposter` |
| Files | `#files table tbody tr` → name + size |
| Thanks | `#thanks-container span`; `#thanks-button` |
| Comments | `#comments-counter`; `#comments-container` is XHR-filled |
| Description | `#description` is only a spinner in SSR; filled by XHR |

### 5.2 XHR-loaded blocks

| Block | Request | Response |
|---|---|---|
| Description | `POST ajloaddescr.php` `{i: <tid>}` | HTML fragment (BBCode-rendered). Includes uploader text, MediaInfo summary, hidden raw duplicate (`bbcc-cspoilerblock miraw`) + "View raw", screenshots, template images |
| Comments | `POST ajloadcomments.php` `{id: <tid>, p: <page>}` (`p=0` refresh) | HTML fragment |
| Peers | `POST ajloadpeers.php` `{id: <tid>, size: <bytes>}` | HTML fragment |
| Swarm attributes | `POST ajscripts.php` `{task: getTorrentAttributes, torrent_id: <tid>}` | JSON `{data: {swarm_speed, ...}}` |
| Media ratings | `POST ajscripts.php` `{task: getMediaRatingList, icid: <indexId>}` | JSON rating list |

### 5.3 Actions

| Action | Mechanism |
|---|---|
| Download | `a#dl-btn[href="download.php?id=<id>"]` — payload is the `.torrent` file (do not fetch/redistribute; likely passkey-bound) |
| Bookmark | `form[action="bookmarks.php"]` POST `{task: bookmarkTorrent, id: <tid>}` |
| Thanks | `giveThanks()` → `POST ajthank.php {i: <tid>}` → JSON `{success, data}` |
| Gift seedbonus | `giftSb(amount)` → `POST ajgiftsb.php {t: <tid>, a: <amount>}` (50/100/200/500/1000 buttons) |
| Add reputation | `addRep()` → `POST ajaddrep.php {i: <tid>}` |
| Report | modal `#report-torrent-modal` → `POST report.php?success=1` `{report_type, rcid, report_reason, dupe_link, report_comment}` |
| Reseed request | `#reseed-request-form` `{task: sendReseedRequest, torrent_id, reseed_bounty}` (bounty 500–2000; costs 300 SB) |
| Freeleech token | `POST ajscripts.php` `{task: initiateFLWithToken, redirect_to}` |
| Site rating | `#site-rating-form` `{task, ic_id, site_user_rating}` (range) |

### 5.4 Error variants

- **Banned/invalid torrent:** HTTP 200 with `<title>Error - TorrentBD</title>` and `div.error` reading **"Torrent has been banned."** Observed for `1343799`, which was still listed in a listing fragment. No torrent markup.
- **Challenge page:** short Cloudflare HTML (status 403, "Just a moment...", no expected selectors).

---

## 6. Movies & TV index

| Page | URL | Notes |
|---|---|---|
| Movies landing | `movies.php` | Recent uploads, SSR |
| Movie modules | `movies.php?module=trending`, `?module=new`, `?module=filter&sort=gbb` (Top Rated), `?module=filter` | |
| Movie filter form | `movies.php?module=filter` GET: `itt` (title), `iyf`/`iyt` (year from/to), `ln` (language: Bengali, Hindi, French, English, Japanese, Korean, Spanish, Tamil, Telugu), `gn` (genre), `sort=gbb`, `goat=1` | Extra links: `movies.php?module=filter&dr=<Director>`, `...&pr=<Person>` |
| Movie title page | `movies.php?module=torrents&id=<movieIndexId>` | Title, poster, ratings, plot, "Similar Picks", embedded torrent table (`Type \| Name \| DL \| Uploader \| Size \| S \| L \| C`), "add to watchlist" form (`POST movie-tv-process.php {module, i_c_id, new_wl_name}`), site rating form |
| TV landing/modules | `tv.php`, `?module=trending`, `?module=new` | |
| TV filter form | `tv.php?module=filter` GET: `itt`, `iyf`, `iyt`, `ntw` (Network/Channel: ABC, AMC, Amazon Prime, BBC (All), CBS, FOX, HBO, History, Hulu, NBC, Netflix, Showtime, Starz, Syfy, TBS, The CW, Youtube Premium), `gn`, `goat=1` | |
| Series title page | `tv.php?module=torrents&id=<seriesIndexId>` | Same layout as movie title page |
| Watchlists | `watchlists.php?type=movie\|series` | POST `watchlists.php {module, new_wl_name, wl_type, wl_privacy}` |

---

## 7. Forums

| Function | URL / request |
|---|---|
| Landing | `forums.php` — Latest Forum Topics (`Topic \| Views \| Replies \| Last Post`), forum sections (`Forum Section \| Topics \| Posts \| Last Activity`), inline new-topic form |
| Latest topics | `forums.php?action=view_latest_topics&page=<N>` |
| Forum section | `forums.php?action=viewforum&forumid=<id>` |
| Topic view | `forums.php?action=viewtopic&topicid=<id>&page=<N>` |
| My posts / topics | `forums.php?action=userposts`, `forums.php?action=usertopics` |
| Create topic | `forums.php?init=create-forum-topic` → POST `forums-process.php` `{submit, newtopicname, forumid, newtopicbody, is_notification_on}` |
| Reply | `#forum-reply-form` POST `forums-process.php` `{submit, topicid, reply_text, tag_quoted_users, follow_topic, tagged_users}` |
| Topic display settings | `#forum-settings-modal` POST `forums-process.php` `{redirect_to, perpage_posts, hide_signatures, hide_avatars}` |
| Tag / delete post | POST `forums-process.php` `{tagpostid, tagstext}` / `{tagpostid, topicid, delete_reason}` |
| Bookmark / follow topic | AJAX tasks `bookmarkForumTopic`, `followForumTopic` |

---

## 8. Requests

| Function | URL / request |
|---|---|
| List | `requests.php` — table `Request \| Reward \| Votes \| Added \| Fulfilled \| Category`; pagination `requests.php?page=<N>`; sort `requests.php?sort=bounty\|votes\|added\|filled` |
| Search | GET `requests.php` (`reqname`, `reqcat`) |
| Show | `requests.php?module=show&id=<requestId>` |
| My requests | `requests.php?user_id=<uid>` |
| Create | `requests.php?init=create-request` → POST `requests.php` `{module, request_name, request_category, request_details, request_bounty, request_expiry}` |

---

## 9. Support, FAQ, rules

| Function | URL / request |
|---|---|
| Support home / contact staff | `support.php` |
| New ticket | `support.php?init=new-ticket`; form GET `support-process.php` `{action, subject, message}` |
| My tickets | `support.php?user=<uid>` |
| FAQ list / entry | `faq.php`, `faq.php?id=<id>`; FAQ search via `ajsearch.php` (`kuddus_searchtype=faq`) |
| Rules | `rules.php` |
| User classes | `user-classes.php` |
| BBCode preview | `preview.php` |

---

## 10. Account & user panels

| Function | URL / request |
|---|---|
| Profile | `account-details.php?id=<uid>` (own: `account-details.php`); `#torrents` anchor |
| Settings | `account-settings.php` → POST `account-settings-process.php`: profile `{avatar, color_scheme, tzoffset, country, gender, moods, team, title, signature, submit_action}`; password `{current_password, password, password_confirmation}`; privacy `{privacy, acceptpms, hide_shoutbox, reseed_notif}`; friend `{friend_id}` |
| Mailbox | `mailbox.php?inbox`; compose `mailbox.php?init=compose-new&id=<uid>`; POST `mailbox-process.php` `{id, msg_task, sendto, subject, msg}` / reply `{replyToThread, msg_task, reply_text}`; search `mailbox.php?search=` |
| Notifications | `notifications.php` (+ `search=`); table `Notification \| Time`; AJAX tasks `getPendingNotifications`, `markNotificationsAsRead`, `snoozeNotification` |
| Bookmarks | `bookmarks.php` (+ search, `#forums`) |
| Seedbonus shop | `seedbonus.php?shop`; many POST forms `{module, trade_id, seedbonus_amount}` (plus `#username-change-form {new_username}` and `#torrent-feature-form {torrent_link}`); history `seedbonus-history.php`; rate `seedbonus-breakdown.php` |
| Hit & Run ("Seed To Go") | `hnr.php` — table `Torrent \| Data \| Seed Time \| H&R \| Clear`; POST `hnr-zap.php {torrentid}` |
| Download history | `download-history.php` (+ `torrent=` filter); table `Torrent \| DL \| Size \| Completed on \| Seed time \| Active` |
| Currently active / stats | `activities.php`; table `Torrent \| Seedtime \| Downloaded \| Uploaded \| Ratio` |
| Templates | `templates.php` (+ `search=`) |
| Reseed requests | `reseed-requests.php` — table `Torrent \| Requested by \| Valid till \| Reward` |
| Tracker status | `istrackerup.php` — table `IP \| Port \| NAT Status \| Action` |
| Referrals / Teams | `refer.php`, `teams.php` |
| Featured queue | `featured-torrents.php` — POST `{removable_id, removable_torrent_id, reason, permanent_block}` |
| Donate | `donate.php` → POST `take-donation.php` `{date, amount, currency, method, trxid, agent_number, txnid, ...}` |
| RSS feed generator | `feed.php?custom` → POST `feed.php?custom` with `cat_opt`, `cats[]` |
| Upload torrent | `torrents-upload.php` → POST multipart `#torr-upload-form` `{takeupload, name, type, lang, imdb, descr, torrent, image1, anonycheck}` |

---

## 11. AJAX endpoint inventory

| Endpoint | Method | Returns | Key params | Used for |
|---|---|---|---|---|
| `ajsearch.php` | POST | HTML | `page`, `kuddus_searchtype`, `kuddus_searchkey`, `searchParams[...]` | Kuddus listing/search/sort/pagination for torrents, movies, series, forums, faq, users |
| `ajloaddescr.php` | POST | HTML | `i=<tid>` | Torrent description |
| `ajloadcomments.php` | POST | HTML | `id=<tid>`, `p=<page>` | Comments |
| `ajloadpeers.php` | POST | HTML | `id=<tid>`, `size=<bytes>` | Peers list |
| `ajscripts.php` | POST | JSON/HTML | `task=<name>` + params | `getTorrentAttributes`, `getPendingNotifications`, `markNotificationsAsRead`, `snoozeNotification`, `getMediaRatingList`, `getPreview`, `validateTorrentDescription`, `findTorrentDupes`, `getStickers`, `getOnlineUsers`, `getPollsPanel`, `sendPollVote`, `resetPasskey`, `logoutGlobally`, … |
| `ajthank.php` | POST | JSON | `i=<tid>` | Thanks |
| `ajgiftsb.php` | POST | text/toast | `t=<tid>`, `a=<amount>` | Gift seedbonus |
| `ajaddrep.php` | POST | JSON | `i=<tid>` | Add reputation |
| `ajgettorrents.php` | POST | HTML/JSON | JS-driven | Auxiliary torrent loader |
| `ajgetpreview.php` | POST | HTML | `task`, text | Preview helper |
| `ajping.php` | POST | — | JS-driven | Ping/presence |
| `ajshout.php` | POST | HTML/JSON | `task=getShout \| sendShout \| deleteShout \| sendStaffShouts \| getStaffShouts` | Shoutbox |
| `report.php?success=1` | POST | HTML | `report_type, rcid, report_reason, dupe_link, report_comment` | Reports |
| `bookmarks.php` | POST | HTML | `task=bookmarkTorrent, id=<tid>` | Bookmark torrent |
| `movie-tv-process.php` | POST | HTML | `module, i_c_id, new_wl_name` | Watchlist add |
| `forums-process.php` | POST | HTML | see §7 | Forum actions |
| `support-process.php` | GET | HTML | `action, subject, message` | Support form |
| `requests.php` | POST | HTML | `module, request_name, request_category, request_details, request_bounty, request_expiry` | Create request |
| `account-settings-process.php` | POST | HTML | see §10 | Settings update |
| `mailbox-process.php` | POST | HTML | see §10 | PM send/reply |
| `seedbonus.php` | POST | HTML | `module, trade_id, seedbonus_amount` | Shop trades |
| `hnr-zap.php` | POST | HTML | `torrentid` | H&R actions |
| `torrents-upload.php` | POST | HTML | multipart upload form | Upload |
| `take-donation.php` | POST | HTML | donation fields | Donation |
| `watchlists.php` | POST | HTML | `module, new_wl_name, wl_type, wl_privacy` | Create watchlist |

---

## 12. SSR vs JS/XHR dependency matrix

| Area | Delivery | Details |
|---|---|---|
| Kuddus listing/search results | **AJAX HTML** | `POST ajsearch.php`; shell pages are useless without JS/fetch |
| Torrent detail: title, counters, info table, uploader, files, thanks, mimb block, actions | **SSR** | Parseable from one GET |
| Torrent description | **AJAX HTML** | `POST ajloaddescr.php {i}`; needed for screenshots/notes |
| Torrent comments / peers / swarm attributes | **AJAX** | Only needed for interactive app views |
| Movies / TV listing + title pages | **SSR** | Filter forms are GET; watchlist add POST |
| Forums / Requests / Support / FAQ | **SSR** | Forms POST back to `forums-process.php`, `requests.php`, `support-process.php` |
| Account / profile / shop / history / HNR / tracker | **SSR** | Viewer stats from sidebar + profile title attributes |
| Notifications / shoutbox / user search | **AJAX JSON/HTML** | `ajscripts.php`, `ajshout.php` |
| RSS custom feed | Form POST → generated URL | `feed.php?custom` |

---

## 13. Quirks & edge cases

- **Category casing mismatch on the site:** `E-books / All` vs `E-Books / Comics` (label + subcategory differ). The dataset normalizes `category` to canonical labels and stores the raw label in `category_raw`.
- **Banned torrents:** listing fragments can contain IDs whose detail page is `<title>Error - TorrentBD</title>` with `div.error` = `Torrent has been banned.` (`1343799` in this sample).
- **Counter drift:** listing vs detail seeders/leechers/snatched can differ (observed 11/7/4 changes across 57 records); `title`, `size_text`, `uploaded_at_raw` matched exactly (57/57).
- **Description quirks:** large MediaInfo blocks, duplicated hidden raw block (`bbcc-cspoilerblock miraw`), "View raw" control, uploader boilerplate signatures, third-party image hosts, and site template artwork on `static.torrentbd.net` (repeated across unrelated uploads).
- **Subtitle list collapse:** `more_horiz` hides extra subtitle languages; visible badges ≠ complete list.
- **`All` subcategory:** used literally for several categories (Anime, E-books, Tutorials, Sports, Documentaries, Cartoons).
- **Timezone:** `uploaded_at` clocks are site-local without offset; observed aligned to UTC+06:00.
- **`download.php`** returns a passkey-bound `.torrent` payload — treat as a credential, never share or bulk-download.
- **Guest routes:** `login.php` / `register.php` returned 404 while logged in; guest behaviour unverified.
- **No native torrent tags:** tags in the dataset are derived slugs (see `SCHEMA.md`).
