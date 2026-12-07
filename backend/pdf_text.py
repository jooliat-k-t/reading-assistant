import sys
from dataclasses import dataclass
from pathlib import Path
import re

import pymupdf

@dataclass(frozen=True)
class PageText:
    page_number:int
    text:str

def extract_pages(pdf_path :Path) -> list[PageText]:
    pages:list[PageText] = []
    with pymupdf.open(pdf_path) as doc:
        for page in doc:
            raw = page.get_text(sort=True)
            trimmed = re.sub(r"\s+", " ", raw).strip()
            pages.append(PageText(page_number=page.number+1,text=trimmed))

    return pages

if __name__ == "__main__":
    for p in extract_pages(Path(sys.argv[1]))[:3]:
        print(f"--- page {p.page_number} ({len(p.text)} chars) ---")
        print(p.text[:300])