from pathlib import Path
from pypdf import PdfReader
import re

# Pages containing these are directories of offices/phone numbers, not safety content
JUNK_MARKERS = [
    "OSHA Regional Offices",
    "OSHA Area Offices",
    "OSHA Consultation Project",
    "States and Territories with Approved Plans",
    "OSHA-Approved Safety and Health Plans",
]

def is_junk(text: str) -> bool:
    if any(marker in text for marker in JUNK_MARKERS):
        return True
    # Table-of-contents pages: many dotted leaders like "......" or ". . . ."
    return len(re.findall(r"(?:\.\s?){6,}", text)) >= 3

def is_front_matter(page_num, text):
    """Cover, title and copyright pages: no safety content, and they only attract useless citations."""
    t = " ".join(text.split())
    if page_num <= 4 and len(t) < 700:
        return True
    return "Material contained in this publication is in the public domain" in t
    

def chunk_text(text: str, size: int = 1000, overlap: int = 200):
    chunks, start = [], 0
    while start < len(text):
        piece = text[start:start + size].strip()
        if len(piece) > 100:  # skip tiny leftovers
            chunks.append(piece)
        start += size - overlap
    return chunks

all_chunks = []
dropped = 0

for pdf_path in sorted(Path("data").glob("*.pdf")):
    reader = PdfReader(pdf_path)
    for page_num, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if is_junk(text) or is_front_matter(page_num, text):
            dropped += 1
            continue
        for piece in chunk_text(text):
            all_chunks.append({
                "text": piece,
                "source": pdf_path.name,
                "page": page_num,  # PDF page, not the printed number
            })

print(f"Total chunks: {len(all_chunks)}")
print(f"Junk pages dropped: {dropped}")

for c in all_chunks[100:103]:
    print(f"\n--- {c['source']} (page {c['page']}) ---\n{c['text']}")