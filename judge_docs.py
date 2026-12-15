"""Public judging evidence and an independently protected publishing editor."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import sqlite3
from pathlib import Path

from flask import Response, abort, jsonify, render_template, request

from ai_review import RESPONSE_SCHEMA, SYSTEM_PROMPT
from assessment import CASES, POLICY
from judge_evidence import TEAM, TECHNICAL_EXECUTION, evidence_digest
from policy_context import CORPUS_HASH, CORPUS_VERSION, DIMENSIONS, EMBEDDING_MODEL, GUIDANCE, METHODS, retrieve
from policy_mcp import attach_mcp

EVALUATION = json.loads(Path(__file__).with_name("retrieval_evaluation.json").read_text())
if EVALUATION["corpus_sha256"] != CORPUS_HASH:
    raise ValueError("Rebuild evaluation report for the current policy index")

DEFAULT_FLOW = ["Browser", "Flask API", "Policy retrieval and Gemini", "SQLite"]
DEFAULT_SECTIONS = {
    "Problem": "New support agents need to practise policy decisions before handling real complaints. Generic roleplay rarely shows which sentence broke the store policy, and individual feedback takes trainer time.",
    "Solution": "Bangla and English damaged-delivery practice turns a trainee reply into provisional clause-linked observations, a revision and a related case. Trainers review exact versions and record the final decision.",
    "Why now": "Teams can use compact multilingual models for feedback on free-form replies, while keeping case constraints, policy evidence and the final decision under human control.",
    "Product demo": "Open the public exercise, reply to the damaged-mug complaint, inspect the evidence under an observation, revise the reply and start the next case. The trainer workspace adds role-based assignment and review.",
    "Market opportunity": "Start with Bangladeshi e-commerce and BPO onboarding teams that review Bangla and mixed-language customer replies. Validate buyer willingness to pay and cohort size with training managers before estimating a market total.",
    "Business model": "Public practice is free. The trainer pilot has a 14-day trial and an operator-verified invoice plan at BDT 8,000 per 30 days for up to 25 active learners. The B2B hypothesis is that review time saved supports a recurring team fee.",
    "Traction": "Two HTTPS demonstrations and a versioned engineering evaluation are available. Paid adoption, independent learner outcomes and trainer time saved have yet to be measured.",
    "Competition": "LMS quizzes work for policy recall, while general chat roleplay supports conversation. Karmolab lets trainers trace provisional feedback to policy clauses and compare what changed across exact reply versions.",
    "Unique advantage": "A Bangla-and-English practice loop links retrieved policy guidance and quoted evidence to a trainer-owned final review. A learner can practise again on a case selected from observed issue types.",
    "Go-to-market": "Recruit two training teams for a short fictional-data pilot. Compare first and unseen follow-up cases with a blinded trainer rubric and track review minutes. Discuss paid conversion once training value and operating costs are measured.",
    "Vision": "Expand from damaged delivery to other support scenarios and approved tenant-specific policies. Preserve the source clause and human review as the domain coverage grows.",
    "Product overview": "Learners practise a fictional support decision. Trainers assign, compare versions and sign off. Operations managers can evaluate review time and policy adherence before expanding a rollout.",
    "Roadmap": "Short term: blinded partner-pilot evaluation, bilingual error analysis and consent/retention decisions. Mid term: tenant-specific policy packs, managed relational storage and deletion tools. Long term: additional support tasks and integrations following measured adoption.",
    "Performance and scalability": "The hosted demos use single-instance SQLite. Each review bounds input, retrieval, output, timeout and attempted calls per UTC day. Benchmark p95 latency and model cost per accepted review before moving cohorts to managed relational storage and background jobs.",
    "Security and data": "The pilot uses authenticated roles, cohort and assignment checks, CSRF controls and secure cookies. Gemini receives the fictional case, policy context and current text. Credentials and billing records stay on the server. Live business data requires policy-owner approval, retention rules and provider review.",
    "Analytics": "The public counters below come from the demo database and may include tests, synthetic replies and retries through separate attempts. They measure demo activity only. A partner pilot should track exact issue matches, time to review, completion and improvement on unseen cases.",
    "Changelog": "15 December 2026. Added a language and form-of-address check, stronger refund cues, contact screening and browser-session deletion. The earlier release added hybrid retrieval, a public MCP evidence server and trainer verification.",
}

LEGACY_CHANGELOGS = ('Final round: added lexical policy retrieval, visible context, live documentation, and an editable publication schedule. The previous round added bilingual onboarding, versioned trainer review and the invoice-based trial.', 'Final round: added hybrid policy retrieval, a public MCP evidence server, visible context, live documentation, and an editable publication schedule. The previous round added bilingual onboarding, versioned trainer review and the invoice-based trial.')

APIS = (
    ("GET", "/healthz", "Readiness, without making a model call"),
    ("GET", "/api/policy", "Public sample clauses and version"),
    ("POST", "/api/assess", "Review a fictional reply under a browser session"),
    ("POST", "/api/revision", "Save a revision in the same session"),
    ("POST", "/api/review", "Save a public-demo review in the same session"),
    ("POST", "/api/history/clear", "Delete only this browser session’s practice after confirmation"),
    ("GET", "/api/history", "Read attempts for the current browser session"),
    ("GET", "/docs/judging.json", "Machine-readable rubric evidence and recorded live output"),
    ("GET", "/docs/prompts", "Active Gemini prompt and structured output"),
    ("GET", "/docs/retrieval", "Inspect rankings, sources and the benchmark"),
    ("POST", "/mcp", "Read-only Model Context Protocol over Streamable HTTP"),
    ("GET", "/docs/status.json", "Public demo aggregate counters, policy version and runtime capabilities"),
)
STACK = "HTML, CSS and JavaScript · Flask and Jinja · SQLite · Google Gemini API · Azure App Service"


def attach_docs(app, store):
    database = store.path.with_name("judge-docs.sqlite3")
    default = {"enabled": True, "start": "", "end": "", "published": DEFAULT_SECTIONS, "draft": DEFAULT_SECTIONS,
               "version": 0}
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS docs (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL)")
        db.execute("INSERT OR IGNORE INTO docs VALUES (1, ?)", (json.dumps(default),))

    def load(db):
        settings = json.loads(db.execute("SELECT state FROM docs WHERE id=1").fetchone()[0])
        # Refresh only unchanged release defaults from earlier deployments.
        for section in ("published", "draft"):
            if settings[section].get("Changelog") in LEGACY_CHANGELOGS:
                settings[section]["Changelog"] = DEFAULT_SECTIONS["Changelog"]
        settings.setdefault("flow", DEFAULT_FLOW)
        settings.setdefault("draft_flow", settings["flow"])
        return settings

    def time_value(value):
        return datetime.strptime(value, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc) if value else None

    def state():
        with closing(sqlite3.connect(database)) as db:
            return load(db)

    def require_public(settings):
        now = datetime.now(timezone.utc)
        start = time_value(settings["start"])
        end = time_value(settings["end"])
        if not settings["enabled"] or (start and now < start) or (end and now >= end):
            abort(404, "The Karmolab showcase is currently unavailable.")

    def live_status():
        with closing(store.connect()) as db:
            counts = db.execute(
                """SELECT count(*), coalesce(sum(length(revision)>0),0),
                   coalesce(sum(verdict IN ('ready','needs_practice')),0) FROM attempts"""
            ).fetchone()
        return {
            "sample_cases": len(CASES), "policy_clauses": len(POLICY), "searchable_guidance": len(GUIDANCE),
            "corpus_version": CORPUS_VERSION, "corpus_sha256": CORPUS_HASH,
            "embedding_model": EMBEDDING_MODEL, "embedding_dimensions": DIMENSIONS,
            "retrieval_evaluated_queries": EVALUATION["questions"],
            "expanded_retrieval_queries": TECHNICAL_EXECUTION["expanded_retrieval"]["questions"],
            "gemini_configured": os.getenv("KARMOLAB_AI_ENABLED") == "1",
            "public_demo_attempts": counts[0], "public_demo_revisions": counts[1], "public_demo_reviews": counts[2],
        }

    @app.after_request
    def docs_cache(response):
        if request.path.startswith("/docs") or request.path == "/mcp":
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/docs")
    @app.get("/docs/")
    def judge_docs():
        settings = state()
        require_public(settings)
        return render_template("judge_docs.html", sections=settings["published"], flow=settings["flow"], team=TEAM,
                               apis=APIS, live=live_status(), stack=STACK, version=settings["version"])

    @app.get("/docs/status.json")
    def docs_status():
        require_public(state())
        return jsonify(live_status())

    @app.get("/docs/judging")
    def docs_judging():
        require_public(state())
        return render_template("judge_docs.html", digest=evidence_digest(EVALUATION))

    @app.get("/docs/judging.json")
    def docs_judging_json():
        require_public(state())
        return jsonify(evidence_digest(EVALUATION))

    @app.get("/docs/retrieval")
    def docs_retrieval():
        require_public(state())
        case_id = request.args.get("case", "timing")
        method = request.args.get("method", "hybrid")
        if case_id not in CASES or method not in METHODS:
            abort(400, "Select a published case and retrieval method.")
        result = retrieve(case_id, method=method)
        return render_template("judge_docs.html", retrieval=result, case_id=case_id, case=CASES[case_id],
                               cases=CASES, method=method, methods=METHODS, corpus=GUIDANCE, evaluation=EVALUATION,
                               dimensions=DIMENSIONS)

    @app.get("/docs/design")
    def docs_design():
        require_public(state())
        return render_template("judge_docs.html", design=True)

    def require_published():
        require_public(state())

    attach_mcp(app, require_published, EVALUATION)

    @app.get("/docs/prompts")
    @app.get("/prompts")
    def docs_prompts():
        require_public(state())
        return render_template("judge_docs.html", prompt=SYSTEM_PROMPT, schema=json.dumps(RESPONSE_SCHEMA, indent=2))

    @app.get("/docs/markdown")
    def docs_markdown():
        settings = state()
        require_public(settings)
        body = "# SIRA Karmolab\n\n" + "\n\n".join(f"## {title}\n\n{text}" for title, text in settings["published"].items())
        body += "\n\n## Team\n\n" + "\n".join(f"- {name} — {role}" for _, name, role in TEAM)
        return Response(body, mimetype="text/markdown",
                        headers={"Content-Disposition": 'attachment; filename="karmolab-showcase.md"'})

    @app.route("/docs/admin", methods=["GET", "POST"])
    def docs_admin():
        expected = os.getenv("KARMOLAB_DOCS_ADMIN_SHA256", "")
        if len(expected) != 64:
            abort(404)
        auth = request.authorization
        token = auth.password if auth and auth.type == "basic" and auth.username == "publisher" else ""
        provided = hashlib.sha256((token or "").encode()).hexdigest()
        if not hmac.compare_digest(expected, provided):
            return Response("Documentation publisher authentication required.", 401,
                            {"WWW-Authenticate": 'Basic realm="Karmolab docs publisher", charset="UTF-8"'})
        if request.method == "GET":
            return render_template("judge_docs.html", admin=state())
        if request.headers.get("X-Karmolab-Docs") != "1":
            abort(403)
        payload = request.get_json(silent=True)
        try:
            action = payload["action"]
            version = payload["version"]
            if type(version) is not int or action not in {"visibility", "draft", "publish"}:
                raise ValueError
            if action == "visibility":
                enabled, start, end = (payload[key] for key in ("enabled", "start", "end"))
                if type(enabled) is not bool or not isinstance(start, str) or not isinstance(end, str):
                    raise ValueError
                first, last = time_value(start), time_value(end)
                if first and last and first >= last:
                    raise ValueError
            else:
                flow = payload.get("flow")
                if flow is not None and (not isinstance(flow, list) or len(flow) != 4 or any(
                    not isinstance(label, str) or not 1 <= len(label.strip()) <= 42 for label in flow
                )):
                    raise ValueError
                draft = payload["sections"]
                if not isinstance(draft, dict) or draft.keys() != DEFAULT_SECTIONS.keys():
                    raise ValueError
                if any(not isinstance(text, str) or not 1 <= len(text.strip()) <= 500 for text in draft.values()):
                    raise ValueError
                draft = {title: text.strip() for title, text in draft.items()}
        except (ValueError, TypeError, KeyError):
            return jsonify(error="Enter valid settings or section text."), 400
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            settings = load(db)
            if settings["version"] != version:
                return jsonify(error="The settings changed. Reload before saving."), 409
            if action == "visibility":
                settings.update(enabled=enabled, start=start, end=end)
            else:
                if flow is not None:
                    settings["draft_flow"] = [label.strip() for label in flow]
                settings["draft"] = draft
                if action == "publish":
                    settings["flow"] = settings["draft_flow"]
                    settings["published"] = draft
            settings["version"] += 1
            db.execute("UPDATE docs SET state=? WHERE id=1", (json.dumps(settings),))
        return jsonify(version=settings["version"])
