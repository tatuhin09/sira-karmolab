"""Reproduce the frozen retrieval benchmark without calling Gemini."""
import argparse
import csv
import json
from pathlib import Path

from policy_context import CORPUS_HASH, METHODS, rank, unpack_vector

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "retrieval_evaluation.json"


def evaluate():
    with (ROOT / "evaluation" / "retrieval_cases.csv").open(newline="") as file:
        queries = list(csv.DictReader(file))
    vectors = json.loads((ROOT / "evaluation" / "retrieval_vectors.json").read_text())["vectors"]
    results = []
    for row in queries:
        vector = unpack_vector(vectors[row["id"]])
        outputs = {}
        for method in METHODS:
            ranked = [chunk["id"] for chunk in rank(row["query"], vector, method)]
            outputs[method] = {"top_two": ranked[:2], "rank": ranked.index(row["expected"]) + 1}
        results.append(dict(row, outputs=outputs))
    metrics = {}
    for method in METHODS:
        ranks = [row["outputs"][method]["rank"] for row in results]
        metrics[method] = {"hits_at_2": sum(value <= 2 for value in ranks),
                           "mrr": round(sum(1 / value for value in ranks) / len(ranks), 3)}
    return {"corpus_sha256": CORPUS_HASH, "questions": len(queries),
            "language_counts": {lang: sum(row["language"] == lang for row in queries)
                                for lang in ("bn", "en", "mixed")},
            "metrics": metrics, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    run_mode = parser.add_mutually_exclusive_group()
    run_mode.add_argument("--write-report", action="store_true")
    run_mode.add_argument("--check-report", action="store_true")
    args = parser.parse_args()
    report = evaluate()
    if args.write_report:
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if args.check_report and report != json.loads(REPORT.read_text()):
        raise SystemExit("The retrieval report is out of date")
    print(f"{report['questions']} labelled fictional queries")
    for key, value in report["metrics"].items():
        print(f"{key}: Hit@2 {value['hits_at_2']}/{report['questions']}; MRR {value['mrr']:.3f}")


if __name__ == "__main__":
    main()
