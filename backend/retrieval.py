"""Better retrieval for book chat: rewrite the question, search several ways, then fuse.

1. plan_queries(): ONE small Gemini call does two jobs at once:
   - follow-up rewriting: "what did he do next?" + the chat history
     -> "What did Holmes do after Jabez Wilson told his story?"
   - multi-query: 3 more wordings of the same question (synonyms, names, events),
     because one wording often misses passages that use different words.
2. retrieve(): embeds all the queries in ONE request, runs one pgvector search per
   query, then merges the result lists with Reciprocal Rank Fusion (rrf_fuse).

If planning fails, we fall back to searching with the question exactly as asked,
which is what the app did before. Better retrieval is a bonus, never a new way to fail.
"""
import logging

from google.genai import errors, types
from pydantic import BaseModel, Field, ValidationError

import config
from chunking import RetrievedChunk
from embeddings import embed_queries
from llm import client
from prompts import QUERY_PLANNER_INSTRUCTION, Turn, build_planner_prompt
from vector_store import search_by_vector

logger = logging.getLogger(__name__)

RRF_K = 60                 # the usual constant from the RRF paper (Cormack et al., 2009)
CANDIDATES_PER_QUERY = 8   # each query brings a few more than we keep, so fusion has a choice
MAX_VARIANTS = 3
MAX_QUERY_CHARS = 300


class QueryPlan(BaseModel):
    """What to search for. Gemini fills this in as JSON that must match this shape."""
    standalone: str = Field(description="The question rewritten to make sense without the history.")
    variants: list[str] = Field(description="3 differently worded search queries.")


def _clean(plan: QueryPlan, question: str) -> QueryPlan:
    """Trim Gemini's plan: no empty or repeated queries, at most MAX_VARIANTS."""
    standalone = plan.standalone.strip()[:1_000] or question
    seen = {standalone.lower()}
    variants: list[str] = []
    for variant in plan.variants:
        variant = variant.strip()[:MAX_QUERY_CHARS]
        if variant and variant.lower() not in seen:
            seen.add(variant.lower())
            variants.append(variant)
    return QueryPlan(standalone=standalone, variants=variants[:MAX_VARIANTS])


def plan_queries(question: str, history: list[Turn]) -> QueryPlan:
    """Rewrite the question using the chat history, and add other wordings to search with."""
    try:
        response = client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=build_planner_prompt(question, history),
            config=types.GenerateContentConfig(
                system_instruction=QUERY_PLANNER_INSTRUCTION,
                temperature=0.2,
                # Structured output: Gemini must answer with JSON matching QueryPlan,
                # and the SDK turns it into a QueryPlan object (response.parsed).
                response_mime_type="application/json",
                response_schema=QueryPlan,
            ),
        )
        plan = response.parsed
        if not isinstance(plan, QueryPlan):
            raise ValueError(f"expected a QueryPlan, got {type(plan).__name__}")
    except (errors.APIError, ValueError, ValidationError) as error:
        logger.warning("Query planning failed, searching with the question as asked: %s", error)
        return QueryPlan(standalone=question, variants=[])
    return _clean(plan, question)


def rrf_fuse(result_lists: list[list[RetrievedChunk]], k: int) -> list[RetrievedChunk]:
    """Merge ranked lists: a chunk scores 1 / (RRF_K + rank) in every list it appears in.

    Only ranks are used, not distances, so a chunk that several queries agree on
    beats one that a single query loved. Ties keep the order of the first list
    (the standalone question), because Python's sort is stable.
    """
    scores: dict[tuple[int, int, str], float] = {}
    best: dict[tuple[int, int, str], RetrievedChunk] = {}
    for results in result_lists:
        for rank, chunk in enumerate(results, start=1):
            key = (chunk.page_start, chunk.page_end, chunk.text)
            scores[key] = scores.get(key, 0.0) + 1 / (RRF_K + rank)
            if key not in best or chunk.distance < best[key].distance:
                best[key] = chunk
    ranked = sorted(scores, key=lambda key: scores[key], reverse=True)
    return [best[key] for key in ranked[:k]]


def retrieve(
    book_id: str,
    plan: QueryPlan,
    page_from: int | None,
    page_to: int | None,
    k: int,
) -> list[RetrievedChunk]:
    """Search with every query in the plan and fuse the results into the best k chunks."""
    queries = [plan.standalone, *plan.variants]
    vectors = embed_queries(queries)   # one Gemini request for all of them
    result_lists = [
        search_by_vector(book_id, vector, page_from, page_to, CANDIDATES_PER_QUERY)
        for vector in vectors
    ]
    return rrf_fuse(result_lists, k)
