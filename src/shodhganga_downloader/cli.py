"""
cli.py – command-line entry point.

Invoked as:
    python -m shodhganga_downloader          # module mode
    shodhganga-dl                            # after pip install
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

from .core import (
    SHODHGANGA_BASE,
    PAGE_TIMEOUT,
    collect_pdf_links,
    dismiss_popup,
    download_pdf,
    merge_pdfs,
    normalise,
    sanitise,
    sort_links,
)
from . import __version__


def _get_title(page) -> str:
    """Extract the thesis title from common meta / heading elements."""
    for sel, attr in [
        ('meta[property="og:title"]', "content"),
        ('meta[name="DC.title"]',     "content"),
        ("h1",                        None),
        ("title",                     None),
    ]:
        el = page.query_selector(sel)
        if el:
            v = el.get_attribute(attr) if attr else el.inner_text()
            if v and v.strip():
                return v.strip()
    return "shodhganga_thesis"


def run() -> None:
    """Main entry-point: interactive CLI."""
    print("=" * 64)
    print(f"  Shodhganga Thesis Downloader & Merger  v{__version__}")
    print("=" * 64)

    # ── prompt ────────────────────────────────────────────────
    raw_url = input("\nEnter the Shodhganga thesis handle URL:\n> ").strip()
    if not raw_url:
        print("[ERROR] No URL provided."); sys.exit(1)

    handle_url = normalise(raw_url)
    tmp_dir    = tempfile.mkdtemp(prefix="shodhganga_")

    print(f"\n[INFO] Handle URL   : {handle_url}")
    print(f"[INFO] Temp folder  : {tmp_dir}\n")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
            ],
        )
        context = browser.new_context(
            accept_downloads=True,
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            ignore_https_errors=True,
        )
        page = context.new_page()

        # ── 1. Load handle page ───────────────────────────────
        print("[1/5] Loading handle page …")
        try:
            page.goto(handle_url, timeout=PAGE_TIMEOUT, wait_until="domcontentloaded")
        except PWTimeout:
            print("  [WARN] Page timed out — continuing anyway")
        page.wait_for_timeout(2_500)

        # ── 2. Dismiss popup ──────────────────────────────────
        print("[2/5] Checking for popups …")
        closed = dismiss_popup(page)
        if closed:
            print("  [popup] Dismissed successfully")
        else:
            print("  [popup] None detected")
        page.wait_for_timeout(800)

        # ── 3. Thesis title ───────────────────────────────────
        thesis_title = sanitise(_get_title(page))[:80]
        print(f"[3/5] Thesis : {thesis_title}")

        # ── 4. Collect PDF links ──────────────────────────────
        print("[4/5] Collecting PDF links …")
        pdf_links = sort_links(collect_pdf_links(page))

        if not pdf_links:
            # Diagnostic output so the user can investigate
            all_hrefs = [
                (a.get_attribute("href") or "")
                for a in page.query_selector_all("a[href]")
            ]
            pdf_hrefs = [h for h in all_hrefs if ".pdf" in h.lower() or "bitstream" in h.lower()]
            print(f"\n[DEBUG] PDF/bitstream hrefs found on page: {len(pdf_hrefs)}")
            for h in pdf_hrefs[:30]:
                print(f"  {h}")
            print(f"\n[DEBUG] Page HTML (first 3 000 chars):\n{page.content()[:3000]}")
            print(
                "\n[ERROR] No PDF links found.\n"
                "  Possible causes:\n"
                "  • Thesis is embargoed or access-restricted.\n"
                "  • Page structure changed — open in a browser to verify.\n"
                "  Tip: set headless=False in cli.py to watch the browser."
            )
            browser.close()
            shutil.rmtree(tmp_dir, ignore_errors=True)
            sys.exit(1)

        print(f"\n  Found {len(pdf_links)} PDF file(s):\n")
        for i, item in enumerate(pdf_links, 1):
            print(f"  {i:>2}.  {item['name']:<42} {item['url']}")
        print()

        confirm = input(
            f"Download and merge all {len(pdf_links)} file(s)? [Y/n]: "
        ).strip().lower()
        if confirm not in ("", "y", "yes"):
            print("Aborted.")
            browser.close()
            sys.exit(0)
        print()

        # ── 5. Download ───────────────────────────────────────
        print("[5/5] Downloading …\n")
        downloaded: list[str] = []
        failed:     list[str] = []

        for i, item in enumerate(pdf_links, 1):
            label = item["name"]
            url   = item["url"]
            fname = f"{i:02d}_{sanitise(label)}"
            if not fname.lower().endswith(".pdf"):
                fname += ".pdf"
            dest  = os.path.join(tmp_dir, fname)

            print(f"  [{i:>2}/{len(pdf_links)}] {label}")
            ok = download_pdf(context, url, dest, label)

            if ok:
                size_kb = os.path.getsize(dest) / 1024
                print(f"           ✓  {fname}  ({size_kb:,.0f} KB)")
                downloaded.append(dest)
            else:
                print(f"           ✗  All attempts failed")
                failed.append(label)
            print()

        browser.close()

    # ── Merge ─────────────────────────────────────────────────
    if not downloaded:
        print("[ERROR] Nothing downloaded — cannot merge.")
        shutil.rmtree(tmp_dir, ignore_errors=True)
        sys.exit(1)

    if failed:
        print(f"[WARN] {len(failed)} file(s) skipped:")
        for name in failed:
            print(f"  • {name}")
        print()

    # Build unique output path
    out = os.path.join(os.getcwd(), f"{thesis_title}.pdf")
    c = 1
    while os.path.exists(out):
        out = os.path.join(os.getcwd(), f"{thesis_title}_{c}.pdf")
        c += 1

    print(f"Merging {len(downloaded)} PDF(s) → {os.path.basename(out)} …")
    total_pages = merge_pdfs(downloaded, out)
    shutil.rmtree(tmp_dir, ignore_errors=True)

    size_mb = os.path.getsize(out) / (1024 * 1024)
    print("\n" + "=" * 64)
    print("  Done!")
    print("=" * 64)
    print(f"  Output  : {out}")
    print(f"  Pages   : {total_pages}")
    print(f"  Size    : {size_mb:.1f} MB")
    if failed:
        print(f"  Skipped : {len(failed)} file(s)")
    print("=" * 64)


if __name__ == "__main__":
    run()
