# Live judging documentation

Start at the [public Karmolab dossier](https://sira-karmolab-tatuhin09.azurewebsites.net/docs). CloudCamp's AI-Native Build tab includes a suggested `/docs` module prompt. This implementation applies it to the public Flask application and the team-product rubric.

| Area | Evidence |
| --- | --- |
| Pitch and commercial plan | The live dossier covers problem, solution, timing, demo, audience, trial and invoice plan, evidence, comparable approaches, go-to-market, team and roadmap. |
| Technical evidence | Architecture and data flow, API catalog, model and corpus versions, current and planned features, safeguards, limits, the real runtime prompt and structured output schema. |
| Live state | `/docs/status.json` exposes aggregate public demo activity, available sample cases, guidance corpus and Gemini configuration. It excludes private pilot records and personal fields. |
| Publishing | The protected `/docs/admin` editor saves private drafts, publishes with concurrent-edit checks, previews text, reorders pitch sections by dragging or keyboard controls, edits the service diagram labels and sets public availability or UTC schedule boundaries. |
| Navigation and export | Search, section links, printable PDF layout, Markdown export and durable URLs. |
| Team | SIRA Labs names and roles with consistent initials. Individual photos and email addresses require approved public assets and contact details. |
| Innovation | [Mistake-targeted verification](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging#innovation) shows the paired decisions and a live Azure **SIMULATED** rehearsal with one fictional learner per group. The aggregate is available in the [judging JSON](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging.json), and the trainer workspace implements the [controlled study protocol](../pilot/README.md#mistake-targeted-verification-study). Results from real learners are pending. |
| Technical Execution | [Public Technical Execution evidence](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging#technical-execution) compares 60 policy-labelled fictional queries and reports observed Gemini success, end-to-end p95 and local fallback from nine valid public assessment requests. The aggregate and individual observations are in the [judging JSON](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging.json). |
| Business & Global Readiness | [Public billing and buyer evidence](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging#business-readiness) records the live **SIMULATED** 14-day trial, the BDT 8,000 plan per 30 days for up to 25 active learners, and the aggregate buyer snapshot. |
| Impact & Ethical AI | [Public impact and oversight evidence](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging#impact-ethical-ai) reports workflow checks with fictional accounts, a live language comparison, privacy controls, trainer scoring and access boundaries. Scripted learner scores are excluded. See the page for the real learner and review-time evidence status. |
| Scalability & NRB | [Public Azure load test and collaboration evidence](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging#scalability-nrb) reports two **SIMULATED** 20-user read stages, observed p95, request errors and the NRB evidence status. The [bounded benchmark script](../scripts/measure_azure_read_capacity.py) uses public GET endpoints. |

[Inspect language pairs](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging#language-check) and [data handling](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging#privacy).

The initial judging page is open by default. The documentation publisher can close it or set a window without affecting practice. The optional date examples in the prompt were for June. This release uses the December judging timeline and leaves access open until a publisher sets a schedule.

## Publisher setup

Set `KARMOLAB_DOCS_ADMIN_SHA256` to the SHA-256 of a high-entropy random secret created and stored outside this repository. Browse to `/docs/admin` through the HTTPS deployment. The account name is `publisher` and the password is the original random secret. Leave this setting absent on hosts where admin access is unnecessary. The live evidence, team names and API inventory remain code-owned. Pitch text and order are editable. SQLite stores draft and published states in a separate file next to the configured public database.

## Repository and evidence

- [Runtime prompt and output schema](../ai_review.py) and [bilingual policy retrieval](../policy_context.py)
- [Public demo verification](EVALUATION.md) and [fictional pilot fixture](../pilot/evaluation/README.md)
- [SIRA module provenance](../core/provenance.json) and [isolated trainer source](../pilot/README.md)

The public practice history, trial, invoices and code demonstrate implemented workflows. Paid demand, buyer conversion, training improvement and trainer time savings require a consenting partner study. Demo counts include fictional testing activity.
