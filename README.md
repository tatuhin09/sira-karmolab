<p align="center"><img src="dist/logo.png" width="88" alt="SIRA Karmolab logo"></p>

# SIRA Karmolab

**Policy-linked customer-support training in Bangla and English.**

A customer asks for a refund before their damaged order has been verified. What should a new support agent say? Karmolab lets learners practise that decision and gives trainers a record of the first reply, revision, follow-up, and final review.

[Watch the public final pitch](https://youtu.be/fDB1XodXME4) · [Supplementary walkthrough](https://sira-karmolab-tatuhin09.azurewebsites.net/showcase/final-demo.mp4) · [Try the public demo](https://sira-karmolab-tatuhin09.azurewebsites.net/#practice) · [Read the live judging dossier](https://sira-karmolab-tatuhin09.azurewebsites.net/docs) · [Open the trainer workspace](https://sira-karmolab-pilot-tatuhin26.azurewebsites.net/) · [Read the one-page brief](https://sira-karmolab-tatuhin09.azurewebsites.net/showcase/final-brief.pdf)

**International AI Builders Congress 2026 · Idea to Unicorn · LearnSphere AI / SkillBridge**

## Evidence at a glance

All support cases are fictional. The following checks measure software behavior. We have no verified buyer commitment, paid adoption, improvement by real learners or time saved by trainers.

| Check | Observation | Inspect |
| --- | --- | --- |
| 60 labelled queries, 20 per language group | Top-two hits were 35 for BM25, 50 for dense and 48 for hybrid. Practice also prioritizes the current case. | [Retrieval methods](docs/RETRIEVAL.md) |
| 14 December, nine valid Azure requests | Gemini returned nine accepted responses. The client p95 was 6.974 s. | [Run and exclusions](azure_reliability_evaluation.json) |
| 15 December, six honorific variants | Five grounded Gemini responses. The old fallback missed a promise during one provider timeout. The mixed-language pair is inconclusive. | [Per-request evidence](judge_language_pairs.json) |
| Corrected local fallback | All 36 prepared promise labels matched across 18 pairs. This is a regression check on authored examples. | [Reproduce](evaluation/check_fallback.py) |
| 15 December, separate Azure retest | The mixed reply timed out again. The corrected local fallback quoted the promise under clause 3. Three fictional privacy probes returned HTTP 422. | [Release checks](docs/EVALUATION.md#release-verification-on-15-december-2026) |
| Public read load | Two 20-virtual-user runs had zero errors across 320 requests. Concurrent Gemini capacity is unknown. | [Stage data](judge_scalability_nrb.json) |

## Try it

| Experience | Access | What to try |
| --- | --- | --- |
| Public practice | Open web demo | Read a fictional complaint, write a reply, check policy-linked feedback, revise, and practise a related case. The history and trainer-review demonstration are scoped to the browser session. |
| Trainer workspace | Invite-only Azure pilot, or run your own [local preview](pilot/README.md) | Sign in as a trainer or learner. Assign cases to cohorts, record reply versions, open a learner-specific follow-up after revision, and save a trainer score and comment. |

Both interfaces have dismissible, screen-specific guides in Bangla and English. Use fictional customer data in both demos.

## How the feedback works

The server sends the current reply, the fictional case, the evidence already supplied and the three baseline policy clauses and up to two case-ranked guidance passages to **Gemini 3.5 Flash-Lite**. If the preferred service times out or reports an eligible temporary error, the deployed apps can make one attempt against **Gemini 3.6 Flash** within the same daily request budget. The server checks the structured result, the exact quoted text and the policy-clause reference before displaying it. A bounded rule selects another case. Practice uses contextual BM25 and Gemini embedding vectors to retrieve bilingual playbook sections. Accepted AI results display the guidance sent and its corpus fingerprint. [Explore retrieval, evaluation and MCP](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/retrieval). Local cues are labelled when Gemini is disabled, unavailable, over budget, or returns an invalid response. A trainer makes the final assessment.

The public and pilot apps use separate SQLite stores. The pilot applies trainer and learner roles, cohort membership, and assignment permissions before displaying results or saving a review. For the pilot, the trial lasts **14 days**. The team plan supports up to **25 active learners** at **BDT 8,000 per 30 days**. An operator checks the invoice payment before activating access. Existing reviewed work remains readable after expiry.

The [judging evidence](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging) maps the working demo and documented results to the official team rubric. The [interface design](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/design) shows the desktop and mobile practice layouts. See [retrieval and MCP](docs/RETRIEVAL.md) to reproduce the labelled benchmark.

[Mistake-targeted verification](pilot/README.md#mistake-targeted-verification-study) compares targeted and standard practice in the invite-only workspace. Trainer-approved paired cases require different actions under the same policy. Learners take the tests with hints disabled, and trainers score the replies through a blinded scoring view.

## Run the source

Create a virtual environment at the repository root and install the pinned Python dependencies.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

| Start | Command from the repository root |
| --- | --- |
| Public practice at `http://127.0.0.1:8767` | `python start_local.py` |
| Disposable trainer and learner preview at `http://127.0.0.1:8777` | `(cd pilot && python pilot.py preview)` |

The local pilot prints two temporary, fictional sign-in accounts. See [pilot setup](pilot/README.md) to create your own persistent workspace or test the invoice flow. The local preview uses rule-based feedback. Private deployment settings are documented separately.

## Verification

The offline suite checks the public demo and pilot separately, including session isolation, billing state, response versions, follow-up permissions, fallback, and database compatibility.

```bash
python -m unittest discover -s tests -v
(cd pilot && python -m unittest discover -s tests -v)
python -m evaluation.check_fallback
node --check dist/app.js
node --check dist/judge-docs.js
node --check pilot/static/guide.js
```

The local fallback matched the expected issue set on **36 of 36 team-authored fictional replies** after fixing two known evening-commitment misses on the same benchmark (previously 34 of 36). This is a regression result on a familiar fixture. In four targeted Gemini spot checks, **three responses were accepted** and one connection timeout fell back to local rules. These are software and model checks on prepared examples. An independent learner pilot will measure policy compliance on unseen cases and time spent on trainer reviews. See [evaluation details](pilot/evaluation/README.md) and the [learner pilot packet](pilot/evaluation/LEARNER-PILOT-PACKET.md).

## Source map

| Area | Start here |
| --- | --- |
| Public practice app | [Local setup](docs/LOCAL_SETUP.md), [architecture](docs/ARCHITECTURE.md), [API](docs/API.md), [Azure deployment](deployment/README.md) |
| Trainer workspace | [Pilot setup](pilot/README.md), [HTTPS deployment](pilot/deployment/README.md), [billing](pilot/billing.py), [SQLite schema](pilot/pilot_v3.sql) |
| Live judging dossier | [Public /docs](https://sira-karmolab-tatuhin09.azurewebsites.net/docs) · [active system prompt](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/prompts) · [editor and rubric coverage](docs/JUDGING.md) |
| Evidence and safeguards | [Public-demo verification](docs/EVALUATION.md), [pilot evaluation](pilot/evaluation/README.md), [security and data](SECURITY.md) |
| Provenance | [Reused SIRA request and result contracts](core/provenance.json) |

## Team

**SIRA Labs**

| Member | Responsibilities |
| --- | --- |
| MD Toufik Aziz Tuhin | Team Leader, AI Engineer, Backend & Data Engineering |
| Sadia Afrin | Presenter, Business Analyst & Communication Lead |
| Md. Eyamin Hasan Emon | Frontend Developer & UI/UX |

Sadia Afrin gives the three-minute presentation. [Team and technical dossier](https://sira-karmolab-tatuhin09.azurewebsites.net/docs#team).

ChatGPT and Codex assisted development. Gemini supplies provisional runtime feedback. ElevenLabs generated the English narration for the final pitch. Original-project and third-party rights remain with their respective owners.
