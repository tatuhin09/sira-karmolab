# Refund-policy evaluation · 9 December 2026

Run the fictional fallback fixture from the workspace directory with
`PYTHONPATH=. python3 -B evaluation/run_refund_cases.py`.

The expected issue labels were authored by the team. Each of the Bangla,
English and mixed-language subsets has 12 examples. The benchmark compares
the set of issue tags (promise, duplicate evidence request or missing evidence).
A recorded verification observation is not counted as an issue.

| Language | Samples | Exact issue-set matches | Extra flags | Missed flags |
|---|---:|---:|---:|---:|
| Bangla | 12 | 12 | 0 | 0 |
| English | 12 | 11 | 0 | 1 |
| Mixed | 12 | 11 | 0 | 1 |
| Total | 36 | 34 | 0 | 2 |

Both baseline misses used an evening time commitment instead of “today”. The final-round rule update matches 36/36 on this same fixture, with zero extra or missed issue tags. The model spot check below predates the retrieval release.
The fixture includes negated promises, already-provided evidence, incomplete
evidence and changes in approval state.

Separately, four selected fixture replies were sent to the configured Gemini
3.1 Flash Lite with the same runtime validation and a four-call budget. Three
returned accepted AI observations. The Bangla promise returned a provider
connection failure at the timeout and used local fallback. Both evening
commitments and the English refusal-to-guarantee example returned the
expected issue set from Gemini. These cases were selected to test specific
behaviour. The record is not a model accuracy or availability estimate.

The hosted walkthrough used one additional sample case and one revision.
The first displayed the labelled fallback and flagged clause 3. The
revision used live Gemini. Neither the recorded demo nor these synthetic
checks establish learner outcomes, trainer savings or commercial demand.
