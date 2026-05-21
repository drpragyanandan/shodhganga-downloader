# Shodhganga Thesis Downloader

[![CI](https://github.com/YOUR_USERNAME/shodhganga-downloader/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/shodhganga-downloader/actions)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Download all chapter PDFs from a [Shodhganga](https://shodhganga.inflibnet.ac.in/) thesis handle page and merge them into a single, correctly-ordered PDF — with one command.

```
Enter the Shodhganga thesis handle URL:
> https://shodhganga.inflibnet.ac.in/handle/10603/474583

[3/5] Thesis : Friction Stir Welding of Aluminium Alloys
  Found 14 PDF file(s):

   1.  01_title.pdf                             https://shodhganga…
   2.  02_prelim pages.pdf                      https://shodhganga…
   …
  14.  references.pdf                           https://shodhganga…

Download and merge all 14 file(s)? [Y/n]: y

  [ 1/14] 01_title.pdf
           ✓  01_01_title.pdf  (965 KB)
  …
Merging 14 PDF(s) → Friction_Stir_Welding_of_Aluminium_Alloys.pdf …

================================================================
  Done!
================================================================
  Output  : /home/user/Friction_Stir_Welding_of_Aluminium_Alloys.pdf
  Pages   : 181
  Size    : 12.4 MB
================================================================
```

---

## Why Playwright instead of requests?

Shodhganga has two behaviours that break simple HTTP scrapers:

| Problem | Effect | Fix |
|---|---|---|
| PDFs served with `Content-Disposition: inline` | `page.expect_download()` never fires | Use `context.request.get()` instead |
| Server blocks cross-origin `fetch()` / XHR | JavaScript fetch from `about:blank` returns CORS error | `context.request` shares the browser cookie jar — no CORS |

`context.request.get()` is Playwright's built-in HTTP client. It shares cookies and TLS sessions with the browser page (so the server sees one authenticated session) but returns raw bytes directly — no viewer, no CORS, no download dialog.

---

## Installation

### 1 — Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/shodhganga-downloader.git
cd shodhganga-downloader
```

### 2 — Create a virtual environment (recommended)

```bash
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows
.venv\Scripts\activate
```

### 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### 4 — Install Chromium browser (one-time)

```bash
playwright install chromium
```

---

## Usage

### Interactive CLI

```bash
python -m shodhganga_downloader
```

Or, if installed as a package:

```bash
shodhganga-dl
```

Paste any Shodhganga handle URL when prompted, e.g.:

```
https://shodhganga.inflibnet.ac.in/handle/10603/474583
```

The merged PDF is saved in your **current working directory** with the thesis title as the filename.

### As a Python library

```python
from playwright.sync_api import sync_playwright
from shodhganga_downloader import collect_pdf_links, sort_links, download_pdf, merge_pdfs

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    context = browser.new_context()
    page    = context.new_page()

    page.goto("https://shodhganga.inflibnet.ac.in/handle/10603/474583")

    links = sort_links(collect_pdf_links(page))

    for i, item in enumerate(links, 1):
        download_pdf(context, item["url"], f"{i:02d}.pdf", item["name"])

    merge_pdfs([f"{i:02d}.pdf" for i in range(1, len(links)+1)], "thesis.pdf")
    browser.close()
```

---

## Project structure

```
shodhganga-downloader/
│
├── src/
│   └── shodhganga_downloader/
│       ├── __init__.py      ← public API
│       ├── __main__.py      ← python -m shodhganga_downloader
│       ├── core.py          ← all reusable functions
│       └── cli.py           ← interactive CLI entry-point
│
├── tests/
│   ├── conftest.py
│   └── test_core.py         ← unit tests (no browser required)
│
├── docs/
│   └── TROUBLESHOOTING.md
│
├── .github/
│   └── workflows/
│       └── ci.yml           ← GitHub Actions CI
│
├── pyproject.toml
├── requirements.txt
├── .gitignore
├── LICENSE
└── README.md
```

---

## Configuration

Open `src/shodhganga_downloader/cli.py` and adjust these constants near the top of `core.py`:

| Constant | Default | Description |
|---|---|---|
| `PAGE_TIMEOUT` | `30 000` ms | Max wait for handle page to load |
| `DOWNLOAD_TIMEOUT` | `120 000` ms | Max wait per PDF download |

To **watch the browser** while it runs (useful for debugging), change:

```python
# in cli.py
browser = pw.chromium.launch(headless=True, …)
#                             ^^^^^^^^^^^^
#                             change to False
```

---

## Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for common issues.

**Quick checklist:**

- `[ERROR] No PDF links found` → The thesis is likely **embargoed**. Open the URL in a browser — if it asks you to log in, the tool cannot bypass that.
- Download keeps timing out → Your network may be rate-limiting connections to Shodhganga. Try again later or use a different network.
- `playwright install chromium` fails → Make sure you have Python ≥ 3.10 and a working internet connection.

---

## Running tests

```bash
pip install pytest pytest-mock
pytest tests/ -v
```

Tests are pure-Python unit tests; they do **not** require a browser or internet connection.

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-improvement`
3. Make your changes and add tests
4. Run `ruff check src/ tests/` and `pytest`
5. Open a Pull Request

---

## License

[MIT](LICENSE) © Pragya
