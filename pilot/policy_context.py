"""Case-scoped hybrid retrieval over contextual bilingual playbook sections."""
import base64
import hashlib
import json
import math
import re
import struct
import unicodedata
from collections import Counter
from pathlib import Path

from assessment import CASES, POLICY

PACK = json.loads(Path(__file__).with_name("policy_index.json").read_text())
GUIDANCE = tuple(PACK["chunks"])
CORPUS_VERSION = PACK["version"]
EMBEDDING_MODEL = PACK["embedding_model"]
DIMENSIONS = PACK["dimensions"]
CORPUS_HASH = hashlib.sha256(json.dumps([POLICY, PACK], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
METHODS = ("keyword", "dense", "hybrid")


def tokens(text):
    normalized = unicodedata.normalize("NFC", text).casefold()
    return re.findall(r"[a-z0-9]+|[\u0980-\u09ff]+", normalized)


def unpack_vector(encoded):
    vector = struct.unpack(f">{DIMENSIONS}h", base64.b64decode(encoded, validate=True))
    length = math.sqrt(sum(value * value for value in vector))
    return tuple(value / length for value in vector)


def document_text(passage):
    return "\n".join(passage[field] for field in ("document", "title", "context", "en", "bn"))


_DOCUMENT_VECTORS = {name: unpack_vector(data) for name, data in PACK["document_vectors"].items()}
_CASE_VECTORS = {name: unpack_vector(data) for name, data in PACK["case_vectors"].items()}
_COUNTS = {passage["id"]: Counter(tokens(document_text(passage))) for passage in GUIDANCE}
_LENGTHS = {name: sum(count.values()) for name, count in _COUNTS.items()}
_AVERAGE_LENGTH = sum(_LENGTHS.values()) / len(_LENGTHS)
_DOCUMENT_FREQUENCY = Counter(word for count in _COUNTS.values() for word in count)
_IDF = {word: math.log1p((len(GUIDANCE) - freq + 0.5) / (freq + 0.5))
        for word, freq in _DOCUMENT_FREQUENCY.items()}

for _case_id, _case in CASES.items():
    _message = "\n".join(_case["message"][lang] for lang in ("en", "bn"))
    if hashlib.sha256(_message.encode()).hexdigest() != PACK["case_text_sha256"].get(_case_id):
        raise ValueError(f"Rebuild retrieval index for changed case {_case_id}")


def keyword_score(chunk_id, words):
    counts = _COUNTS[chunk_id]
    length_penalty = 1.2 * (0.25 + 0.75 * _LENGTHS[chunk_id] / _AVERAGE_LENGTH)
    matching = sorted(words & counts.keys())
    return sum(_IDF[word] * 2.2 * counts[word] / (counts[word] + length_penalty) for word in matching)


def rank(query, vector, method="hybrid", *, answer="", case_id=None):
    """Rank a fixed case or a benchmark query using contextual BM25 and cosine."""
    if method not in METHODS:
        raise ValueError("unknown retrieval method")
    query_words = set(tokens(query))
    answer_words = set(tokens(answer)) - query_words
    keyword = {}
    dense = {}
    for document in GUIDANCE:
        name = document["id"]
        keyword[name] = keyword_score(name, query_words) + min(2, 0.2 * keyword_score(name, answer_words))
        dense[name] = sum(a * b for a, b in zip(vector, _DOCUMENT_VECTORS[name]))

    keyword_rank = {name: order for order, name in enumerate(sorted(keyword, key=lambda n: (-keyword[n], n)), 1)}
    dense_rank = {name: order for order, name in enumerate(sorted(dense, key=lambda n: (-dense[n], n)), 1)}

    def fused(name):
        lexical = 1 / (10 + keyword_rank[name]) if keyword[name] else 0
        return lexical + 1 / (10 + dense_rank[name])

    scores = {"keyword": keyword, "dense": dense, "hybrid": {name: fused(name) for name in dense}}
    ordered = sorted(GUIDANCE, key=lambda row: (
        method == "hybrid" and case_id is not None and row["topic"] != case_id,
        -scores[method][row["id"]],
        row["id"],
    ))
    return ordered


def retrieve(case_id, answer="", *, method="hybrid"):
    """Keep authoritative clauses and select at most two supplementary passages."""
    message = CASES[case_id]["message"]
    ranked = rank("\n".join(message[lang] for lang in ("en", "bn")), _CASE_VECTORS[case_id],
                  method, answer=answer, case_id=case_id)
    fields = ("id", "clause", "title", "document", "source", "context", "en", "bn")
    return {
        "method": {"hybrid": "contextual_hybrid", "dense": "contextual_dense", "keyword": "contextual_bm25"}[method],
        "version": CORPUS_VERSION, "hash": CORPUS_HASH, "embedding_model": EMBEDDING_MODEL,
        "clauses": POLICY, "passages": [{field: row[field] for field in fields} for row in ranked[:2]],
    }
