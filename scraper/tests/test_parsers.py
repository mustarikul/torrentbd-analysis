"""Offline unit tests for parsers, schema helpers and safety checks.

Run from the ``scraper`` directory::

    python3 -m unittest tests.test_parsers -v
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from torrentbd_scraper import parsers as P  # noqa: E402
from torrentbd_scraper.client import listing_form  # noqa: E402
from torrentbd_scraper.config import QuerySpec, safe_output_dir  # noqa: E402
from torrentbd_scraper.scraper import _csv_cell, validate_records  # noqa: E402

LISTING_HTML = """
<div class="kuddus-results-counter">&#128269; 1,234</div>
<table class="kuddus-torrents-table"><tbody>
<tr>
  <td><img class="cat-pic-img" title="Movies: WEBRip" src="cat.png"></td>
  <td>
    <a class="ttorr-title" href="torrents-details.php?id=999&amp;hit=1">Example Movie 2026 1080p WEB-DL x264-GRP</a>
    <img class="rel-icon" alt="FL" src="fl.gif">
    <span class="uploaded-by"><a href="account-details.php?id=42">UploaderOne</a>
      <span title="2026-12-23 10:43 PM">2m ago</span></span>
    <div class="blue100 inline-block" title="File Size"><i class="material-icons">insert_drive_file</i> 4.59 GiB</div>
    <div class="thc seed inline" title="Seeders online"><i class="material-icons">file_upload</i> 12</div>
    <div class="thc leech inline" title="Leechers"><i class="material-icons">file_download</i> 3</div>
    <div class="thc completed inline" title="Total completed"><i class="material-icons">done_all</i> 1,234</div>
    <a href="download.php?id=999">download</a>
  </td>
</tr>
<tr>
  <td><img class="cat-pic-img" title="Other: Miscellaneous" src="cat.png"></td>
  <td>
    <a class="ttorr-title" href="torrents-details.php?id=1000">Another Thing</a>
    <span class="uploaded-by">Anonymous <span title="2026-12-20 08:00 AM">3d ago</span></span>
    <div class="blue100 inline-block" title="File Size"><i class="material-icons">insert_drive_file</i> 10 MiB</div>
    <div class="thc seed inline"><i class="material-icons">file_upload</i> 0</div>
    <div class="thc leech inline"><i class="material-icons">file_download</i> 0</div>
    <div class="thc completed inline"><i class="material-icons">done_all</i> 0</div>
    <a href="download.php?id=1000">download</a>
  </td>
</tr>
</tbody></table>
<ul>
  <li class="waves-effect paginator nl aj-paginator active" data-paginate-to="1">1</li>
  <li class="waves-effect paginator nl aj-paginator" data-paginate-to="83">83</li>
</ul>
"""

DETAIL_HTML = """
<html><head><title>Example Movie - TorrentBD</title></head><body>
<div class="content-title"><h6>  Example Movie 2026 1080p WEB-DL x264-GRP </h6></div>
<div class="inline-item green100 tooltipped mr-20" data-tooltip="Seeders">file_upload 12</div>
<div class="inline-item red100 tooltipped mr-20" data-tooltip="Leechers">file_download 3</div>
<div class="inline-item orange100 tooltipped mr" data-tooltip="Times Completed">done_all 1,234</div>
<table class="torrent-info">
  <tr><td>Size</td><td>4.59 GiB</td></tr>
  <tr><td>Category</td><td>E-Books / Comics</td></tr>
  <tr><td>Audio</td><td><img src="english.png" data-tippy-content="English"><img src="hindi.png" data-tippy-content="Hindi"></td></tr>
  <tr><td>Subtitle</td><td><img data-tippy-content="English"><img data-tippy-content="Arabic"><i class="material-icons">more_horiz</i></td></tr>
  <tr><td>Uploaded</td><td>2026-12-23 10:43 PM, by <a href="account-details.php?id=42">UploaderOne</a> <img src="images/seedbox.png" alt="SeedBox Torrent"></td></tr>
  <tr><td>Stats</td><td>visibility 7 card_giftcard <span id="sbgift-counter">50</span></td></tr>
  <tr><td>Approved</td><td>2026-12-23 11:00 PM</td></tr>
  <tr><td>Last Active</td><td>2m ago</td></tr>
</table>
<div class="mimtb-container">
  <h5><a href="movies.php?module=torrents&amp;id=123">Example Movie (2026) open_in_new</a></h5>
  <h6>Action, Comedy</h6><h6>English</h6>
  <div class="inl-rating" data-tippy-content="IMDb Rating"><a href="https://www.imdb.com/title/tt1234567">7.5 (1.2K votes)</a></div>
  <div class="inl-rating" data-tippy-content="TBD Users Rating"><a href="#site-rating-modal">&#8212;</a></div>
  <img class="pposter" src="https://example.com/poster.jpg">
  <div class="imdb-data"><span class="imdb-data-label">Released:</span> Dec 23, 2026</div>
  <div class="imdb-data"><span class="imdb-data-label">Plot:</span> A test plot. <i class="material-icons">open_in_new</i></div>
</div>
<div id="repu-counter">123</div>
<div id="files"><table><tbody><tr><td>movie.mkv</td><td>4.59 GiB</td></tr></tbody></table></div>
<div id="thanks-container"><span>alice,</span><span>bob</span></div>
<div id="comments-counter">3</div>
<a id="dl-btn" href="download.php?id=999">Download</a>
<script>var size = 4924967053; </script>
</body></html>
"""

DESC_HTML = """
<div>
  <p>Story text here.</p><br>
  <hr><center><img src="https://static.torrentbd.net/abc123.png"></center><hr>
  <a href="https://ibb.co/x"><img src="https://i.ibb.co/x/shot1.png"></a>
  <img src="https://i.ibb.co/x/shot2.png">
  <img src="https://www.torrentbd.net/images/smilies/smile.png">
  <div class="bbcc-cspoilerblock miraw">RAWDUPLICATE</div>
  <div class="bbcc-cspoilertrg">View raw</div>
</div>
"""

HOME_HTML = """
<div id="left-block-container">
  <span class="card-title"><span class="tbdrank power-user">tester</span></span>
  <p title="User Class"><span class="tbdrank power-user">Power User</span></p>
  <a class="accc-btn" href="account-details.php?id=77">account_circle</a>
  <table class="profile-info-table">
    <tr><td>Uploaded</td><td>1.50 GiB</td></tr>
    <tr><td>Downloaded</td><td>512 MiB</td></tr>
    <tr><td>Ratio</td><td>3.00</td></tr>
    <tr><td>Seedbonus</td><td>42.5</td></tr>
  </table>
</div>
"""

ACCOUNT_HTML = """
<h5><span class="tbdrank">tester</span> <span class="u-rank-text">Power User</span></h5>
<div class="crc-wrapper" title="Total Upload: 1.5000 GiB"><span class="cr-value">1.50 GiB</span></div>
<div class="crc-wrapper" title="Total Download: 512.0000 MiB"><span class="cr-value">512 MiB</span></div>
<div class="crc-wrapper" title="Ratio: 3.0000"><span class="cr-value">3.00</span></div>
<div class="crc-wrapper" title="Seedbonus: 42.5"><span class="cr-value">42.5</span></div>
"""


class ListingTests(unittest.TestCase):
    def test_parse_listing(self):
        parsed = P.parse_listing(LISTING_HTML)
        self.assertEqual(parsed["total_results"], 1234)
        self.assertEqual(parsed["page_count_hint"], 83)
        self.assertEqual(len(parsed["rows"]), 2)
        row = parsed["rows"][0]
        self.assertEqual(row["id"], 999)
        self.assertEqual(row["title"], "Example Movie 2026 1080p WEB-DL x264-GRP")
        self.assertEqual(row["listing_category"], "Movies: WEBRip")
        self.assertEqual(row["flags"], ["FL"])
        self.assertTrue(row["freeleech"])
        self.assertEqual(row["size_text"], "4.59 GiB")
        self.assertEqual(row["uploader"], "UploaderOne")
        self.assertFalse(row["uploader_anonymous"])
        self.assertEqual(row["uploaded_at_raw"], "2026-12-23 10:43 PM")
        self.assertEqual((row["seeders"], row["leechers"], row["snatched"]), (12, 3, 1234))
        self.assertEqual(row["download_link"], "https://www.torrentbd.net/download.php?id=999")
        anon = parsed["rows"][1]
        self.assertEqual(anon["uploader"], "Anonymous")
        self.assertTrue(anon["uploader_anonymous"])
        self.assertEqual(anon["size_text"], "10 MiB")

    def test_listing_form(self):
        q = QuerySpec("x", 3, page=2, torrentcats=("Movies", "86"), tertiary_filters=("freeleech",), extra_params={"searchParams[genre]": "Action"})
        fields = dict(listing_form(q))
        self.assertEqual(fields["page"], "2")
        self.assertEqual(fields["kuddus_searchtype"], "torrents")
        self.assertEqual(fields["searchParams[sortBy]"], "time")
        self.assertEqual(fields["searchParams[special_filters]"], "all_torrent")
        self.assertEqual(fields["searchParams[torrentcats][0]"], "Movies")
        self.assertEqual(fields["searchParams[torrentcats][1]"], "86")
        self.assertEqual(fields["searchParams[tertiary_filters][0]"], "freeleech")
        self.assertEqual(fields["searchParams[genre]"], "Action")


class DetailTests(unittest.TestCase):
    def setUp(self):
        self.rec = P.parse_detail(DETAIL_HTML, DESC_HTML, 999, desc_limit=1500)

    def test_core_fields(self):
        r = self.rec
        self.assertEqual(r["id"], 999)
        self.assertEqual(r["title"], "Example Movie 2026 1080p WEB-DL x264-GRP")
        self.assertEqual(r["category"], "E-books")          # canonicalized from "E-Books"
        self.assertEqual(r["category_raw"], "E-Books / Comics")
        self.assertEqual(r["subcategory"], "Comics")
        self.assertEqual(r["size_text"], "4.59 GiB")
        self.assertEqual(r["size_bytes"], 4924967053)      # exact value from var size
        self.assertEqual((r["seeders"], r["leechers"], r["snatched"]), (12, 3, 1234))
        self.assertEqual(r["uploaded_at"], "2026-12-23T22:43:00+06:00")
        self.assertEqual(r["uploaded_at_raw"], "2026-12-23 10:43 PM")
        self.assertEqual(r["uploader"], "UploaderOne")
        self.assertEqual(r["uploader_id"], 42)
        self.assertFalse(r["uploader_anonymous"])
        self.assertEqual(r["uploader_reputation"], 123)
        self.assertTrue(r["seedbox_uploader"])
        self.assertEqual(r["audio_languages"], ["English", "Hindi"])
        self.assertEqual(r["subtitle_languages"], ["English", "Arabic"])
        self.assertTrue(r["subtitle_languages_truncated"])
        self.assertEqual(r["views"], 7)
        self.assertEqual(r["seedbonus_gifted"], 50)
        self.assertEqual(r["approved_at"], "2026-12-23T23:00:00+06:00")
        self.assertEqual(r["comments_count"], 3)
        self.assertEqual(r["thanks_count"], 2)
        self.assertEqual(r["file_count"], 1)
        self.assertEqual(r["files_sample"], [{"name": "movie.mkv", "size_text": "4.59 GiB"}])
        self.assertEqual(r["details_url"], "https://www.torrentbd.net/torrents-details.php?id=999")
        self.assertEqual(r["download_page_or_link_pattern"], "https://www.torrentbd.net/download.php?id=999")
        self.assertFalse(r["freeleech"])

    def test_index_metadata(self):
        idx = self.rec["index_metadata"]
        self.assertEqual(idx["index_title"], "Example Movie (2026)")
        self.assertEqual(idx["year"], 2026)
        self.assertEqual(idx["genres"], ["Action", "Comedy"])
        self.assertEqual(idx["languages"], ["English"])
        self.assertEqual(idx["imdb_id"], "tt1234567")
        self.assertEqual(idx["imdb_rating"], 7.5)
        self.assertEqual(idx["poster_url"], "https://example.com/poster.jpg")
        self.assertEqual(idx["details"]["Released"], "Dec 23, 2026")
        self.assertEqual(idx["details"]["Plot"], "A test plot.")
        self.assertEqual(idx["plot"], "A test plot.")

    def test_description_and_images(self):
        r = self.rec
        self.assertEqual(r["screenshot_urls"], ["https://i.ibb.co/x/shot1.png", "https://i.ibb.co/x/shot2.png"])
        self.assertEqual(r["description_template_images"], ["https://static.torrentbd.net/abc123.png"])
        self.assertIn("Plot: A test plot.", r["description_or_notes"])
        self.assertIn("Story text here.", r["description_or_notes"])
        self.assertNotIn("RAWDUPLICATE", r["description_or_notes"])
        self.assertNotIn("View raw", r["description_or_notes"])
        self.assertFalse(r["description_truncated"])

    def test_truncation(self):
        rec = P.parse_detail(DETAIL_HTML, DESC_HTML, 999, desc_limit=20)
        self.assertTrue(rec["description_truncated"])
        self.assertEqual(len(rec["description_or_notes"]), 20)
        self.assertTrue(rec["description_or_notes"].endswith("..."))

    def test_tags(self):
        tags = self.rec["tags"]
        for expected in ("e-books", "comics", "action", "comedy", "english", "hindi", "1080p", "web-dl", "x264"):
            self.assertIn(expected, tags)
        self.assertNotIn("all", tags)
        self.assertNotIn("n-a", tags)

    def test_banned_error_page_raises_clear_error(self):
        err_html = "<html><head><title>Error - TorrentBD</title></head><body><div class='error center'>Torrent has been banned.</div></body></html>"
        with self.assertRaises(ValueError) as ctx:
            P.parse_detail(err_html, "", 1343799)
        self.assertIn("Torrent has been banned", str(ctx.exception))


class HelperTests(unittest.TestCase):
    def test_size_parsing(self):
        self.assertEqual(P.parse_size_bytes("4.59 GiB"), int(round(4.59 * 1024**3)))
        self.assertEqual(P.parse_size_bytes("911.71 MiB"), int(round(911.71 * 1024**2)))
        self.assertEqual(P.parse_size_bytes("1.18 GiB"), int(round(1.18 * 1024**3)))
        self.assertIsNone(P.parse_size_bytes("not a size"))

    def test_datetime_parsing(self):
        self.assertEqual(P.parse_site_datetime("2026-12-23 10:43 PM"), "2026-12-23T22:43:00+06:00")
        self.assertEqual(P.parse_site_datetime("2026-12-23 12:05 AM"), "2026-12-23T00:05:00+06:00")
        self.assertIsNone(P.parse_site_datetime("2m ago"))

    def test_canonical_category(self):
        self.assertEqual(P.canonical_category("E-Books"), ("E-books", "E-Books"))
        self.assertEqual(P.canonical_category("e-books"), ("E-books", "e-books"))
        self.assertEqual(P.canonical_category("Brand New Label"), ("Brand New Label", "Brand New Label"))
        self.assertEqual(P.canonical_category(None), (None, None))

    def test_viewer(self):
        v = P.parse_viewer(HOME_HTML, ACCOUNT_HTML)
        self.assertEqual(v["username"], "tester")
        self.assertEqual(v["rank"], "Power User")
        self.assertEqual(v["user_id"], 77)
        self.assertEqual(v["ratio"], 3.0)
        self.assertEqual(v["uploaded_bytes"], int(round(1.5 * 1024**3)))
        self.assertEqual(v["downloaded_bytes"], 512 * 1024**2)
        self.assertEqual(v["bonus_points"], 42.5)
        self.assertEqual(v["uploaded_text"], "1.5000 GiB")
        self.assertEqual(v["downloaded_text"], "512.0000 MiB")

    def test_viewer_none_for_non_profile_page(self):
        self.assertIsNone(P.parse_viewer("<html><body>nothing</body></html>"))


class SafetyAndValidationTests(unittest.TestCase):
    def test_csv_cell(self):
        self.assertEqual(_csv_cell(None), "")
        self.assertEqual(_csv_cell(True), "true")
        self.assertEqual(_csv_cell(12), "12")
        self.assertEqual(_csv_cell(["a", "b"]), "a|b")
        self.assertEqual(_csv_cell({"k": 1}), '{"k":1}')
        self.assertEqual(_csv_cell([{"k": 1}]), '[{"k":1}]')

    def test_validate_records(self):
        rec = P.parse_detail(DETAIL_HTML, DESC_HTML, 999)
        rec["source_listing"] = {"title": rec["title"], "size_text": rec["size_text"], "uploaded_at_raw": rec["uploaded_at_raw"],
                                 "seeders": 10, "leechers": 3, "snatched": 1234}
        v = validate_records([rec])
        self.assertEqual(v["duplicate_ids"], [])
        self.assertEqual(v["missing_required_fields"], [])
        self.assertEqual(v["listing_comparison"]["stable_field_mismatches"], {"title": 0, "size_text": 0, "uploaded_at_raw": 0})
        self.assertEqual(v["listing_comparison"]["counter_drift"]["seeders"], 1)
        v2 = validate_records([rec, dict(rec)])
        self.assertEqual(v2["duplicate_ids"], [999])

    def test_safe_output_dir_refuses_risky_targets(self):
        home = Path.home().resolve()
        with self.assertRaises(ValueError):
            safe_output_dir("/", overwrite=True)
        with self.assertRaises(ValueError):
            safe_output_dir(home, overwrite=True)
        source_dir = Path(__file__).resolve().parent.parent
        with self.assertRaises(ValueError):
            safe_output_dir(source_dir / "out", overwrite=True, protected=(source_dir,))
        with tempfile.TemporaryDirectory() as tmp:
            out = safe_output_dir(tmp, overwrite=False)
            (out / "dataset.json").write_text("{}")
            with self.assertRaises(FileExistsError):
                safe_output_dir(tmp, overwrite=False)
            self.assertEqual(safe_output_dir(tmp, overwrite=True), out)


if __name__ == "__main__":
    unittest.main()
