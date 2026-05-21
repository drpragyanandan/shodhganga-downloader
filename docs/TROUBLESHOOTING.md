# Troubleshooting

## "No PDF links found"

**Cause A – Thesis is embargoed or access-restricted**

Open the handle URL in a regular browser. If you see a login prompt or a message like "This item is restricted", the thesis files are not publicly accessible. The tool cannot bypass institutional access controls.

**Cause B – Page structure changed**

Shodhganga occasionally updates its DSpace front-end. Try running with the browser visible:

```python
# in cli.py, change:
browser = pw.chromium.launch(headless=False, …)
```

Then watch what the browser loads and inspect the "Files in This Item" panel.

**Cause C – JavaScript popup not dismissed**

If a consent or survey popup covers the file table, `dismiss_popup()` may not have the right selector. Run with `headless=False`, find the close-button's CSS selector in DevTools, and add it to `CLOSE_SELECTORS` in `core.py`.

---

## Download timeouts

- Shodhganga's servers can be slow during peak hours (IST daytime). Try again at night.
- Some institutional networks block or throttle Shodhganga traffic. Try on a different connection.
- Increase `DOWNLOAD_TIMEOUT` in `core.py` (default 120 000 ms = 2 minutes).

---

## "HTTP 403" errors

The server is rejecting the request. This usually means:

1. The thesis is access-restricted (see above).
2. The server detected automated access. Try adding a longer `page.wait_for_timeout()` before collecting links in `cli.py`.

---

## Merged PDF has wrong page order

The tool sorts files by their numeric prefix (`01_`, `02_`, …). If some files lack a numeric prefix, they are sorted by keyword heuristic. You can override the order by renaming files manually before merging, or by editing `SECTION_PRIORITY` in `core.py`.

---

## Corrupt or blank pages in output

If `PdfReader` warns about a file, that chapter PDF may be damaged on the server side. Download it manually in a browser and check whether it opens correctly.

---

## "playwright install chromium" fails on Linux

You may need system dependencies. Run:

```bash
playwright install-deps chromium
playwright install chromium
```

Or on Ubuntu/Debian specifically:

```bash
sudo apt-get install -y \
    libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 \
    libcups2 libdrm2 libxkbcommon0 libxcomposite1 \
    libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2
```

---

## Running on Windows

All features work on Windows. Use PowerShell or Command Prompt:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chromium
python -m shodhganga_downloader
```

---

## Getting more debug output

Add this near the top of `cli.py` to enable Playwright's verbose logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

Or set the environment variable before running:

```bash
DEBUG=pw:api python -m shodhganga_downloader   # Linux/macOS
$env:DEBUG="pw:api"; python -m shodhganga_downloader  # PowerShell
```
