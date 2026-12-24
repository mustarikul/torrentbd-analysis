"""HTML parsers for TorrentBD listing, detail, description and viewer data.

All selectors were verified against the site's server-rendered markup.  The
only AJAX fragments used are ajsearch.php (listing HTML) and ajloaddescr.php
(description HTML).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urljoin, urlsplit

from lxml import html as LH

from .config import DESCRIPTION_CHAR_LIMIT, SITE_BASE, SITE_TZ_OFFSET_HOURS

SITE_TZ = timezone(timedelta(hours=SITE_TZ_OFFSET_HOURS))

_SIZE_UNITS = {
    "B": 1,
    "KB": 1000,
    "KIB": 1024,
    "MB": 1000**2,
    "MIB": 1024**2,
    "GB": 1000**3,
    "GIB": 1024**3,
    "TB": 1000**4,
    "TIB": 1024**4,
    "PB": 1000**5,
    "PIB": 1024**5,
}


def norm(value: str | None) -> str:
    return " ".join((value or "").split()).strip()


def slug(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")


# Top-level category labels are normalized because the site itself mixes
# capitalizations ("E-books: All" vs "E-Books: Comics").
CATEGORY_LABELS = [
    "Movies", "TV", "Games", "Music", "Anime", "E-books", "Tutorials",
    "Apps", "Sports", "Other", "Documentaries", "Cartoons",
]
_CANONICAL_CATEGORY = {label.lower(): label for label in CATEGORY_LABELS}


def canonical_category(raw: str | None) -> tuple[str | None, str | None]:
    """Return (normalized label, raw label) for a detail-page Category value."""
    if raw is None:
        return None, None
    raw_clean = norm(raw)
    return _CANONICAL_CATEGORY.get(raw_clean.lower(), raw_clean), raw_clean


def parse_size_bytes(text: str | None) -> int | None:
    m = re.search(r"([\d.]+)\s*([KMGTP]?i?B)\b", text or "", re.I)
    if not m:
        return None
    value = float(m.group(1))
    unit = m.group(2).upper()
    return int(round(value * _SIZE_UNITS[unit]))


def parse_site_datetime(raw: str | None) -> str | None:
    """Parse site-local 'YYYY-MM-DD h:mm AM/PM' into an ISO-8601 string.

    TorrentBD displays clock times without an offset.  Comparing the live
    site clock with UTC indicated UTC+06:00; the offset is
    configurable with TBD_SITE_TZ_OFFSET_HOURS.
    """
    m = re.search(r"(\d{4}-\d{2}-\d{2} \d{1,2}:\d{2} [AP]M)", raw or "")
    if not m:
        return None
    try:
        dt = datetime.strptime(m.group(1), "%Y-%m-%d %I:%M %p")
    except ValueError:
        return None
    return dt.replace(tzinfo=SITE_TZ).isoformat()


def _int_from_icon_div(node) -> int:
    if node is None:
        return 0
    m = re.search(r"([\d,]+)\s*$", norm(node.text_content()))
    return int(m.group(1).replace(",", "")) if m else 0


def _strip_icon_text(value: str) -> str:
    value = norm(value)
    # Material icon ligatures appear as words inside .text_content().
    return re.sub(r"^(?:insert_drive_file|file_upload|file_download|done_all|visibility|card_giftcard|arrow_drop_up)\s+", "", value).strip()


# ---------------------------------------------------------------------------
# Listing (ajsearch.php HTML fragment)
# ---------------------------------------------------------------------------
def parse_listing(html_text: str) -> dict[str, Any]:
    doc = LH.fromstring(html_text or "<div></div>")
    rows: list[dict[str, Any]] = []
    for tr in doc.xpath('//table[contains(@class,"kuddus-torrents-table")]//tr'):
        anchors = tr.xpath('.//a[contains(@href,"torrents-details.php") and contains(@class,"ttorr-title")]')
        if not anchors:
            continue
        a = anchors[0]
        m = re.search(r"[?&]id=(\d+)", a.get("href") or "")
        if not m:
            continue
        cat_img = tr.xpath('.//img[contains(@class,"cat-pic-img")]')
        size_el = tr.xpath('.//*[@title="File Size"]')
        uploaded = tr.xpath('.//*[contains(@class,"uploaded-by")]')
        up_anchor = uploaded[0].xpath('.//a[contains(@href,"account-details.php")]') if uploaded else []
        up_time = uploaded[0].xpath('.//span[@title]') if uploaded else []
        flags: list[str] = []
        for icon in tr.xpath('.//img[contains(@class,"rel-icon")]'):
            if icon.get("alt") and icon.get("alt") not in flags:
                flags.append(icon.get("alt"))
        if up_anchor:
            uploader, anonymous = norm(up_anchor[0].text_content()), False
        elif uploaded and "Anonymous" in norm(uploaded[0].text_content()):
            uploader, anonymous = "Anonymous", True
        else:
            uploader, anonymous = None, False
        rows.append({
            "id": int(m.group(1)),
            "title": norm(a.text_content()),
            "listing_category": cat_img[0].get("title") if cat_img else None,
            "size_text": _strip_icon_text(size_el[0].text_content()) if size_el else None,
            "flags": flags,
            "freeleech": "FL" in flags,
            "uploader": uploader,
            "uploader_anonymous": anonymous,
            "uploaded_at_raw": up_time[0].get("title") if up_time else None,
            "seeders": _int_from_icon_div(tr.xpath('.//div[contains(@class,"seed")]')[0] if tr.xpath('.//div[contains(@class,"seed")]') else None),
            "leechers": _int_from_icon_div(tr.xpath('.//div[contains(@class,"leech")]')[0] if tr.xpath('.//div[contains(@class,"leech")]') else None),
            "snatched": _int_from_icon_div(tr.xpath('.//div[contains(@class,"completed")]')[0] if tr.xpath('.//div[contains(@class,"completed")]') else None),
            "download_link": urljoin(SITE_BASE, tr.xpath('.//a[contains(@href,"download.php")]/@href')[0]) if tr.xpath('.//a[contains(@href,"download.php")]/@href') else None,
        })
    counter = doc.xpath('//*[contains(@class,"kuddus-results-counter")]')
    total = None
    if counter:
        m = re.search(r"([\d,]+)", norm(counter[0].text_content()))
        if m:
            total = int(m.group(1).replace(",", ""))
    pager = [int(x) for x in doc.xpath('//*[contains(@class,"aj-paginator")]/@data-paginate-to') if str(x).isdigit()]
    return {
        "rows": rows,
        "total_results": total,
        "page_count_hint": max(pager) if pager else None,
        "has_results": bool(rows) or bool(counter and total == 0),
        "raw_length": len(html_text or ""),
    }


# ---------------------------------------------------------------------------
# Viewer (logged-in sidebar and profile page)
# ---------------------------------------------------------------------------
def _extract_bytes_from_title(title: str) -> tuple[int | None, str | None]:
    m = re.search(r"Total\s+(?:Upload|Download)\s*:\s*([\d.]+)\s*([KMGTP]?i?B)", title or "", re.I)
    if not m:
        return None, None
    text = f"{m.group(1)} {m.group(2)}"
    return parse_size_bytes(text), text


def parse_viewer(home_html: str | None, account_html: str | None = None) -> dict[str, Any] | None:
    home = LH.fromstring(home_html) if home_html else None
    acct = LH.fromstring(account_html) if account_html else None
    viewer: dict[str, Any] = {
        "username": None,
        "rank": None,
        "ratio": None,
        "uploaded_bytes": None,
        "downloaded_bytes": None,
        "bonus_points": None,
        "uploaded_text": None,
        "downloaded_text": None,
        "bonus_points_text": None,
        "user_id": None,
    }

    if home is not None:
        table = home.xpath('//table[contains(@class,"profile-info-table")]')
        if table:
            for tr in table[0].xpath("./tr"):
                tds = tr.xpath("./td")
                if len(tds) < 2:
                    continue
                label = norm(tds[0].text_content()).lower()
                value = norm(tds[1].text_content())
                if label == "uploaded":
                    viewer["uploaded_text"] = value
                    viewer["uploaded_bytes"] = parse_size_bytes(value)
                elif label == "downloaded":
                    viewer["downloaded_text"] = value
                    viewer["downloaded_bytes"] = parse_size_bytes(value)
                elif label == "ratio":
                    try:
                        viewer["ratio"] = float(value)
                    except ValueError:
                        pass
                elif label == "seedbonus":
                    try:
                        viewer["bonus_points"] = float(value)
                        viewer["bonus_points_text"] = value
                    except ValueError:
                        pass
        title_el = home.xpath('//span[contains(@class,"card-title")]//span[contains(@class,"tbdrank")]')
        if title_el:
            viewer["username"] = norm(title_el[0].text_content())
        # Top-bar account button carries the viewer's numeric user ID.
        uid_a = home.xpath('//a[contains(@class,"accc-btn") and contains(@href,"account-details.php?id=")]/@href')
        if uid_a:
            uid_m = re.search(r"id=(\d+)", uid_a[0])
            if uid_m:
                viewer["user_id"] = int(uid_m.group(1))
        rank_el = home.xpath('//*[@id="left-block-container"]//span[contains(@class,"tbdrank")]')
        if rank_el:
            # The sidebar repeats username then rank; pick the text that is not the username.
            for el in rank_el:
                txt = norm(el.text_content())
                if txt and txt != viewer.get("username"):
                    viewer["rank"] = txt
                    break

    if acct is not None:
        h5 = acct.xpath('//h5[.//span[contains(@class,"tbdrank")]]')
        if h5:
            name_el = h5[0].xpath('.//span[contains(@class,"tbdrank")]')
            if name_el:
                viewer["username"] = norm(name_el[0].text_content())
            rank_el = h5[0].xpath('.//*[contains(@class,"u-rank-text")]')
            if rank_el:
                viewer["rank"] = norm(rank_el[0].text_content())
        for wrapper in acct.xpath('//div[contains(@class,"crc-wrapper")]'):
            title = wrapper.get("title") or ""
            if title.startswith("Total Upload:"):
                b, t = _extract_bytes_from_title(title)
                if b is not None:
                    viewer["uploaded_bytes"], viewer["uploaded_text"] = b, t
            elif title.startswith("Total Download:"):
                b, t = _extract_bytes_from_title(title)
                if b is not None:
                    viewer["downloaded_bytes"], viewer["downloaded_text"] = b, t
            elif title.startswith("Ratio:"):
                try:
                    viewer["ratio"] = float(title.split(":", 1)[1].strip())
                except ValueError:
                    pass
            elif title.startswith("Seedbonus:"):
                try:
                    viewer["bonus_points"] = float(title.split(":", 1)[1].strip())
                except ValueError:
                    pass
                val = norm(wrapper.xpath('.//*[contains(@class,"cr-value")]/text()')[0]) if wrapper.xpath('.//*[contains(@class,"cr-value")]') else None
                if val:
                    viewer["bonus_points_text"] = val
        if viewer.get("username"):
            # Profile canonical link (also provides user ID).
            for a in acct.xpath('//a[contains(@href,"account-details.php?id=")]'):
                m = re.search(r"id=(\d+)", a.get("href") or "")
                if m and viewer["username"] in norm(a.text_content()):
                    viewer["user_id"] = int(m.group(1))
                    break

    if not viewer["username"] and viewer["ratio"] is None and viewer["uploaded_bytes"] is None:
        return None
    return viewer


# ---------------------------------------------------------------------------
# Description fragment (ajloaddescr.php)
# ---------------------------------------------------------------------------
SITE_TEMPLATE_IMAGE_HOSTS = {"static.torrentbd.net"}


def _description_parts(desc_html: str) -> tuple[str, list[str], list[str]]:
    """Return (cleaned text, uploader screenshots, site template images).

    Images on ``static.torrentbd.net`` are the site's own description
    template/separator artwork (the same handful of URLs repeat across many
    unrelated uploads), so they are kept separate from uploader screenshots.
    """
    if not desc_html or not desc_html.strip():
        return "", [], []

    # Images come from the original fragment (before stripping hidden blocks).
    dd_images = LH.fromstring(desc_html)
    images: list[str] = []
    template_images: list[str] = []
    for src in dd_images.xpath("//img/@src"):
        u = urljoin(SITE_BASE, (src or "").strip())
        if not u.startswith(("http://", "https://")):
            continue
        if "/images/smilies/" in u:
            continue
        host = (urlsplit(u).hostname or "").lower()
        bucket = template_images if host in SITE_TEMPLATE_IMAGE_HOSTS else images
        if u not in bucket:
            bucket.append(u)

    # Add spaces at block boundaries before flattening text.  lxml's
    # text_content() otherwise concatenates adjacent block labels and values.
    spaced = re.sub(
        r"(?is)<\s*(?:br\s*/?|/(?:p|div|h[1-6]|li|tr|td|blockquote|section|article))\s*>",
        " ",
        desc_html,
    )
    dd = LH.fromstring(spaced)
    for el in dd.xpath("//script|//style|//noscript"):
        el.drop_tree()
    # The "raw" MediaInfo is a duplicate hidden block.  Keep the formatted
    # summary but drop the raw copy and the "View raw" control.
    for el in dd.xpath(
        '//*[contains(@class,"bbcc-cspoilerblock") and contains(@class,"miraw")]'
        ' | //*[contains(@class,"bbcc-cspoilertrg")]'
    ):
        el.drop_tree()
    clean = norm(dd.text_content())
    return clean, images, template_images


# ---------------------------------------------------------------------------
# Torrent detail page
# ---------------------------------------------------------------------------
def _languages_from_cell(cell) -> tuple[list[str] | None, bool]:
    if cell is None:
        return None, False
    langs: list[str] = []
    for img in cell.xpath(".//img[@data-tippy-content]"):
        v = norm(img.get("data-tippy-content"))
        if v and v not in langs:
            langs.append(v)
    cell_text = norm(cell.text_content())
    truncated = bool(re.search(r"\bmore_horiz\b", cell_text)) or bool(
        cell.xpath('.//i[contains(@class,"material-icons") and contains(normalize-space(.),"more_horiz")]')
    )
    if not langs:
        # Some rows have plain comma-separated text rather than flag images.
        for icon_text in ("more_horiz", "arrow_drop_up", "..."):
            cell_text = cell_text.replace(icon_text, " ")
        cell_text = norm(cell_text).strip(",")
        if cell_text:
            langs = [x.strip() for x in cell_text.split(",") if x.strip()]
    return (langs or None), truncated


def _derive_tags(record: dict[str, Any], title: str, index_metadata: dict[str, Any] | None) -> list[str]:
    tags: list[str] = []

    skip_tags = {"all", "n-a", "na", "none", "unknown", "null"}

    def add(value: str) -> None:
        s = slug(value)
        if s and s not in skip_tags and s not in tags:
            tags.append(s)

    add(record.get("category") or "")
    add(record.get("subcategory") or "")
    if index_metadata:
        for g in index_metadata.get("genres") or []:
            add(g)
        for lang in index_metadata.get("languages") or []:
            add(lang)
    for lang in record.get("audio_languages") or []:
        add(lang)
    if record.get("freeleech"):
        add("freeleech")
    title_l = (title or "").lower()
    token_map = [
        ("2160p", r"\b2160p\b"), ("1080p", r"\b1080p\b"), ("720p", r"\b720p\b"), ("480p", r"\b480p\b"),
        ("4k", r"\b4k\b"), ("bluray", r"\bblu-?ray\b"), ("web-dl", r"\bweb[- .]?dl\b"),
        ("webrip", r"\bweb[- .]?rip\b"), ("hdrip", r"\bhd[- .]?rip\b"), ("dvdrip", r"\bdvd[- .]?rip\b"),
        ("hdtv", r"\bhdtv\b"), ("remux", r"\bremux\b"), ("x264", r"\bx264\b"), ("x265", r"\bx265\b"),
        ("hevc", r"\bhevc\b"), ("av1", r"\bav1\b"), ("hdr", r"\bhdr\b"),
        ("dolby-vision", r"\b(?:dv|dovi|dolby vision)\b"), ("atmos", r"\batmos\b"),
        ("flac", r"\bflac\b"), ("epub", r"\bepub\b"), ("pdf", r"\bpdf\b"), ("apk", r"\bapk\b"), ("iso", r"\biso\b"),
    ]
    for tag, pattern in token_map:
        if re.search(pattern, title_l):
            add(tag)
    return tags


def _index_metadata(doc) -> dict[str, Any] | None:
    blocks = doc.xpath('//*[contains(@class,"mimtb-container")]')
    if not blocks:
        return None
    mi = blocks[0]
    idx: dict[str, Any] = {}
    h5a = mi.xpath(".//h5//a")
    if h5a:
        idx_title = re.sub(r"\s*open_in_new\s*$", "", norm(h5a[0].text_content())).strip()
        idx["index_title"] = idx_title
        ym = re.search(r"\((\d{4})\)\s*$", idx_title)
        idx["year"] = int(ym.group(1)) if ym else None
        idx["index_url"] = urljoin(SITE_BASE, h5a[0].get("href") or "")
    h6s = [norm(h.text_content()) for h in mi.xpath(".//h6")]
    idx["genres"] = [x.strip() for x in (h6s[0] if h6s else "").split(",") if x.strip()]
    idx["languages"] = [x.strip() for x in (h6s[1] if len(h6s) > 1 else "").split(",") if x.strip()]
    ratings = []
    for ir in mi.xpath('.//*[contains(@class,"inl-rating")][@data-tippy-content]'):
        a = ir.xpath(".//a")
        url = urljoin(SITE_BASE, a[0].get("href") or "") if a else None
        ratings.append({"source": norm(ir.get("data-tippy-content")), "value": norm(ir.text_content()), "url": url})
    idx["ratings"] = ratings
    for r in ratings:
        if r["source"] == "IMDb Rating":
            im = re.search(r"(tt\d+)", r["url"] or "")
            idx["imdb_id"] = im.group(1) if im else None
            vm = re.match(r"\s*([\d.]+)", r["value"])
            try:
                idx["imdb_rating"] = float(vm.group(1)) if vm else None
            except ValueError:
                idx["imdb_rating"] = None
    poster = mi.xpath('.//img[contains(@class,"pposter")]/@src')
    idx["poster_url"] = urljoin(SITE_BASE, poster[0]) if poster else None
    details: dict[str, str] = {}
    for d in mi.xpath('.//*[contains(@class,"imdb-data")]'):
        labels = d.xpath('./*[contains(@class,"imdb-data-label")]')
        if not labels:
            continue
        label_raw = norm(labels[0].text_content())
        label = label_raw.rstrip(":").strip()
        dtxt = norm(d.text_content())
        val = dtxt[len(label_raw):].strip() if dtxt.startswith(label_raw) else dtxt
        val = re.sub(r"\s*open_in_new\s*$", "", val).strip()
        if val and label not in details:
            details[label] = val
    idx["details"] = details
    if "Plot" in details:
        idx["plot"] = details["Plot"]
    return idx


def parse_detail(html_text: str, desc_html: str, tid: int, desc_limit: int = DESCRIPTION_CHAR_LIMIT) -> dict[str, Any]:
    doc = LH.fromstring(html_text or "<html><body></body></html>")
    record: dict[str, Any] = {"id": int(tid)}

    title_nodes = doc.xpath('//div[contains(@class,"content-title")]/h6')
    record["title"] = norm(title_nodes[0].text_content()) if title_nodes else None
    if not record["title"]:
        page_title = norm(" ".join(doc.xpath("//title/text()")))
        err_nodes = doc.xpath('//*[contains(@class,"error") or contains(@class,"alert")]')
        err_text = "; ".join(norm(e.text_content()) for e in err_nodes if norm(e.text_content()))[:200]
        raise ValueError(
            f"detail page for {tid} has no .content-title h6 (login/challenge/error page; "
            f"title={page_title!r}, message={err_text!r})"
        )

    # Seeders / leechers / completed counters.
    stat_map = {"Seeders": "seeders", "Leechers": "leechers", "Times Completed": "snatched"}
    stats: dict[str, int | None] = {v: None for v in stat_map.values()}
    for el in doc.xpath('//div[contains(@class,"inline-item")]'):
        key = stat_map.get(el.get("data-tooltip") or "")
        if key:
            nums = re.findall(r"\d[\d,]*", norm(el.text_content()))
            stats[key] = int(nums[-1].replace(",", "")) if nums else None
    record.update(stats)

    # Metadata table.
    info: dict[str, Any] = {}
    tables = doc.xpath('//table[contains(@class,"torrent-info")]')
    if tables:
        for tr in tables[0].xpath("./tr"):
            cells = tr.xpath("./td|./th")
            if len(cells) >= 2:
                info[norm(cells[0].text_content()).rstrip(" :")] = cells[1]

    def row_text(key: str) -> str | None:
        return norm(info[key].text_content()) if key in info else None

    size_row = row_text("Size")
    size_match = re.search(r"[\d.]+\s*[KMGTP]?i?B", size_row or "")
    record["size_text"] = size_match.group(0) if size_match else size_row
    cat_raw = row_text("Category")
    if cat_raw and " / " in cat_raw:
        top, sub = cat_raw.split(" / ", 1)
        record["category"], record["subcategory"] = canonical_category(top)[0], sub.strip()
    else:
        record["category"], record["subcategory"] = canonical_category(cat_raw)[0], None
    record["category_raw"] = cat_raw

    # The exact byte count is embedded in the page's JavaScript.
    sm = re.search(r"\bvar\s+size\s*=\s*(\d+)\s*;", html_text or "")
    record["size_bytes"] = int(sm.group(1)) if sm else parse_size_bytes(record["size_text"])

    record["freeleech"] = bool(doc.xpath('//*[@id="fl-disclaimer"]')) or bool(
        tables and tables[0].xpath('.//img[contains(@src,"free.gif") or @alt="Freeleech"]')
    )

    uploaded_cell = info.get("Uploaded")
    uploaded_text = row_text("Uploaded") or ""
    record["uploaded_at_raw"] = uploaded_text.split(", by")[0].strip() if uploaded_text else None
    record["uploaded_at"] = parse_site_datetime(record["uploaded_at_raw"])
    uploader_anchor = uploaded_cell.xpath('.//a[contains(@href,"account-details.php")]') if uploaded_cell is not None else []
    if uploader_anchor:
        record["uploader"] = norm(uploader_anchor[0].text_content())
        record["uploader_anonymous"] = False
        um = re.search(r"id=(\d+)", uploader_anchor[0].get("href") or "")
        record["uploader_id"] = int(um.group(1)) if um else None
    elif "Anonymous" in uploaded_text:
        record["uploader"], record["uploader_id"], record["uploader_anonymous"] = "Anonymous", None, True
    else:
        record["uploader"], record["uploader_id"], record["uploader_anonymous"] = None, None, False
    rep = doc.xpath('//*[@id="repu-counter"]')
    if rep:
        rm = re.search(r"\d[\d,]*", norm(rep[0].text_content()))
        record["uploader_reputation"] = int(rm.group(0).replace(",", "")) if rm else None
    else:
        record["uploader_reputation"] = None
    record["seedbox_uploader"] = bool(uploaded_cell is not None and uploaded_cell.xpath('.//img[contains(@src,"seedbox")]'))

    audio_cell = info.get("Language") if "Language" in info else info.get("Audio")
    audio, _ = _languages_from_cell(audio_cell)
    subs, subs_truncated = _languages_from_cell(info.get("Subtitle"))
    record["audio_languages"] = audio
    record["subtitle_languages"] = subs
    record["subtitle_languages_truncated"] = subs_truncated

    views = gifted = None
    stats_cell = info.get("Stats")
    if stats_cell is not None:
        vm = re.search(r"visibility\s+([\d,]+)", norm(stats_cell.text_content()))
        views = int(vm.group(1).replace(",", "")) if vm else None
        sbid = stats_cell.xpath('.//*[@id="sbgift-counter"]')
        if sbid:
            sm2 = re.search(r"\d[\d,]*", norm(sbid[0].text_content()))
            gifted = int(sm2.group(0).replace(",", "")) if sm2 else None
    record["views"], record["seedbonus_gifted"] = views, gifted
    record["last_active_text"] = row_text("Last Active")
    record["approved_at_raw"] = row_text("Approved")
    record["approved_at"] = parse_site_datetime(record["approved_at_raw"])
    record["details_url"] = f"{SITE_BASE}torrents-details.php?id={int(tid)}"
    record["download_page_or_link_pattern"] = f"{SITE_BASE}download.php?id={int(tid)}"

    comments_counter = doc.xpath('//*[@id="comments-counter"]')
    record["comments_count"] = int(re.sub(r"\D", "", comments_counter[0].text_content()) or 0) if comments_counter else None
    thanks_nodes = doc.xpath('//*[@id="thanks-container"]')
    thanks = [norm(x.text_content()).rstrip(",") for x in thanks_nodes[0].xpath("./span")] if thanks_nodes else []
    record["thanks_count"] = len(thanks)

    files: list[dict[str, str]] = []
    file_tables = doc.xpath('//*[@id="files"]//table')
    if file_tables:
        for tr in file_tables[0].xpath(".//tbody/tr"):
            cells = tr.xpath("./td")
            if len(cells) >= 2:
                files.append({"name": norm(cells[0].text_content()), "size_text": norm(cells[1].text_content())})
    record["file_count"] = len(files)
    record["files_sample"] = files[:5]

    idx = _index_metadata(doc)
    record["index_metadata"] = idx

    clean_desc, images, template_images = _description_parts(desc_html)
    record["screenshot_urls"] = images
    record["description_template_images"] = template_images
    record["description_clean_length"] = len(clean_desc)
    notes_parts: list[str] = []
    if idx and idx.get("plot"):
        notes_parts.append("Plot: " + idx["plot"])
    if clean_desc:
        notes_parts.append(clean_desc)
    notes = norm(" ".join(notes_parts))
    record["description_truncated"] = len(notes) > desc_limit
    record["description_or_notes"] = (notes[: desc_limit - 3].rstrip() + "...") if record["description_truncated"] else (notes or None)
    record["tags"] = _derive_tags(record, record["title"], idx)
    return record
