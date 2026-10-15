"""Render SUBMISSION.md to the Moodle cover HTML, with the group line replaced by names and student numbers.

Run: python -I render_cover.py SUBMISSION.md members.tsv out.html
members.tsv: one "name<TAB>student number" per line, in the order of the presentation's title slide.
The student numbers exist only in the Moodle copy; the repository keeps names only.
"""

import html
import re
import sys

import markdown

source, members_path, out = sys.argv[1:4]
text = open(source, encoding="utf-8").read()
members = [
    line.split("\t") for line in open(members_path, encoding="utf-8").read().splitlines() if line.strip()
]
assert len(members) == 5 and all(len(m) == 2 and re.fullmatch(r"\d{8}", m[1]) for m in members), (
    "private roster is invalid"
)

group = re.search(r"\*\*Group:\*\*.*?not stored in the repository\.\n", text, flags=re.S)
assert group, "group paragraph not found"
for name, _ in members:
    assert name in group.group(0), f"{name} missing from the group line"
rows = "\n".join(f"| {name} | {number} |" for name, number in members)
text = text.replace(
    group.group(0), f"**Group members**\n\n| Name | Student number |\n| --- | --- |\n{rows}\n"
)

body = markdown.markdown(text, extensions=["tables", "fenced_code"])
css = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm; }
body { font-family: "Noto Sans", "Liberation Sans", sans-serif; font-size: 9.6pt; line-height: 1.42; color: #161616; }
h1 { color: #0C4AC4; font-size: 19pt; margin: 0 0 4pt; }
h2 { color: #0C4AC4; font-size: 12.5pt; margin: 14pt 0 5pt; border-bottom: 1px solid #c9d5ee; padding-bottom: 2pt; }
table { border-collapse: collapse; width: 100%; margin: 5pt 0 8pt; font-size: 8.8pt; }
th, td { border: 1px solid #c9d5ee; padding: 3pt 5pt; vertical-align: top; text-align: left; }
th { background: #eef3fc; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.2pt; background: #f2f4f8; padding: 0 2pt; }
pre { background: #f2f4f8; padding: 6pt 8pt; border-radius: 4pt; font-size: 8.2pt; line-height: 1.35; white-space: pre-wrap; }
pre code { background: none; padding: 0; }
p { margin: 4pt 0 6pt; }
h1, h2 { break-after: avoid; page-break-after: avoid; }
tr, pre { break-inside: avoid; }
"""
title = html.escape("Submission: a GUI agent for AndroidWorld")
open(out, "w", encoding="utf-8").write(
    f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{title}</title><style>{css}</style></head><body>{body}</body></html>"
)
print("members:", len(members))
