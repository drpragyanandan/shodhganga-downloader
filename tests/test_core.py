"""
tests/test_core.py
------------------
Unit tests for the pure-Python helper functions in core.py.

These tests do NOT require a live browser or internet connection.
They mock the Playwright page/context objects where needed.
"""

import os
import sys
import tempfile
from unittest.mock import MagicMock, patch, call

import pytest

# Make sure the src layout is importable when running tests from the repo root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from shodhganga_downloader.core import (
    sanitise,
    normalise,
    sort_links,
    collect_pdf_links,
    merge_pdfs,
    SHODHGANGA_BASE,
)


# ── sanitise ──────────────────────────────────────────────────────────────────

class TestSanitise:
    def test_removes_illegal_chars(self):
        assert sanitise('hello/world:"test"') == "hello_world__test_"

    def test_strips_whitespace(self):
        assert sanitise("  hello  ") == "hello"

    def test_clean_string_unchanged(self):
        assert sanitise("01_chapter1") == "01_chapter1"

    def test_all_illegal_chars(self):
        result = sanitise('\\/*?:"<>|')
        assert "/" not in result
        assert "\\" not in result


# ── normalise ─────────────────────────────────────────────────────────────────

class TestNormalise:
    def test_relative_path(self):
        url = normalise("/bitstream/10603/474583/1/01_title.pdf")
        assert url == f"{SHODHGANGA_BASE}/bitstream/10603/474583/1/01_title.pdf"

    def test_protocol_relative(self):
        url = normalise("//shodhganga.inflibnet.ac.in/bitstream/10603/1/file.pdf")
        assert url.startswith("https://")

    def test_absolute_url_unchanged(self):
        url = "https://shodhganga.inflibnet.ac.in/bitstream/10603/1/file.pdf"
        assert normalise(url) == url

    def test_strips_whitespace(self):
        url = normalise("  /bitstream/1/2/file.pdf  ")
        assert url.startswith(SHODHGANGA_BASE)


# ── sort_links ────────────────────────────────────────────────────────────────

class TestSortLinks:
    def _make(self, filename: str) -> dict:
        return {"name": filename, "url": f"{SHODHGANGA_BASE}/bitstream/1/2/{filename}"}

    def test_numeric_prefix_ordering(self):
        links = [self._make("03_chapter1.pdf"), self._make("01_title.pdf"), self._make("02_prelim.pdf")]
        sorted_ = sort_links(links)
        names = [l["name"] for l in sorted_]
        assert names == ["01_title.pdf", "02_prelim.pdf", "03_chapter1.pdf"]

    def test_keyword_fallback(self):
        links = [self._make("references.pdf"), self._make("abstract.pdf"), self._make("appendix.pdf")]
        sorted_ = sort_links(links)
        names = [l["name"] for l in sorted_]
        assert names.index("abstract.pdf") < names.index("references.pdf")
        assert names.index("references.pdf") < names.index("appendix.pdf")

    def test_unknown_files_in_middle(self):
        links = [self._make("mystery.pdf"), self._make("01_title.pdf")]
        sorted_ = sort_links(links)
        assert sorted_[0]["name"] == "01_title.pdf"

    def test_empty_list(self):
        assert sort_links([]) == []


# ── collect_pdf_links ─────────────────────────────────────────────────────────

class TestCollectPdfLinks:
    def _mock_page(self, anchors: list[tuple[str, str]]):
        """Build a mock page whose query_selector_all returns mock anchors."""
        mock_anchors = []
        for href, text in anchors:
            a = MagicMock()
            a.get_attribute.return_value = href
            a.inner_text.return_value = text
            mock_anchors.append(a)

        page = MagicMock()
        page.query_selector_all.return_value = mock_anchors
        return page

    def test_plain_bitstream_link(self):
        page = self._mock_page([
            ("/bitstream/10603/474583/1/01_title.pdf", "01_title.pdf"),
        ])
        links = collect_pdf_links(page)
        assert len(links) == 1
        assert links[0]["url"].endswith("01_title.pdf")
        assert links[0]["name"] == "01_title.pdf"

    def test_jsp_wrapper_link(self):
        wrapped = (
            "/jspui/pdfToThesis.jsp"
            "?toHandle=https://shodhganga.inflibnet.ac.in/handle/10603/474583"
            "&toFile=https://shodhganga.inflibnet.ac.in/bitstream/10603/474583/2/02_chapter.pdf"
        )
        page = self._mock_page([(wrapped, "")])
        links = collect_pdf_links(page)
        assert len(links) == 1
        assert links[0]["url"].endswith("02_chapter.pdf")

    def test_non_pdf_links_ignored(self):
        page = self._mock_page([
            ("/handle/10603/474583", "View Item"),
            ("/bitstream/10603/1/thumbnail.jpg", "Thumbnail"),
        ])
        links = collect_pdf_links(page)
        assert links == []

    def test_duplicate_links_deduplicated(self):
        href = "/bitstream/10603/474583/1/01_title.pdf"
        page = self._mock_page([(href, "Title"), (href, "Title again")])
        links = collect_pdf_links(page)
        assert len(links) == 1

    def test_label_fallback_to_filename(self):
        page = self._mock_page([("/bitstream/10603/1/04_abstract.pdf", "")])
        links = collect_pdf_links(page)
        assert links[0]["name"] == "04_abstract.pdf"


# ── merge_pdfs ────────────────────────────────────────────────────────────────

class TestMergePdfs:
    def test_merge_returns_page_count(self, tmp_path):
        """Create two tiny valid PDFs and verify they merge correctly."""
        from pypdf import PdfWriter

        def _make_pdf(path: str, pages: int = 2) -> str:
            w = PdfWriter()
            for _ in range(pages):
                w.add_blank_page(width=595, height=842)
            with open(path, "wb") as f:
                w.write(f)
            return path

        p1 = _make_pdf(str(tmp_path / "a.pdf"), pages=2)
        p2 = _make_pdf(str(tmp_path / "b.pdf"), pages=3)
        out = str(tmp_path / "merged.pdf")

        total = merge_pdfs([p1, p2], out)
        assert total == 5
        assert os.path.exists(out)
        assert os.path.getsize(out) > 0

    def test_corrupt_file_skipped(self, tmp_path):
        """A corrupt PDF should be skipped without crashing."""
        from pypdf import PdfWriter

        good = str(tmp_path / "good.pdf")
        w = PdfWriter()
        w.add_blank_page(width=595, height=842)
        with open(good, "wb") as f:
            w.write(f)

        bad = str(tmp_path / "bad.pdf")
        with open(bad, "wb") as f:
            f.write(b"NOT A PDF")

        out = str(tmp_path / "merged.pdf")
        total = merge_pdfs([good, bad], out)
        assert total == 1   # only the good page
