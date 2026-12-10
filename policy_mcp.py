"""Read-only stateless Streamable HTTP transport for public judging evidence."""
import json

from flask import jsonify, request

from assessment import CASES
from policy_context import CORPUS_VERSION, METHODS, retrieve

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26")
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
NO_ARGUMENTS = {"type": "object", "properties": {}, "additionalProperties": False}
TOOLS = (
    {"name": "list_cases", "description": "List fictional public support cases and known evidence.",
     "inputSchema": NO_ARGUMENTS, "annotations": READ_ONLY},
    {"name": "retrieve_policy", "description": "Show the policy and up to two retrieved passages for one public case.",
     "inputSchema": {"type": "object", "properties": {"case_id": {"type": "string", "enum": list(CASES)},
                    "method": {"type": "string", "enum": list(METHODS), "default": "hybrid"}},
                    "required": ["case_id"], "additionalProperties": False}, "annotations": READ_ONLY},
    {"name": "retrieval_evaluation", "description": "Read the published retrieval benchmark and its scope.",
     "inputSchema": NO_ARGUMENTS, "annotations": READ_ONLY},
)


def response(identifier, result=None, *, code=None, message=None, status=200):
    body = {"jsonrpc": "2.0", "id": identifier}
    if code is None:
        body["result"] = result
    else:
        body["error"] = {"code": code, "message": message}
    return jsonify(body), status


def call_tool(params, evaluation):
    name = params.get("name")
    args = params.get("arguments", {})
    if not isinstance(args, dict):
        raise ValueError
    if name == "list_cases" and not args:
        return {"cases": CASES, "corpus_version": CORPUS_VERSION}
    if name == "retrieval_evaluation" and not args:
        return {"scope": "Labelled fictional engineering fixture",
                **{key: evaluation[key] for key in ("questions", "metrics", "corpus_sha256")}}
    if name == "retrieve_policy" and args.keys() <= {"case_id", "method"}:
        case_id = args.get("case_id")
        method = args.get("method", "hybrid")
        if isinstance(case_id, str) and case_id in CASES and method in METHODS:
            return {"case_id": case_id, **retrieve(case_id, method=method)}
    raise ValueError


def attach_mcp(app, require_published, evaluation):
    @app.route("/mcp", methods=["GET","POST","DELETE"])
    def policy_mcp():
        require_published()
        if request.method != "POST":
            return "", 405, {"Allow": "POST"}
        if not request.accept_mimetypes["application/json"] or not request.accept_mimetypes["text/event-stream"]:
            return response(None, code=-32600, message="Accept JSON and SSE", status=406)
        version = request.headers.get("MCP-Protocol-Version", PROTOCOLS[1])
        if version not in PROTOCOLS:
            return response(None, code=-32600, message="Unsupported protocol version", status=400)
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
            return response(None, code=-32600, message="Invalid Request", status=400)
        identifier, method = payload.get("id"), payload.get("method")
        if not isinstance(method, str) or ("id" in payload and type(identifier) not in (int, str)):
            return response(None, code=-32600, message="Invalid Request", status=400)
        if "id" not in payload:
            return "", 202
        params = payload.get("params", {})
        if not isinstance(params, dict):
            return response(identifier, code=-32602, message="Invalid params")
        if method == "initialize":
            expected = params.get("protocolVersion")
            return response(identifier, {"protocolVersion": expected if expected in PROTOCOLS else PROTOCOLS[0],
                                         "capabilities": {"tools": {"listChanged": False}},
                                         "serverInfo": {"name": "sira-karmolab-policy", "version": "1.0.0"}})
        if method == "ping":
            return response(identifier, {})
        if method == "tools/list":
            return response(identifier, {"tools": TOOLS})
        if method == "tools/call":
            try:
                data = call_tool(params, evaluation)
            except ValueError:
                return response(identifier, code=-32602, message="Unknown tool or invalid arguments")
            result = {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                      "structuredContent": data, "isError": False}
            return response(identifier, result)
        return response(identifier, code=-32601, message="Method not found")
