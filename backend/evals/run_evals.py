"""Evaluate book chat on the Sherlock Holmes demo book, and log the results to LangSmith.

    cd backend
    python -m evals.run_evals                  # compare single-query vs multi-query retrieval
    python -m evals.run_evals --mode multi     # just one setup
    python -m evals.run_evals --retrieval-only # skip answers + judge (fewer Gemini calls)

Needs LANGSMITH_API_KEY in backend/.env (free account at smith.langchain.com), and the
demo book loaded in the database that DATABASE_URL points to (python demo_book.py load).
It only reads the database. Each run becomes an "experiment" in LangSmith, so you can
compare them side by side, question by question.

Scores (averaged over the 20 questions in evals/questions.json):
    evidence_hit     did any of the top 5 chunks cover a page that holds the answer?
    reciprocal_rank  1 / rank of the first such chunk (the average is called MRR)
    answer_correct   does the answer match the reference? (Gemini as the judge)
    cites_pages      does the answer cite pages like (p. 14)?
"""
import argparse
import hashlib
import json
from pathlib import Path

from google.genai import types
from langsmith import Client, evaluate
from pydantic import BaseModel, Field

import config
from evals.metrics import cites_pages, evidence_hit, reciprocal_rank
from llm import client as gemini
from prompts import CHAT_SYSTEM_INSTRUCTION, build_chat_prompt
from retrieval import plan_queries, retrieve
from vector_store import search

QUESTIONS_FILE = Path(__file__).with_name("questions.json")
TOP_K = 5   # must match TOP_K in main.py (a test checks this)


# ---------- The dataset ----------

def sync_dataset(ls: Client) -> str:
    """Upload questions.json as a LangSmith dataset once. Returns the dataset name.

    The name includes a hash of the file, so editing a question creates a new
    dataset instead of silently changing the one older experiments used.
    """
    raw = QUESTIONS_FILE.read_bytes()
    name = f"sherlock-demo-qa-{hashlib.sha256(raw).hexdigest()[:8]}"
    if ls.has_dataset(dataset_name=name):
        return name
    questions = json.loads(raw)
    ls.create_dataset(name, description="20 questions about The Adventures of Sherlock Holmes")
    ls.create_examples(
        dataset_name=name,
        examples=[
            {
                "inputs": {"question": q["question"]},
                "outputs": {"answer": q["answer"], "evidence_pages": q["evidence_pages"]},
                "metadata": {"story": q["story"]},
            }
            for q in questions
        ],
    )
    print(f"Created dataset {name} with {len(questions)} questions")
    return name


# ---------- What we evaluate: the same steps as /chat ----------

def answer(prompt: str) -> str:
    """Gemini's answer, not streamed (same model, instruction and temperature as /chat)."""
    response = gemini.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(system_instruction=CHAT_SYSTEM_INSTRUCTION, temperature=0.3),
    )
    return response.text or ""


def make_target(mode: str, book_id: str, with_answers: bool):
    def target(inputs: dict) -> dict:
        question = inputs["question"]
        if mode == "multi":
            plan = plan_queries(question, history=[])
            chunks = retrieve(book_id, plan, None, None, TOP_K)
            queries, standalone = [plan.standalone, *plan.variants], plan.standalone
        else:
            chunks = search(book_id, question, None, None, TOP_K)
            queries, standalone = [question], None
        text = answer(build_chat_prompt(question, chunks, standalone)) if with_answers else ""
        return {
            "pages": [[c.page_start, c.page_end] for c in chunks],
            "queries": queries,
            "answer": text,
        }
    return target


# ---------- LLM-as-judge ----------

class Verdict(BaseModel):
    reason: str = Field(description="One sentence: which key facts match, are missing or are wrong.")
    correct: bool = Field(description="True if the answer contains the reference's key facts and contradicts none.")


JUDGE_INSTRUCTION = (
    "You grade answers to questions about a book. Compare the ANSWER with the REFERENCE. "
    "It is correct if it states the reference's key facts (names, objects, reasons) and says "
    "nothing that contradicts it. Extra true detail is fine. Wording does not matter."
)


def answer_correct(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
    response = gemini.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=(
            f"QUESTION: {inputs['question']}\n\nREFERENCE: {reference_outputs['answer']}\n\n"
            f"ANSWER: {outputs['answer']}"
        ),
        config=types.GenerateContentConfig(
            system_instruction=JUDGE_INSTRUCTION,
            temperature=0,
            response_mime_type="application/json",
            response_schema=Verdict,
        ),
    )
    verdict = response.parsed
    if not isinstance(verdict, Verdict):
        return {"key": "answer_correct", "score": None, "comment": "judge gave no verdict"}
    return {"key": "answer_correct", "score": int(verdict.correct), "comment": verdict.reason}


# ---------- Run ----------

def summarize(results) -> dict[str, float]:
    """Average each score over all questions (the same numbers LangSmith shows)."""
    totals: dict[str, list[float]] = {}
    for row in results:
        for result in row["evaluation_results"]["results"]:
            if result.score is not None:
                totals.setdefault(result.key, []).append(float(result.score))
    return {key: sum(scores) / len(scores) for key, scores in totals.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["single", "multi", "both"], default="both")
    parser.add_argument("--book-id", default=config.DEMO_BOOK_ID)
    parser.add_argument("--retrieval-only", action="store_true", help="skip answers and the judge")
    args = parser.parse_args()

    ls = Client()   # reads LANGSMITH_API_KEY from the environment (.env is loaded by config)
    dataset = sync_dataset(ls)
    with_answers = not args.retrieval_only
    evaluators = [evidence_hit, reciprocal_rank]
    if with_answers:
        evaluators += [cites_pages, answer_correct]

    table: dict[str, dict[str, float]] = {}
    for mode in (["single", "multi"] if args.mode == "both" else [args.mode]):
        results = evaluate(
            make_target(mode, args.book_id, with_answers),
            data=dataset,
            evaluators=evaluators,
            experiment_prefix=f"{mode}-query",
            metadata={
                "mode": mode, "top_k": TOP_K, "book_id": args.book_id,
                "model": config.GEMINI_MODEL, "embed_model": config.GEMINI_EMBED_MODEL,
            },
            max_concurrency=2,   # gentle on the Gemini rate limits
        )
        table[mode] = summarize(results)

    keys = sorted({key for scores in table.values() for key in scores})
    print("\n" + "setup".ljust(10) + "".join(key.rjust(18) for key in keys))
    for mode, scores in table.items():
        print(mode.ljust(10) + "".join(f"{scores.get(key, float('nan')):18.2f}" for key in keys))
    print("\nOpen https://smith.langchain.com -> Datasets & Experiments to compare question by question.")


if __name__ == "__main__":
    main()
