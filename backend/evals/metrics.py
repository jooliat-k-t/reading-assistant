"""Scores for one eval question. Plain functions, so they are easy to test.

LangSmith calls each evaluator with:
    inputs            -> {"question": ...}                      (from the dataset)
    outputs           -> {"pages": [[start, end], ...], "answer": ...}   (what our app returned)
    reference_outputs -> {"answer": ..., "evidence_pages": [...]}        (the right answer)
and records the returned {"key", "score"} next to that question.
"""
import re


def _hits(pages: list[list[int]], evidence: list[int]) -> list[bool]:
    """For each retrieved chunk (in rank order): does it cover an evidence page?"""
    return [any(start <= page <= end for page in evidence) for start, end in pages]


def evidence_hit(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
    """1 if any of the retrieved chunks covers a page that holds the answer (hit rate @ k)."""
    hit = any(_hits(outputs["pages"], reference_outputs["evidence_pages"]))
    return {"key": "evidence_hit", "score": int(hit)}


def reciprocal_rank(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
    """1 / rank of the first chunk that covers an evidence page, 0 if none does.

    Averaged over all questions this is MRR: 1.0 means the right passage always came first.
    """
    for rank, hit in enumerate(_hits(outputs["pages"], reference_outputs["evidence_pages"]), start=1):
        if hit:
            return {"key": "reciprocal_rank", "score": 1 / rank}
    return {"key": "reciprocal_rank", "score": 0.0}


PAGE_CITATION = re.compile(r"\(pp?\.\s?\d+")


def cites_pages(inputs: dict, outputs: dict) -> dict:
    """1 if the answer cites at least one page like (p. 14) or (pp. 14-15), as the prompt asks."""
    return {"key": "cites_pages", "score": int(bool(PAGE_CITATION.search(outputs.get("answer", ""))))}
