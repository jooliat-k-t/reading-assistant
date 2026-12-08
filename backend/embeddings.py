import logging
import math
import time

from google.genai import errors, types

import config
from llm import client

logger = logging.getLogger(__name__)

EMBED_BATCH_SIZE = 100  # Gemini's hard limit per request
MAX_RETRIES = 5

import logging
import math
import time

from google.genai import errors, types

import config
from llm import client

logger = logging.getLogger(__name__)

EMBED_BATCH_SIZE = 100  # Gemini's hard limit per request
MAX_RETRIES = 5


def _embed_batch(texts: list[str], task_type: str) -> list[list[float]]:
    """Embed up to EMBED_BATCH_SIZE texts in one request, retrying on rate limits."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.models.embed_content(
                model=config.GEMINI_EMBED_MODEL,
                contents=texts,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=config.EMBED_DIM,
                ),
            )
        except errors.ClientError as err:
            if err.code != 429 or attempt == MAX_RETRIES:
                raise
            wait = 5 * 2 ** (attempt - 1)  # 5, 10, 20, 40 seconds
            logger.warning("Embedding rate-limited, retrying in %ss", wait)
            time.sleep(wait)
            continue

        vectors = [list(e.values or []) for e in response.embeddings or []]
        if len(vectors) != len(texts):
            raise RuntimeError(f"Expected {len(texts)} embeddings, got {len(vectors)}")
        return vectors

    raise RuntimeError("unreachable")


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Embed book chunks, in batches of EMBED_BATCH_SIZE."""
    vectors: list[list[float]] = []
    for start in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[start:start + EMBED_BATCH_SIZE]
        vectors.extend(_embed_batch(batch, "RETRIEVAL_DOCUMENT"))
    return vectors


def embed_query(text: str) -> list[float]:
    """Embed a user question."""
    return _embed_batch([text], "RETRIEVAL_QUERY")[0]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


if __name__ == "__main__":
    docs = [
        "Mr. Darcy proposed to Elizabeth, but she refused him angrily.",
        "Mrs. Bennet was eager to see her daughters married to rich men.",
        "The recipe needs two cups of flour and an egg.",
    ]
    question = "Who asked Elizabeth to marry him?"
    doc_vectors = embed_documents(docs)
    q = embed_query(question)
    print(f"{len(doc_vectors)} vectors of {len(doc_vectors[0])} numbers")
    for doc, v in zip(docs, doc_vectors):
        print(f"{cosine(q, v):.3f}  {doc}")