# Public practice architecture

This document covers the public practice application. The [trainer workspace](../pilot/README.md) is a separate authenticated Flask app with its own SQLite database and deployment.

## Scope

Karmolab is a local, request-driven training prototype. The documented local launcher runs Flask on loopback. The Azure startup script runs cloud_app.py using Flask and a single Gunicorn worker with four threads, a configured public-host allowlist, secure cookies, and HTTPS-origin checks. SQLite and the committed retrieval index run in the same service process.

## Components

| File | Responsibility |
| --- | --- |
| `start_local.py` | Explicit AI opt-in; reads a named key from a private file without executing it; launches the server |
| `cloud_app.py` | Host/origin checks, JSON request limits, UUID validation, session cookies, static files and API dispatch |
| `assessment.py` | Three sample-policy clauses, four scenario variants, local cue rules and bounded next-case choice |
| `policy_context.py` | Versioned guidance pack, contextual BM25 and dense retrieval, rank fusion and corpus fingerprint |
| `judge_docs.py` | Live documentation, anonymous demo counters and protected publishing |
| `ai_review.py` | Gemini request, explicit response schema, quote/clause validation, persisted UTC-day call budget and fallback |
| `store.py` | Assessments, original responses, revisions and reviews keyed by session and submission UUID |
| `core/research_contracts.py` | Original SIRA bounded request/result contracts used by local assessment and policy responses |
| `dist/` | Bangla/English browser experience, layout, logo and API client |

## Policy retrieval

The published index has 11 bilingual sections from three Markdown playbooks. Each section includes parent and local context for BM25 and Gemini Embedding 001. The hosted apps fuse keyword and cosine ranks using precomputed fixed-case vectors. They send two guidance passages at most to the reviewer. The public docs and read-only MCP tools share this index and expose its fingerprint. [Retrieval and evaluation](RETRIEVAL.md).

## Model boundary

Gemini receives the three baseline clauses, up to two case-ranked guidance passages, the current scenario, known evidence and the current reply. Reply terms can contribute a bounded keyword signal. The prompt treats customer and trainee text as untrusted data. `responseSchema` constrains output shape; deterministic checks validate allowed finding types, exact quote presence, matching policy-clause IDs, and bounded explanations.

Finding types are `promise`, `repeat`, `missing`, and `verification`. The first three map to policy constraints, while verification language is an observation and does not prove a response is correct. Missing-information findings may have an empty quote. Semantic correctness, completeness, and consistent interpretation still require a trainer.

The app uses one attempt on the preferred Gemini model. A transport timeout, connection error, or HTTP 502, 503 or 504 can trigger one configured alternate Gemini model with the remaining request time and daily budget. Each outbound call counts against that budget. Calls do not follow redirects. Provider failures return local observations and a fixed safe reason code. Local cues can misread negation or context and must not be treated as semantic AI.

## State and replay

The browser obtains a session cookie through the policy/history APIs. HTTP-only, SameSite=Strict cookies separate ordinary browser-session histories. A submission UUID identifies an attempt. Replaying the same ID with the same answer/case returns its saved result; a different answer/case is rejected. A process-level assessment lock serializes lookup, assessment and persistence to prevent duplicate simultaneous model calls in this single-process prototype.

SQLite stores the response and an assessment snapshot, including case message, policy and retrieval versions/hashes, engine/mode, findings, next-case recommendation, and safe fallback reason where relevant. Revisions and trainer notes/verdicts update the attempt. A separate SQLite file stores daily API counts. A revision is saved, not automatically re-evaluated.

## Limits

The local server remains loopback-only. The hosted entry point allows its configured public hostname and serves only dist assets, never source or runtime files. Azure uses persistent /home storage for SQLite. Full account authentication, trainer-role authorization, organization isolation, TLS termination, backup/retention/deletion controls, production request scheduling and observability remain future work. The local session cookie is not proof of learner identity. No automatic model improvement occurs from stored trainer reviews.
