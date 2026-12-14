"""Reproduce the frozen retrieval benchmark without calling Gemini."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from policy_context import CORPUS_HASH, METHODS, rank, unpack_vector

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "retrieval_evaluation.json"
EXPANDED_REPORT = ROOT / "expanded_retrieval_evaluation.json"
LANGUAGES = ("bn", "en", "mixed")


def metrics_for(rows):
    metrics = {}
    for method in METHODS:
        ranks = [row["outputs"][method]["rank"] for row in rows]
        metrics[method] = {"hits_at_2": sum(value <= 2 for value in ranks),
                           "mrr": round(sum(1 / value for value in ranks) / len(ranks), 3)}
    return metrics


def evaluate(expanded=False):
    prefix = "expanded_" if expanded else ""
    fixture = ROOT / "evaluation" / f"{prefix}retrieval_cases.csv"
    with fixture.open(encoding="utf-8", newline="") as file:
        queries = list(csv.DictReader(file))
    vectors = json.loads((ROOT / "evaluation" / f"{prefix}retrieval_vectors.json").read_text())["vectors"]
    results = []
    for row in queries:
        vector = unpack_vector(vectors[row["id"]])
        outputs = {}
        for method in METHODS:
            ranked = [chunk["id"] for chunk in rank(row["query"], vector, method)]
            outputs[method] = {"top_two": ranked[:2], "rank": ranked.index(row["expected"]) + 1}
        results.append(dict(row, outputs=outputs))
    report = {"corpus_sha256": CORPUS_HASH, "questions": len(queries),
            "language_counts": {lang: sum(row["language"] == lang for row in queries)
                                for lang in LANGUAGES},
            "metrics": metrics_for(results), "results": results}
    if expanded:
        report.update(dataset="SIMULATED",
                      fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
                      per_language={lang: metrics_for([row for row in results if row["language"] == lang])
                                    for lang in LANGUAGES})
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    run_mode = parser.add_mutually_exclusive_group()
    run_mode.add_argument("--write-report", action="store_true")
    run_mode.add_argument("--check-report", action="store_true")
    parser.add_argument("--expanded", action="store_true", help="Use the expanded bilingual and mixed-language fixture")
    args = parser.parse_args()
    report = evaluate(args.expanded)
    output = EXPANDED_REPORT if args.expanded else REPORT
    if args.write_report:
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if args.check_report and report != json.loads(output.read_text()):
        raise SystemExit("The retrieval report is out of date")
    print(f"{report['questions']} labelled fictional queries")
    for key, value in report["metrics"].items():
        print(f"{key}: Hit@2 {value['hits_at_2']}/{report['questions']}; MRR {value['mrr']:.3f}")


if __name__ == "__main__":
    main()
