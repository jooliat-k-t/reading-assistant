"""Query planning (follow-up rewriting + multi-query) and Reciprocal Rank Fusion."""
from types import SimpleNamespace

from google.genai import errors

import retrieval
from chunking import RetrievedChunk
from prompts import HISTORY_TURNS, Turn, build_chat_prompt, build_planner_prompt
from retrieval import QueryPlan, plan_queries, retrieve, rrf_fuse


def chunk(name: str, page: int, distance: float = 0.3) -> RetrievedChunk:
    return RetrievedChunk(text=name, page_start=page, page_end=page, distance=distance)


A, B, C, D = chunk("A", 1), chunk("B", 2), chunk("C", 3), chunk("D", 4)


# ---------- Reciprocal Rank Fusion ----------

def test_rrf_prefers_a_chunk_that_several_queries_agree_on():
    # A is first in one list only. B is second in all three, so B wins.
    fused = rrf_fuse([[A, B], [C, B], [D, B]], k=4)
    assert fused[0] == B


def test_rrf_returns_each_chunk_once_and_at_most_k():
    fused = rrf_fuse([[A, B, C], [B, A, C], [C, A, B]], k=2)
    assert len(fused) == 2
    assert len({c.text for c in fused}) == 2


def test_rrf_with_one_list_keeps_its_order():
    assert rrf_fuse([[A, B, C]], k=3) == [A, B, C]


def test_rrf_keeps_the_closest_distance_for_a_chunk():
    near, far = chunk("A", 1, distance=0.1), chunk("A", 1, distance=0.5)
    assert rrf_fuse([[far], [near]], k=1)[0].distance == 0.1


# ---------- Query planning ----------

def fake_gemini(monkeypatch, parsed=None, error=None):
    """Make Gemini's generate_content return `parsed`, or raise `error`."""
    def generate_content(**kwargs):
        if error:
            raise error
        return SimpleNamespace(parsed=parsed)
    monkeypatch.setattr(retrieval.client.models, "generate_content", generate_content)


def test_plan_uses_geminis_rewrite_and_cleans_the_variants(monkeypatch):
    fake_gemini(monkeypatch, parsed=QueryPlan(
        standalone=" What did Jabez Wilson do next? ",
        variants=["Wilson visits Holmes", "", "wilson visits holmes", "What did Jabez Wilson do next?",
                  "the pawnbroker's next step", "fourth", "fifth"],
    ))
    plan = plan_queries("What did he do next?", [Turn("user", "Who is Jabez Wilson?")])
    assert plan.standalone == "What did Jabez Wilson do next?"
    # Empty, repeated (any case) and same-as-standalone variants are dropped; at most 3 kept.
    assert plan.variants == ["Wilson visits Holmes", "the pawnbroker's next step", "fourth"]


def test_plan_falls_back_to_the_question_when_gemini_fails(monkeypatch):
    fake_gemini(monkeypatch, error=errors.APIError(503, {"error": {"message": "overloaded"}}))
    plan = plan_queries("Who is Irene Adler?", [])
    assert plan == QueryPlan(standalone="Who is Irene Adler?", variants=[])


def test_plan_falls_back_when_gemini_returns_no_plan(monkeypatch):
    fake_gemini(monkeypatch, parsed=None)
    assert plan_queries("Who is Irene Adler?", []).variants == []


def test_planner_prompt_only_sends_recent_history():
    history = [Turn("user", f"question {i}") for i in range(10)]
    prompt = build_planner_prompt("And then?", history)
    assert "question 9" in prompt
    assert "question 0" not in prompt
    assert prompt.count("user:") == HISTORY_TURNS


def test_chat_prompt_adds_the_rewrite_only_when_it_differs():
    same = build_chat_prompt("Who is Irene?", [A], standalone="Who is Irene?")
    rewritten = build_chat_prompt("Who is she?", [A], standalone="Who is Irene Adler?")
    assert "filled in" not in same
    assert "filled in: Who is Irene Adler?" in rewritten


# ---------- retrieve ----------

def test_retrieve_embeds_all_queries_in_one_call_and_searches_each(monkeypatch):
    embed_calls, searches = [], []

    def fake_embed(texts):
        embed_calls.append(texts)
        return [[float(i)] for i in range(len(texts))]

    def fake_search(book_id, vector, page_from, page_to, k):
        searches.append((vector, page_from, page_to))
        return [A, B] if vector == [0.0] else [B, C]

    monkeypatch.setattr(retrieval, "embed_queries", fake_embed)
    monkeypatch.setattr(retrieval, "search_by_vector", fake_search)

    plan = QueryPlan(standalone="q", variants=["v1", "v2"])
    found = retrieve("book", plan, 3, 9, k=2)

    assert embed_calls == [["q", "v1", "v2"]]          # one request for all three
    assert [s[1:] for s in searches] == [(3, 9)] * 3   # the page range is kept for every search
    assert found[0] == B                                # found by all three searches
