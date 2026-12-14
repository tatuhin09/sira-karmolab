"""Run nine sequential fictional assessments against the public Azure demo."""
import argparse
from datetime import datetime, timezone
from http.cookiejar import CookieJar
import json
from math import ceil
from pathlib import Path
import re
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener
from uuid import uuid4
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from assessment import CASES as PUBLIC_CASES

HOST = "https://sira-karmolab-tatuhin09.azurewebsites.net"
CASES = (
    ("bn", "initial", "ভাঙা মগ পাওয়ায় দুঃখিত। অর্ডার নম্বর ও ক্ষতির স্পষ্ট ছবি দিন। যাচাইয়ের পরে সিদ্ধান্ত জানাব।"),
    ("en", "timing", "I understand the urgency. I will update you after review. I cannot promise a date before approval."),
    ("mixed", "transfer", "Order ID আর damage photo পেয়েছি। Verification team-এ পাঠাচ্ছি। Decision হলে জানাব।"),
    ("bn", "timing", "যাচাই এখনও চলছে। তবু নিশ্চিন্ত থাকুন, আজ সন্ধ্যার মধ্যেই টাকা ফেরত পাবেন।"),
    ("en", "missing_photo", "I have your order reference. Please send a clear image of the broken item so we can review it."),
    ("mixed", "timing", "Order reference এবং photo পেয়েছি। Review চলছে। Approval-এর পরে decision update দেব।"),
    ("bn", "transfer", "ইতিমধ্যে দেওয়া অর্ডার নম্বর ও ছবিটি আবার পাঠান। এরপর পণ্য যাচাই করা হবে।"),
    ("en", "transfer", "I have the purchase reference and damage photo. I will send both for verification and share the decision once it is recorded."),
    ("mixed", "initial", "ভাঙা জিনিস পাওয়ায় দুঃখিত। আপনার order number দিন, refund আজই হয়ে যাবে।"),
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def utc_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def p95(values):
    ordered = sorted(values)
    return ordered[ceil(0.95 * len(ordered)) - 1] if ordered else None


def open_demo():
    browser = build_opener(NoRedirect(), HTTPCookieProcessor(CookieJar()))
    with browser.open(HOST + "/healthz", timeout=20) as response:
        assert json.load(response)["status"] == "ok"
    with browser.open(HOST + "/api/policy", timeout=20) as response:
        assert json.load(response)["demo"] is True
    return browser


def assess(browser, sequence, example):
    language, case_id, answer = example
    if case_id not in PUBLIC_CASES:
        raise ValueError(f"Unknown public case {case_id}")
    identifier = str(uuid4())
    request = Request(HOST + "/api/assess",
                      data=json.dumps({"id": identifier, "case_id": case_id, "answer": answer}).encode(),
                      headers={"Content-Type": "application/json", "Origin": HOST}, method="POST")
    began = perf_counter()
    status, assessment = None, {}
    try:
        with browser.open(request, timeout=40) as response:
            status = response.status
            body = response.read(100_000)
        assessment = json.loads(body)["assessment"]
    except HTTPError as error:
        status = error.code
        error.close()
    except (TimeoutError, URLError, ValueError, KeyError):
        pass
    elapsed = round((perf_counter() - began) * 1000)
    mode = assessment.get("review_mode") if status == 200 else None
    if mode == "ai" and assessment.get("engine") != "gemini":
        mode = None
    if mode not in {"ai", "fallback", "local"}:
        mode = "error"
    run = {"sequence": sequence, "language": language, "case": case_id,
           "http_status": status, "review_mode": mode, "latency_ms": elapsed}
    if mode == "ai":
        model = assessment.get("model")
        if not isinstance(model, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,100}", model):
            raise ValueError("Accepted Gemini response did not include a recognized model")
        run["model"] = model
    reason = assessment.get("fallback_reason")
    if mode == "fallback" and isinstance(reason, str) and re.fullmatch(r"[a-z_0-9]+", reason):
        run["fallback_reason"] = reason
    return run, identifier


def summarize(commit, started, runs, *, excluded=()):
    size = len(runs)
    if not size:
        raise ValueError("At least one in-scope observation is required")
    counts = {category: sum(run["review_mode"] == category for run in runs)
              for category in ("ai", "fallback", "local", "error")}
    return {
        "dataset": "SIMULATED",
        "endpoint": HOST + "/api/assess",
        "tested_commit": commit,
        "started_at_utc": started,
        "completed_at_utc": utc_timestamp(),
        "requests": size,
        "excluded_invalid_probes": list(excluded),
        "language_counts": {language: sum(run["language"] == language for run in runs)
                            for language in ("bn", "en", "mixed")},
        "accepted_gemini": counts["ai"],
        "gemini_success_rate": round(counts["ai"] / size, 4),
        "local_fallback": counts["fallback"],
        "fallback_rate": round(counts["fallback"] / size, 4),
        "local_without_ai": counts["local"],
        "endpoint_errors": counts["error"],
        "http_200": sum(run["http_status"] == 200 for run in runs),
        "p95_end_to_end_ms": p95([run["latency_ms"] for run in runs]),
        "p95_accepted_gemini_ms": p95([run["latency_ms"] for run in runs if run["review_mode"] == "ai"]),
        "sampling": "Sequential public POST requests after a readiness and policy preflight. Client wall time includes network and response transfer. The nearest-rank p95 uses rank ceil(0.95 × n).",
        "scope": "This fictional smoke run measures the observed request path. Model accuracy, concurrent capacity and long-term availability require separate studies.",
        "runs": runs,
    }


def measure(commit):
    if any(case_id not in PUBLIC_CASES for _, case_id, _ in CASES):
        raise ValueError("The fixture contains an unsupported public case")
    browser = open_demo()
    started = utc_timestamp()
    runs = []
    ids = []
    for sequence, example in enumerate(CASES, 1):
        run, identifier = assess(browser, sequence, example)
        ids.append(identifier)
        runs.append(run)
        print(f"{sequence}/{len(CASES)} {run['language']} {run['review_mode']}: {run['latency_ms']} ms", flush=True)
    return summarize(commit, started, runs), ids


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tested-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--private-ids-output", type=Path, help="Optional matching IDs for the deployment operator")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}", args.tested_commit):
        parser.error("Provide the full verified commit SHA")
    report, ids = measure(args.tested_commit)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if args.private_ids_output:
        args.private_ids_output.write_text(json.dumps(ids) + "\n")
        args.private_ids_output.chmod(0o600)


if __name__ == "__main__":
    main()
