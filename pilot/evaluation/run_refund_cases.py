"""Score issue labels on team-authored fictional examples using the local engine."""

import csv
import time
from collections import Counter
from pathlib import Path

from assessment import assess

ISSUES = {"promise", "repeat", "missing"}


def main():
    source = Path(__file__).with_name("refund_cases.tsv")
    with source.open(encoding="utf-8") as handle:
        cases = list(csv.DictReader(handle, delimiter="\t"))
    results = {}
    for case in cases:
        started = time.perf_counter()
        feedback = assess(case["answer"], case["case"])
        elapsed = time.perf_counter() - started
        expected = set(filter(None, case["expected_issues"].split(",")))
        actual = {finding["kind"] for finding in feedback["findings"]} & ISSUES
        counts = results.setdefault(case["language"], Counter())
        counts["examples"] += 1
        counts["exact"] += expected == actual
        counts["false_positive"] += len(actual - expected)
        counts["missed"] += len(expected - actual)
        counts["elapsed"] += elapsed
        if expected != actual:
            want = ", ".join(sorted(expected)) or "none"
            got = ", ".join(sorted(actual)) or "none"
            print(f"- {case['id']}: expected {want}. Detected {got}.")
    print("\n| Language | Cases | Exact issue-set matches | Extra flags | Missed flags | Mean local time |")
    print("|---|---:|---:|---:|---:|---:|")
    for lang, counts in results.items():
        mean = 1000 * counts["elapsed"] / counts["examples"]
        print(f"| {lang} | {counts['examples']} | {counts['exact']} | {counts['false_positive']} | {counts['missed']} | {mean:.2f} ms |")


if __name__ == "__main__":
    main()
