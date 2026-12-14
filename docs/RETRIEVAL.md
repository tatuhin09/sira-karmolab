# Policy retrieval and evaluation

Open the [live retrieval explorer](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/retrieval) to compare keyword, dense vector and hybrid rankings for a fictional case. The page uses the same policy pack and ranking implementation as the practice apps.

## Architecture

1. The build splits three [Markdown policy playbooks](../policy_sources) at their headings into 11 bilingual, variable-length sections. Each section includes an editor-authored note situating it inside its parent playbook. The parent scope and local note are prepended to the BM25 and embedding inputs.
2. Gemini Embedding 001 builds 256-dimensional document and query vectors in two batches. The query vectors cover the fixed fictional app cases and the checked-in evaluation fixture. The artifacts store bounded 16-bit vector representations. The build verifies dimensions, clause references and case-text fingerprints.
3. The practice apps rank contextual playbook text with BM25 and normalized cosine similarity, fuse the rankings and prioritize the safety guidance tied to the current case. The trainee reply can contribute a small lexical signal. Both apps load the committed index in memory and perform vector search locally.
4. Gemini review receives the three authoritative clauses and up to two selected sections. Provisional findings are checked for a valid clause and an exact quote. The result preserves the corpus fingerprint and selected evidence. The embedding service receives only the fictional build inputs. Practice replies use the existing review request.

## Reproduce the retrieval benchmark

The frozen fixture has 12 labelled fictional queries, with four per language group. Its fixed expected sections are in [retrieval_cases.csv](../evaluation/retrieval_cases.csv). The report contains the results for every query. The benchmark ranks the query alone with the same methods as the public explorer. It does not apply the live case priority or use training outcomes.

```sh
python3 scripts/build_policy_index.py --verify
python3 -m evaluation.run_retrieval --check-report
```

Hit@2 was 7/12 for BM25, 9/12 for dense search and 8/12 for hybrid search. MRR was 0.641, 0.690 and 0.694 respectively. The sample is small. Hybrid is the practice default because it can combine the fixed case's meaning with the terms present in a new reply.

To update the corpus or fixtures, set `GEMINI_API_KEY` privately in the process environment and run `python3 scripts/build_policy_index.py` followed by `python3 -m evaluation.run_retrieval --write-report`. The builder writes the public and pilot index copies together. Any edit to the fixed bilingual case text needs a rebuilt index. A GitHub Actions gate checks that both copies and the report match the source.

## Expanded retrieval benchmark

The [expanded fixture](../evaluation/expanded_retrieval_cases.csv) contains 60 policy-labelled fictional queries, with 20 Bangla, 20 English and 20 mixed-language queries. The labels were frozen before embedding. The new [report](../expanded_retrieval_evaluation.json) preserves every expected source and rank, the fixture digest and results per language. Ranking uses the same contextual index and scores queries without case priority or learner-reply terms. The original 12-query fixture is still reproducible.

```sh
python3 scripts/build_policy_index.py --expanded --verify
python3 -m evaluation.run_retrieval --expanded --check-report
```

To regenerate only the expanded query vectors, set `GEMINI_API_KEY` privately and run `python3 scripts/build_policy_index.py --expanded` followed by `python3 -m evaluation.run_retrieval --expanded --write-report`. This leaves the deployed index and its case vectors in place. The [public judging page](https://sira-karmolab-tatuhin09.azurewebsites.net/docs/judging#technical-execution) publishes the comparison alongside the Azure reliability check.

## MCP

The [Streamable HTTP endpoint](https://sira-karmolab-tatuhin09.azurewebsites.net/mcp) supports read-only JSON-RPC tool calls. It follows the public dossier publishing window and serves 405 to requests for a separate event stream. The tools are `list_cases`, `retrieve_policy` and `retrieval_evaluation`. Their scope is fictional public case and retrieval material. The endpoint has no access to trainer records, session history, writes or model generation.

Verify interoperability with the official Python MCP client.

```sh
python3 -m pip install mcp==1.30.0
python3 scripts/smoke_policy_mcp.py https://sira-karmolab-tatuhin09.azurewebsites.net/mcp
```
