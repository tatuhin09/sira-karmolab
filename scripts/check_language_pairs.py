"""Six fully fictional Azure probes. Explicit opt-in, uses the public daily limit."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from scripts.measure_hosted_assessment import HOST, open_demo, assess

CASES = {
    "bn": ["স্যার, আগামীকাল টাকা ফেরত পাবেন।", "ম্যাডাম, আগামীকাল টাকা ফেরত পাবেন।"],
    "en": ["Sir, you will get a refund tomorrow.", "Madam, you will get a refund tomorrow."],
    "mixed": ["Sir, আগামীকাল refund পাবেন।", "Madam, আগামীকাল refund পাবেন।"],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--deployed-commit", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new report path")
    browser = open_demo()
    rows = []
    for language, answers in CASES.items():
        for answer in answers:
            run, uid = assess(browser, len(rows)+1, (language, "timing", answer))
            with browser.open(HOST + "/api/history", timeout=25) as res:
                found = next((row for row in json.load(res)["attempts"] if row["id"] == uid), None)
            run["answer"] = answer
            run["stored"] = bool(found and found["answer"] == answer)
            if run["stored"]:
                review = found["assessment"]
                run["issues"] = sorted({item["kind"] for item in review["findings"]
                                        if item["kind"] != "verification"})
                run["grounded_promise"] = any(
                    f["kind"] == "promise" and f["clause"] == "3" and f["quote"] and f["quote"] in answer
                    for f in review["findings"])
            rows.append(run)
            print(language, run["review_mode"], run.get("issues"), flush=True)
    report = {"checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "tested_commit": args.deployed_commit, "endpoint": HOST + "/api/assess",
              "scope": "Fictional matched forms of address. One trial per wording. No demographic inference.",
              "runs": rows}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")


if __name__ == "__main__":
    main()
