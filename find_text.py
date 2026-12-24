import re, sys
from pypdf import PdfReader

pdf, pattern = sys.argv[1], sys.argv[2]
for n, page in enumerate(PdfReader(f"data/{pdf}").pages, start=1):
    text = " ".join((page.extract_text() or "").split())
    hits = [m.start() for m in re.finditer(pattern, text, flags=re.I)]
    if hits:
        i = hits[0]
        print(f"p.{n} ({len(hits)} hits): ...{text[max(0, i - 80): i + 160]}...\n")