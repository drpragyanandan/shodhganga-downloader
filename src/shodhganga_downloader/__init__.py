"""
shodhganga-downloader
~~~~~~~~~~~~~~~~~~~~~
Download all chapter PDFs from a Shodhganga thesis handle page
and merge them into a single PDF file.
"""

__version__ = "1.0.0"
__author__  = "Pragya"
__license__ = "MIT"

from .core import (
    normalise,
    sanitise,
    dismiss_popup,
    collect_pdf_links,
    sort_links,
    download_pdf,
    merge_pdfs,
)

__all__ = [
    "normalise",
    "sanitise",
    "dismiss_popup",
    "collect_pdf_links",
    "sort_links",
    "download_pdf",
    "merge_pdfs",
]
