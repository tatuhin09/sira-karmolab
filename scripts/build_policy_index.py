"""Build retrieval vectors for the checked-in fictional guidance and case texts."""
import argparse
import base64
import csv
import hashlib
import json
import math
import os
import re
import struct
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pilot.assessment import CASES, POLICY

MODEL = "gemini-embedding-001"
DIMENSIONS = 256
VERSION = "sample-v1+guidance-v2"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read_playbooks():
    documents = []
    for path in sorted((ROOT / "policy_sources").glob("*.md")):
        header, *sections = re.split(r"^## ", path.read_text(), flags=re.M)
        title, scope = header.strip().splitlines()
        if not title.startswith("# ") or not scope.startswith("Scope: "):
            raise ValueError(f"Invalid playbook header in {path.name}")
        for section in sections:
            heading, note, en, bn = section.strip().splitlines()
            chunk_id, clause, topic, chunk_title = heading.split(" | ")
            if not re.fullmatch(r"[1-3]-[a-z-]+", chunk_id) or clause not in {p["id"] for p in POLICY}:
                raise ValueError(f"Invalid clause reference in {path.name}")
            if topic not in {"-", *CASES} or not all(value.startswith(prefix) for value, prefix in
                                                      ((note, "Context: "), (en, "English: "), (bn, "Bangla: "))):
                raise ValueError(f"Invalid guidance metadata for {chunk_id}")
            documents.append({
                "id": chunk_id, "clause": clause, "topic": topic, "title": chunk_title,
                "document": title.removeprefix("# "), "source": path.name,
                "context": f"{scope.removeprefix('Scope: ')} {note.removeprefix('Context: ')}",
                "en": en.removeprefix("English: "), "bn": bn.removeprefix("Bangla: "),
            })
    if len(documents) < 2 or len({row["id"] for row in documents}) != len(documents):
        raise ValueError("Missing or duplicate guidance identifiers")
    return documents


def contextual_text(chunk):
    return "\n".join(chunk[key] for key in ("document", "title", "context", "en", "bn"))


def compact(values):
    norm = math.sqrt(sum(value * value for value in values))
    if len(values) != DIMENSIONS or not math.isfinite(norm) or norm <= 0:
        raise ValueError("Invalid Gemini embedding")
    packed = struct.pack(f">{DIMENSIONS}h", *(round(value / norm * 16384) for value in values))
    return base64.b64encode(packed).decode()


def embed(rows, task, key):
    requests = [{"model": f"models/{MODEL}", "content": {"parts": [{"text": text}]},
                 "taskType": task, "outputDimensionality": DIMENSIONS} for text in rows.values()]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:batchEmbedContents"
    request = Request(url, data=json.dumps({"requests": requests}, ensure_ascii=False).encode(),
                      headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    with build_opener(NoRedirect()).open(request, timeout=25) as response:
        vectors = json.loads(response.read(800_000))["embeddings"]
    if len(vectors) != len(rows):
        raise ValueError("Incomplete Gemini embedding batch")
    return {name: compact(vector["values"]) for name, vector in zip(rows, vectors)}


def case_text(case):
    return "\n".join(case["message"][lang] for lang in ("en", "bn"))


def query_batch(fixture, vectors, *, verify):
    with fixture.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    queries = {row["id"]: row["query"] for row in rows}
    if not queries or len(queries) != len(rows):
        raise ValueError("Missing or duplicate query IDs")
    hashes = {name: hashlib.sha256(query.encode()).hexdigest() for name, query in queries.items()}
    if verify:
        existing = json.loads(vectors.read_text())
        if existing["query_sha256"] != hashes or set(existing["vectors"]) != set(queries):
            raise ValueError("Expanded vectors do not match the frozen query fixture")
    else:
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise ValueError("Load GEMINI_API_KEY into the process environment")
        packed = embed(queries, "RETRIEVAL_QUERY", key)
        vectors.write_text(json.dumps({"query_sha256": hashes, "vectors": packed}, indent=2) + "\n")
    print(f"{len(queries)} expanded evaluation queries")


def manifest(chunks, documents, cases):
    return {"version": VERSION, "embedding_model": MODEL, "dimensions": DIMENSIONS,
            "chunks": chunks, "document_vectors": documents, "case_vectors": cases,
            "case_text_sha256": {name: hashlib.sha256(case_text(case).encode()).hexdigest()
                                 for name, case in CASES.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Verify checked-in artifacts without calling Gemini")
    parser.add_argument("--expanded", action="store_true", help="Build or verify the expanded evaluation query vectors only")
    args = parser.parse_args()
    if args.expanded:
        try:
            query_batch(ROOT / "evaluation" / "expanded_retrieval_cases.csv",
                        ROOT / "evaluation" / "expanded_retrieval_vectors.json", verify=args.verify)
        except HTTPError as error:
            parser.exit(1, f"Gemini embeddings HTTP {error.code}\n")
        return
    chunks = read_playbooks()
    with (ROOT / "evaluation" / "retrieval_cases.csv").open(newline="") as file:
        evaluation = {row["id"]: row["query"] for row in csv.DictReader(file)}
    hashes = {name: hashlib.sha256(value.encode()).hexdigest() for name, value in evaluation.items()}
    index_path = ROOT / "policy_index.json"
    pilot_index = ROOT / "pilot" / "policy_index.json"
    eval_path = ROOT / "evaluation" / "retrieval_vectors.json"
    if args.verify:
        pack = json.loads(index_path.read_text())
        fixtures = json.loads(eval_path.read_text())
        assert index_path.read_bytes() == pilot_index.read_bytes()
        assert pack == manifest(chunks, pack["document_vectors"], pack["case_vectors"])
        assert set(pack["document_vectors"]) == {row["id"] for row in chunks}
        assert set(pack["case_vectors"]) == set(CASES)
        assert fixtures["query_sha256"] == hashes
        assert set(fixtures["vectors"]) == hashes.keys()
        print(f"Index and evaluation artifacts match {len(chunks)} policy chunks and {len(evaluation)} evaluation queries")
        return
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        parser.error("Load GEMINI_API_KEY into the process environment")
    try:
        doc_vectors = embed({row["id"]: contextual_text(row) for row in chunks}, "RETRIEVAL_DOCUMENT", key)
        queries = {"case:" + name: case_text(case) for name, case in CASES.items()}
        queries.update({"eval:" + name: text for name, text in evaluation.items()})
        query_vectors = embed(queries, "RETRIEVAL_QUERY", key)
    except HTTPError as error:
        parser.exit(1, f"Gemini embeddings HTTP {error.code}\n")
    pack = manifest(chunks, doc_vectors, {name: query_vectors[f"case:{name}"] for name in CASES})
    serialized = json.dumps(pack, ensure_ascii=False, indent=2) + "\n"
    index_path.write_text(serialized)
    pilot_index.write_text(serialized)
    eval_vectors = {"query_sha256": hashes, "vectors": {name: query_vectors[f"eval:{name}"] for name in evaluation}}
    eval_path.write_text(json.dumps(eval_vectors, ensure_ascii=False, indent=2) + "\n")
    print(f"Embedded {len(chunks)} policy chunks, {len(CASES)} fictional cases and {len(evaluation)} evaluation queries")


if __name__ == "__main__":
    main()
