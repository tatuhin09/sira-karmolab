# Working in SIRA Karmolab

- The repository root is the public practice app. The independently deployable trainer workspace lives in `pilot/`. Keep their shared retrieval source and generated index in sync.
- Build the policy index from the fictional Markdown playbooks and the checked-in retrieval fixture with `python3 scripts/build_policy_index.py`. Read `docs/RETRIEVAL.md` for the inputs and embedding credential setup. The committed index is used in offline tests and deployments without credentials.
- Use the public and pilot test commands in the README. Run `python3 -m evaluation.run_retrieval` when comparing changes to lexical, vector or hybrid ranking.
- The public judging pages and MCP tools use the same retrieval implementation as practice. Keep the tool contracts limited to public fictional cases and policy source material.
