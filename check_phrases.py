import re
from pathlib import Path
from pypdf import PdfReader


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"-\s+", "-", s)  # "high- voltage" -> "high-voltage"
    return " ".join(s.split()).lower()


checks = [
    ("OSHA3151.pdf", "high-voltage shock and burn protection"),
    ("OSHA3151.pdf", "anticipated exposure exceeds 15 minutes"),
    ("OSHA3151.pdf", "shoes must be removed when"),
    ("OSHA3120.pdf", "minimum unlocking strength of 50 pounds"),
    ("OSHA3120.pdf", "must contain each employee's name"),
    ("OSHA3636.pdf", "revise the label within six months"),
    ("OSHA3493QUICKCARDSAFETYDATASHEET.pdf", "not be enforcing Sections 12 through"),
    ("OSHA3080.pdf", "drive fasteners more than 3 inches"),
]

texts = {}
for pdf, phrase in checks:
    if pdf not in texts:
        pages = [p.extract_text() or "" for p in PdfReader(Path("data") / pdf).pages]
        texts[pdf] = norm(" ".join(pages))
    text, target = texts[pdf], norm(phrase)
    if target in text:
        print("✅", pdf, "|", phrase)
        continue
    print("❌", pdf, "|", phrase)
    words = target.split()
    for n in range(len(words) - 1, 1, -1):  # find the longest matching beginning
        part = " ".join(words[:n])
        i = text.find(part)
        if i != -1:
            print("   closest in the PDF:", text[max(0, i - 40): i + len(part) + 80])
            break