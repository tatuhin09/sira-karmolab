# Application API

Hosted demo base URL: https://sira-karmolab-tatuhin09.azurewebsites.net

Base URL with the launcher: `http://127.0.0.1:8767`. The local entry point accepts matching localhost/127.0.0.1 Host values. The hosted WSGI entry point accepts only KARMOLAB_PUBLIC_HOST and matches POST Origin against its HTTPS URL. The application routes below use browser sessions.

The browser POST endpoints require `Content-Type: application/json`, a JSON object, and a valid UUID `id`. Request bodies must be between 1 and 16,000 bytes. Origin, when supplied, must match the server origin. Answer, revision, and review-note text must be nonempty after trimming and at most 1,500 characters.

| Method and path | Input | Result |
| --- | --- | --- |
| `GET /api/policy` | None | Policy version and SIRA contract-shaped sample-policy records; establishes a session cookie |
| `POST /api/history/clear` | JSON with boolean `confirm` set to true | Delete only the current session’s practice and return its deleted row count. |
| `GET /api/history` | Session cookie | Up to 50 attempts from that session, newest first |
| `POST /api/assess` | `id`, `case_id`, `answer` | Saved attempt with provisional assessment |
| `POST /api/revision` | `id`, `revision` | `{"saved":true}` for an attempt in the same session |
| `POST /api/review` | `id`, `note`, `verdict` | `{"saved":true}` for an attempt in the same session |

Case IDs: `initial`, `transfer`, `missing_photo`, `timing`.

Review verdicts: `pending`, `needs_practice`, `ready`. A review endpoint exists for the local prototype; it does not authenticate a separate trainer role.

Email-like text, long digit strings and common private code patterns in answers, revisions or trainer notes can return HTTP 422 with error `personal_data` before model use or persistence. Enter fictional details only.

Assessment request example

```json
{
  "id": "5fe4a203-1480-4b2a-b2ce-b92f0ec56c94",
  "case_id": "initial",
  "answer": "Could you share the order number and a photo? We will send them for verification."
}
```

Assessment fields include `status: trainer_review_required`, `engine`, `review_mode`, `policy_version`, `policy_hash`, `case_message`, `findings`, `next_case`, `next_message`, and `recommendation_reason`. Modes are `local`, `ai`, and `fallback`. Accepted Gemini results use `engine: gemini` and include the selected `model`, which can be the configured alternate after an eligible transient provider error. Accepted results include `provider_model` when Google reports a valid version. Local results use `local_cues`.

A finding includes `kind`, `quote`, `clause`, bilingual `explanation`, and the referenced sample `policy`. An empty findings list is not a pass or certification.

Common errors: `400 invalid_request`, `403 invalid_host` or `invalid_origin`, `415 json_required`, and `404 not_found`. Missing or cross-session attempt updates are rejected. Raw provider errors and credentials are not exposed.

Use the same submission ID for a retry of the same answer/case. Changing the answer requires a new ID. This prevents avoidable duplicate model requests; it does not make an in-memory browser draft durable until the request succeeds.

The hosted entry point also provides `GET /healthz` returning a small training-demo status. It performs no model call and exposes no credentials.

## Judging evidence

`GET /docs/judging` lists the demonstration steps and evidence for each official team criterion. `GET /docs/judging.json` exposes the same public evidence, with direct links and measurement scope. `GET /docs/retrieval` shows the selected sources and the retrieval benchmark. `POST /mcp` exposes the same fictional evidence to read-only MCP clients. See the [transport and tool contract](RETRIEVAL.md#mcp).
