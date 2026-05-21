"""
core.py – reusable functions for scraping, downloading, and merging.

All I/O-heavy functions accept a Playwright ``context`` or ``page``
object so they can be called from the CLI, tests, or external scripts.
"""

from __future__ import annotations

import os
import re
import time
from urllib.parse import urlparse, parse_qs, unquote

from pypdf import PdfWriter, PdfReader

SHODHGANGA_BASE  = "https://shodhganga.inflibnet.ac.in"
PAGE_TIMEOUT     = 30_000   # ms – page navigation
DOWNLOAD_TIMEOUT = 120_000  # ms – per PDF download

# Ordered list of CSS selectors to try when dismissing popups / overlays.
CLOSE_SELECTORS: list[str] = [
    "button.close",
    ".modal .close",
    ".modal-close",
    "[data-dismiss='modal']",
    "[aria-label='Close']",
    "button:has-text('Close')",
    "button:has-text('×')",
    "a:has-text('Close')",
    ".ui-dialog-titlebar-close",
    ".fancybox-close",
    ".fancybox-button--close",
    ".mfp-close",
    "#onetrust-accept-btn-handler",
    ".cc-dismiss",
]

# Keyword → sort-priority for chapter ordering (lower = earlier in output).
SECTION_PRIORITY: dict[str, int] = {
    "title": 0,       "cover": 0,
    "prelim": 1,      "abstract": 2,
    "certificate": 3, "declaration": 4,
    "acknowledgement": 5,
    "content": 6,
    "chapter": 10,    "chap": 10,
    "conclusion": 90, "summary": 91,
    "reference": 95,  "bibliography": 96,
    "appendix": 98,   "annex": 99,
}


# ── string helpers ─────────────────────────────────────────────────────────────

def sanitise(s: str) -> str:
    """Strip characters that are illegal in file / directory names."""
    return re.sub(r'[\\/*?:"<>|]', "_", s).strip()


def normalise(href: str) -> str:
    """Turn a relative or protocol-relative URL into an absolute HTTPS URL."""
    href = href.strip()
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("/"):
        return SHODHGANGA_BASE + href
    if not href.startswith("http"):
        return SHODHGANGA_BASE + "/" + href
    return href


# ── popup / overlay dismissal ──────────────────────────────────────────────────

def dismiss_popup(page) -> bool:
    """
    Attempt to close any modal / overlay visible on the page.

    Tries each selector in ``CLOSE_SELECTORS`` in order, then falls back
    to pressing Escape.  Returns ``True`` if something was clicked.
    """
    for sel in CLOSE_SELECTORS:
        try:
            el = page.query_selector(sel)
            if el and el.is_visible():
                el.click(timeout=2_000)
                page.wait_for_timeout(500)
                return True
        except Exception:
            pass

    # Escape as last resort (closes most modal dialogs)
    try:
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
    except Exception:
        pass

    return False


# ── link extraction ────────────────────────────────────────────────────────────

def collect_pdf_links(page) -> list[dict]:
    """
    Return every PDF bitstream link found on the current page.

    Handles two URL patterns:

    1. ``/bitstream/…/file.pdf``                  (plain direct link)
    2. ``/jspui/pdfToThesis.jsp?…&toFile=<url>``  (JSP redirect wrapper)

    Each result dict has keys ``"name"`` (display label) and ``"url"``
    (absolute URL of the raw PDF bitstream).
    """
    seen: set[str]    = set()
    results: list[dict] = []

    for a in page.query_selector_all("a[href]"):
        href   = (a.get_attribute("href") or "").strip()
        href_l = href.lower()
        real_url: str | None = None

        # Pattern 1 – direct bitstream link
        if "/bitstream/" in href and href_l.endswith(".pdf"):
            real_url = normalise(href)

        # Pattern 2 – JSP wrapper with toFile= query parameter
        elif "pdftothesis" in href_l or "tofile=" in href_l:
            full = href if href.startswith("http") else SHODHGANGA_BASE + href
            qs = parse_qs(urlparse(full).query)
            tf = qs.get("toFile") or qs.get("tofile")
            if tf:
                candidate = unquote(tf[0])
                if candidate.lower().endswith(".pdf"):
                    real_url = candidate

        if real_url and real_url not in seen:
            seen.add(real_url)
            label = (a.inner_text() or "").strip() or real_url.split("/")[-1]
            results.append({"name": label, "url": real_url})

    return results


def sort_links(links: list[dict]) -> list[dict]:
    """
    Sort chapter links into thesis reading order.

    Priority (ascending):
    * Numeric prefix in filename  (``01_title`` → 1, ``02_prelim`` → 2 …)
    * Keyword match in ``SECTION_PRIORITY``
    * Unknown sections sit in the middle (priority 50)
    """
    def key(item: dict) -> int:
        fn = item["url"].split("/")[-1].lower()
        m  = re.match(r"(\d+)", fn)
        if m:
            return int(m.group(1))
        for kw, pri in SECTION_PRIORITY.items():
            if kw in fn:
                return pri
        return 50

    return sorted(links, key=key)


# ── download ───────────────────────────────────────────────────────────────────

def download_pdf(
    context,
    url: str,
    dest: str,
    label: str,
    retries: int = 3,
    retry_delay: float = 3.0,
) -> bool:
    """
    Download a single PDF using Playwright's ``APIRequestContext``.

    Why not ``requests`` or browser-native download?
    ─────────────────────────────────────────────────
    • Shodhganga PDFs open **inline** (``Content-Disposition: inline``),
      so ``page.expect_download()`` never fires.
    • ``fetch()`` from ``about:blank`` is blocked by the server's CORS policy.
    • ``context.request`` shares the browser's cookie jar with the page
      session, so the server accepts the request as a normal browser visit,
      but returns raw bytes with no viewer or CORS overhead.

    Parameters
    ----------
    context : playwright BrowserContext
    url     : absolute URL of the PDF bitstream
    dest    : local file path to write
    label   : human-readable name used in log messages
    retries : number of attempts before giving up
    retry_delay : seconds to wait between attempts

    Returns
    -------
    ``True`` on success, ``False`` after all retries are exhausted.
    """
    for attempt in range(1, retries + 1):
        try:
            response = context.request.get(
                url,
                timeout=DOWNLOAD_TIMEOUT,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                    "Referer": SHODHGANGA_BASE,
                    "Accept":  "application/pdf,*/*",
                },
            )

            if response.status != 200:
                raise ValueError(f"HTTP {response.status}")

            body = response.body()

            if len(body) < 100:
                raise ValueError(
                    f"Response too small ({len(body)} B) — likely an error page"
                )

            if not body[:5].startswith(b"%PDF-"):
                # Save anyway — some servers omit the magic bytes in streaming
                print(
                    f"  [WARN] Unexpected file header for '{label}': "
                    f"{body[:8]!r} — saving anyway"
                )

            with open(dest, "wb") as fh:
                fh.write(body)

            return True

        except Exception as exc:
            print(f"  [WARN] Attempt {attempt}/{retries} failed for '{label}': {exc}")
            if attempt < retries:
                time.sleep(retry_delay)

    return False


# ── merge ──────────────────────────────────────────────────────────────────────

def merge_pdfs(paths: list[str], output: str) -> int:
    """
    Merge *paths* (in order) into a single PDF written to *output*.

    Returns the total number of pages merged.
    Corrupt or unreadable individual files are skipped with a warning.
    """
    writer = PdfWriter()
    total  = 0

    for path in paths:
        try:
            reader = PdfReader(path)
            for page in reader.pages:
                writer.add_page(page)
                total += 1
        except Exception as exc:
            print(f"  [WARN] Skipping '{os.path.basename(path)}': {exc}")

    with open(output, "wb") as fh:
        writer.write(fh)

    return total
