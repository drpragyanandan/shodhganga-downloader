# Changelog

All notable changes to this project will be documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [1.0.0] – 2024-12-01

### Added
- Full Playwright-based browser automation (Chromium headless).
- `context.request.get()` download strategy — shares browser cookie jar,
  bypasses CORS and inline-viewer issues.
- Automatic popup / overlay dismissal with 14+ CSS selector fallbacks.
- Smart chapter ordering: numeric prefix (`01_`, `02_`, …) then keyword heuristics.
- Two URL patterns handled: plain `/bitstream/` links and JSP `pdfToThesis.jsp?toFile=` wrappers.
- PDF merging with `pypdf` — corrupt individual files are skipped gracefully.
- `src/` layout with importable `shodhganga_downloader` package.
- `shodhganga-dl` CLI entry point (after `pip install`).
- Unit test suite (`tests/test_core.py`) — no browser or network required.
- GitHub Actions CI across Python 3.10 / 3.11 / 3.12 on Ubuntu, Windows, macOS.
- MIT License.

### Fixed (vs earlier prototype versions)
- `expect_download()` timeout: Shodhganga PDFs open inline, not as file downloads.
- `fetch()` CORS failure: cross-origin XHR blocked from `about:blank` context.
- Port-8443 timeout: JSP redirect wrapper URL unwrapped to direct bitstream URL.
