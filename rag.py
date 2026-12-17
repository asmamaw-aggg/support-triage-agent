import hashlib
import json
from pathlib import Path

from fastembed import TextEmbedding

POLICY_DIR = Path("policies")
CACHE_PATH = Path("embeddings_cache.json")
MODEL_NAME = "BAAI/bge-small-en-v1.5"

_model = None


def get_model() -> TextEmbedding:
    global _model
    if _model is None:
        _model = TextEmbedding(model_name=MODEL_NAME)
    return _model


def chunk_text(text: str, source: str) -> list[dict]:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    title = paragraphs[0]
    return [
        {
            "chunk_id": f"{source}#{index}",
            "source": source,
            "text": f"{title}: {paragraph}",
        }
        for index, paragraph in enumerate(paragraphs[1:], start=1)
    ]


def load_chunks() -> list[dict]:
    chunks = []
    for path in sorted(POLICY_DIR.glob("*.txt")):
        chunks.extend(chunk_text(path.read_text(), path.name))
    return chunks


def chunk_hash(text: str) -> str:
    return hashlib.sha256(f"{MODEL_NAME}:{text}".encode()).hexdigest()


def embed_chunks(chunks: list[dict]) -> tuple[list[list[float]], int]:
    cache = json.loads(CACHE_PATH.read_text()) if CACHE_PATH.exists() else {}
    missing = [c for c in chunks if chunk_hash(c["text"]) not in cache]

    if missing:
        vectors = get_model().embed([c["text"] for c in missing])
        for chunk, vector in zip(missing, vectors):
            cache[chunk_hash(chunk["text"])] = [float(x) for x in vector]
        CACHE_PATH.write_text(json.dumps(cache))

    return [cache[chunk_hash(c["text"])] for c in chunks], len(missing)


_index = None


def get_index() -> tuple[list[dict], list[list[float]]]:
    global _index
    if _index is None:
        chunks = load_chunks()
        vectors, _ = embed_chunks(chunks)
        _index = (chunks, vectors)
    return _index


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(y * y for y in b) ** 0.5
    return dot / (norm_a * norm_b)


def search_policy_docs(query: str, top_k: int = 2) -> dict:
    """Return the policy chunks most similar to the query."""
    chunks, vectors = get_index()
    query_vector = [float(x) for x in next(iter(get_model().query_embed(query)))]
    scored = sorted(
        ((cosine(query_vector, vector), chunk) for chunk, vector in zip(chunks, vectors)),
        key=lambda pair: pair[0],
        reverse=True,
    )
    return {
        "query": query,
        "results": [
            {
                "chunk_id": chunk["chunk_id"],
                "score": round(score, 3),
                "text": chunk["text"],
            }
            for score, chunk in scored[: max(1, min(int(top_k), 3))]
        ],
    }
