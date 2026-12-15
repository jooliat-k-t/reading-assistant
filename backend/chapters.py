import sys
from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass(frozen=True)
class Chapter:
    title: str
    level: int       # 1 = top level (e.g. "Volume I"), 2 = inside it (e.g. "Chapter 3")
    page_start: int  # 1-based, like PageText
    page_end: int


def extract_chapters(pdf_path: Path) -> list[Chapter]:
    """Turn the PDF's outline (bookmarks) into page ranges. Returns [] if there is none."""
    with pymupdf.open(pdf_path) as doc:
        last_page = doc.page_count
        toc = [
            (level, title.strip(), page)
            for level, title, page in doc.get_toc()
            if page >= 1  # entries that point nowhere have page -1
        ]

    chapters: list[Chapter] = []
    for i, (level, title, page_start) in enumerate(toc):
        # Find where the next entry at the same level or higher starts.
        next_start = None
        for later_level, _, later_page in toc[i + 1 :]:
            if later_level <= level:
                next_start = later_page
                break

        if next_start is None:
            page_end = last_page  # nothing follows at this level: run to the end
        else:
            # Inclusive on purpose: a chapter may end halfway down the page where
            # the next one starts, and missing text is worse than one extra page.
            page_end = max(page_start, next_start-1)
    
        chapters.append(
            Chapter(title=title, level=level, page_start=page_start, page_end=page_end)
        )
    return chapters


if __name__ == "__main__":
    for ch in extract_chapters(Path(sys.argv[1])):
        indent = "  " * (ch.level - 1)
        print(f"{indent}{ch.title}: pages {ch.page_start}-{ch.page_end}")