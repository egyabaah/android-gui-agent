"""Render the separate dated supplement without reading private roster data."""

import html
import re
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt
from playwright.sync_api import sync_playwright

source, output = map(Path, sys.argv[1:3])
body = MarkdownIt("gfm-like", {"html": True, "linkify": False}).render(source.read_text())
# The printed supplement uses source paths; it has no private-repository or file URI links.
body = re.sub(r'<a href="[^"]+">(.*?)</a>', r"\1", body)
css = """
@page { size: A4; margin: 16mm 15mm 18mm; }
body { font: 9.2pt/1.4 'Noto Sans', 'Liberation Sans', sans-serif; color: #161616; }
h1 { color:#0C4AC4; font-size:20pt; } h2 { color:#0C4AC4; font-size:13pt; margin-top:17pt; }
h1,h2 { break-after:avoid; } p { margin:4pt 0 6pt; }
table { border-collapse:collapse; width:100%; font-size:8.3pt; }
td,th { border:1px solid #c9d5ee; padding:4pt; text-align:left; vertical-align:top; }
th { background:#eef3fc; } tr { break-inside:avoid; }
code { font:8pt 'DejaVu Sans Mono', monospace; overflow-wrap:anywhere; }
td:first-child code { white-space:nowrap; overflow-wrap:normal; }
li { margin:3pt 0; } pre { white-space:pre-wrap; }
"""
with tempfile.TemporaryDirectory() as scratch:
    page_html = Path(scratch) / "supplement.html"
    page_html.write_text(
        f"<!doctype html><html lang='en'><meta charset='utf-8'><title>{html.escape(source.stem)}</title><style>{css}</style><body>{body}</body></html>"
    )
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/chromium")
        page = browser.new_page()
        page.goto(page_html.as_uri(), wait_until="load")
        page.pdf(
            path=str(output),
            prefer_css_page_size=True,
            display_header_footer=True,
            header_template="<div></div>",
            footer_template="<div style='font-size:7px;width:100%;text-align:center'>15 October 2026 · UNVALIDATED CANDIDATE · <span class='pageNumber'></span> / <span class='totalPages'></span></div>",
        )
        browser.close()
print("Separate supplement rendered.")
