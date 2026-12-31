"""The eval scores and the question set. No LangSmith or Gemini calls."""
import json
from pathlib import Path

import main
from evals import metrics
from evals.metrics import cites_pages, evidence_hit, reciprocal_rank

QUESTIONS = json.loads((Path(metrics.__file__).with_name("questions.json")).read_text())
REF = {"answer": "John Clay", "evidence_pages": [56, 57]}


def test_hit_when_a_chunk_covers_an_evidence_page():
    assert evidence_hit({}, {"pages": [[10, 11], [55, 56]]}, REF)["score"] == 1
    assert evidence_hit({}, {"pages": [[10, 11], [58, 60]]}, REF)["score"] == 0


def test_reciprocal_rank_uses_the_first_hit():
    assert reciprocal_rank({}, {"pages": [[57, 58], [56, 56]]}, REF)["score"] == 1.0
    assert reciprocal_rank({}, {"pages": [[1, 2], [3, 4], [56, 58]]}, REF)["score"] == 1 / 3
    assert reciprocal_rank({}, {"pages": [[1, 2]]}, REF)["score"] == 0.0


def test_cites_pages():
    assert cites_pages({}, {"answer": "It was John Clay (pp. 56-57)."})["score"] == 1
    assert cites_pages({}, {"answer": "It was John Clay (p.56)."})["score"] == 1
    assert cites_pages({}, {"answer": "It was John Clay."})["score"] == 0


def test_question_set_is_complete():
    assert len(QUESTIONS) == 20
    assert len({q["question"] for q in QUESTIONS}) == 20
    for q in QUESTIONS:
        assert q["question"] and q["answer"] and q["evidence_pages"], q


def test_eval_uses_the_same_top_k_as_the_app():
    from evals.run_evals import TOP_K
    assert TOP_K == main.TOP_K
