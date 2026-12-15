# Evaluation and evidence limits

This document records the original public-demo checks. The final-round pilot results, fixtures and live model spot checks are in [workspace evaluation](../pilot/evaluation/README.md).

## Final-round retrieval release

On 15 December 2026, 33 public tests and 33 pilot tests passed against the release build. They check that each case prioritizes its designated guidance across Bangla, English and mixed inputs, rank a bounded subset, and inspect the payload built for Gemini. They also cover publication authentication, scheduling, draft isolation, live counters and concurrent edit conflicts. Browser syntax checks include both public scripts and the pilot guide.

After adding evening commitments to the existing negation-aware rule, the same [36 fictional replies](../pilot/evaluation/refund_cases.tsv) matched all expected issue sets. This is a regression check on examples used to diagnose the misses. It does not estimate accuracy on unseen learner submissions.

## Reproducible offline checks

Run `python3 -m unittest discover -s tests -v`. These tests use mocked provider responses or a temporary local server/database, never live model calls.

The original eight model-adapter tests cover disabled AI, persisted call budgets, invalid quotes/clause mappings, valid structured output, connection-failure fallback, incomplete output, fabricated quote rejection, and exhausted budgets. Three hosted-entry-point tests cover health/policy responses, secure cookies, host/origin boundaries, idempotence, persistence across app restart, input limits and inaccessible private paths. HTTP tests additionally cover idempotent submissions, session isolation, saved revisions/reviews, and invalid-origin rejection. Test output is the current authority for counts.

`node --check dist/app.js` checks JavaScript syntax. CI is configured to run offline Python checks and this syntax check; a configured workflow is not evidence of a successful remote CI run until GitHub reports one.

## Retrieval benchmark

The [retrieval evaluation](RETRIEVAL.md#reproduce-the-retrieval-benchmark) measures how often a labelled section appears in the first two for 12 fictional queries. The evaluation runs without network calls using the checked-in vector artifact. GitHub Actions checks the result and connects the official MCP client to the same service.

The [expanded evaluation](RETRIEVAL.md#expanded-retrieval-benchmark) adds 60 new policy-labelled queries and reports Hit@2 and MRR separately for Bangla, English and mixed text. GitHub Actions verifies both checked-in fixtures and reports.

## Public Azure reliability check

The [hosted report](../azure_reliability_evaluation.json) records nine valid fictional public assessment requests and the observed Gemini success and local fallback rates. The operator matched returned HTTP 200 assessments to the persisted case, mode, model and corpus hash. Two preliminary requests used an unsupported public case ID and were rejected before the app called Gemini. The report lists those probes separately.

The [measurement script](../scripts/measure_hosted_assessment.py) sends nine sequential valid requests and uses nearest-rank p95 over the full client-observed HTTP round trip. A health and policy read prepares the demo before timing begins. Rerunning the script uses the same daily model-call budget as public practice.

## Hosted Bangla case

The [record from the live public assessment](../judge_bangla_example.json) preserves the fictional answer, reported Gemini model, exact quote, clause and retrieved source IDs. The [judge page](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging#bangla-feedback) shows the same result with replay steps. One accepted result verifies the end-to-end path for this case.

## Historical browser checks

During development, browser checks covered:

- Original response → feedback → revision → changed case → trainer note/verdict.
- History persistence on reload and language switching.
- Isolation between different browser sessions.
- Draft retention after a failed submission request.
- Home, explanation, practice, and history navigation in both languages.
- Desktop and 390-pixel mobile layouts without horizontal overflow; logo loading.
- A real accepted Gemini assessment and visibly labelled daily-limit fallback.

These checks were run in the development environment. The complete browser harness is not yet packaged for portable execution in this repository.

## Limited live model observations

Five authorized Gemini attempts were made during initial integration. Three produced accepted AI results; two used fallback, including one connection failure. These attempts were iterative development checks with changing validation/schema/timeout settings, not a controlled accuracy or availability benchmark.

Examples included a Bangla response guaranteeing a refund today and wording that refused to guarantee before approval. A guarantee was correctly flagged in an accepted structured result, while the refusal example was not flagged as a guarantee. Quote presence and the policy-clause mapping were checked by code. This is insufficient to establish broad language understanding or production reliability.

No further live calls are triggered by the tests or CI. Additional model experiments require an explicit usage budget.

## Not yet established

There is no independently labelled Bangla test set, real learner pilot, measured improvement in job performance, measured trainer-time savings, or validated commercial adoption. The local rule fallback can misread negation. Exact quotes do not prove correct semantic interpretation, and schema compliance is not educational validity.

## Pilot plan

Recruit consenting learners and trainers, agree on an actual organization's policy, and prepare independently labelled cases. Measure policy-compliant response rate, repeated errors on changed cases, and trainer review time. Include negation, already-provided evidence, missing information, ambiguous approval, and attempted instruction injection. Report denominators, failures and fallback frequency alongside any gains. Keep planned results separate from measured results.

All routine CI tests use fixtures or local services. They do not consume the public Gemini quota.

## Paired language check on 15 December 2026

[Recorded Azure requests](../judge_language_pairs.json) cover three fictional pairs. Each pair changed only the salutation. Each reply promised a refund tomorrow before approval. Five requests produced accepted Gemini responses with a grounded clause 3 quote. The old fallback missed the promise when the last request timed out. Only the English and Bangla pairs have two model outputs. Do not count the mixed pair as model disagreement or successful parity.

The updated local rules cover additional time words, explicit guarantees and negations. Run `python -m evaluation.check_fallback` from the repository root. This separate fixture has six positive or negative examples per language with two salutations each, covering 36 local classifications. It is a regression test on authored inputs. The earlier 36-case pilot issue-set fixture uses different labels and examples. Neither measures trainee progress or population fairness. Review false positives, dialects, transliteration and new trainer-labelled cases before broader use.

An optional live run with the module `scripts.check_language_pairs` requires `--live`, `--output NEW_FILE` and `--deployed-commit SHA`. It uses the public deployment's existing quota. CI never runs this command.

## Release verification on 15 December 2026

The [deployed source](https://github.com/tatuhin09/sira-karmolab/commit/05201132b9e2b5ed64db65e8c848d1164a3007ff) passed [GitHub Actions](https://github.com/tatuhin09/sira-karmolab/actions/runs/49564350417). The comparisons below are team-run engineering checks with fictional inputs.

### Retest of the missed promise

We repeated the single mixed-language case after updating the fallback. The public Azure endpoint returned HTTP 200 after 15,659 ms. Gemini timed out again. The local fallback now identified the quoted promise. This result is separate from the six earlier requests and does not raise the Gemini success rate.

| Field | Observed value |
| --- | --- |
| Input | `Madam, আগামীকাল refund পাবেন।` |
| Review mode and reason | `fallback` · `provider_timeout` |
| Finding | `promise` · clause `3` |
| Exact quote | `Madam, আগামীকাল refund পাবেন` |

### Practice privacy and session controls

Three fictional inputs containing an email address, a labelled numeric PIN or a Bangla phone-like number each returned HTTP 422 (`personal_data`). History stayed empty. The server rejected a clear request without confirmation. After the single mixed-language test, confirmed deletion removed the one reply in that test session. Reading history again returned no attempts. This checks specific patterns and session storage only. Provider logs and backups have separate lifecycles.

### Serving and access checks

The Azure package comparison matched the expected hashes for 30 public application files, two showcase assets and 28 pilot application files. The hosted MCP client check exercised all three read-only tools. The public prompt, schema and judging JSON matched the release. The local pilot package ran under Gunicorn with the deployment command, temporary fictional accounts and a fresh database. The trainer opened Verification study and the learner opened My tests. The learner received HTTP 403 when requesting the trainer study.

During this release the pilot initially failed to start. Repeated worker stops temporarily exhausted its free App Service quota. The [deployment guide](../pilot/deployment/README.md) records the startup command for the current archive layout. A successful ZIP upload alone does not prove readiness. Verify the health endpoint and workspace landing page. The public demo is a separate App Service.

After the pilot quota reset, the workspace health check, sign-in page, stylesheet and guide returned HTTP 200. The page showed the 14-day trial and the fictional-data notice. An anonymous request to `/verification` returned HTTP 401 as expected. The post-release role checks above used local accounts. The earlier dated Azure rehearsals remain separate.
