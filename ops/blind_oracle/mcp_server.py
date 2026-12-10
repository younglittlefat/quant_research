"""Newline-delimited MCP stdio. The launcher binds one campaign to the connection."""
import argparse
import json
import os
import sys

from quant_research_blind_oracle import OracleError
if not __package__:
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from ops.blind_oracle.cli import DEFAULT_FACTORY, load_oracle

VERSION = "2025-06-18"
STRING = {"type": "string"}
SUBMIT = dict(signal_code=STRING, construction={"type": "object"}, hypothesis=STRING,
              regime_prediction=STRING, vault={"enum": ["V0", "V1", "V2"]})
SCHEMAS = {"describe_schema": {}, "submit": SUBMIT, "get_feedback": {"trial_id": STRING}, "budget_status": {}}
TOOLS = [{"name": "oracle_"+name, "description": desc, "inputSchema": {"type": "object",
          "properties": {"campaign_id": STRING, **props}, "additionalProperties": False,
          "required": ["campaign_id", *(k for k in props if k != "vault")]}}
         for (name, props), desc in zip(SCHEMAS.items(), (
             "Read anonymous fields and construction choices.", "Evaluate a pure signal on an open vault.",
             "Read a trial's public feedback.", "Read remaining budgets and C5."))]

ITEM = {k: v for k, v in SUBMIT.items() if k != "vault"}
TOOLS.append({"name": "oracle_submit_wave", "description": "Evaluate up to five submissions sequentially.",
              "inputSchema": {"type": "object", "required": ["campaign_id", "submissions"],
                              "additionalProperties": False, "properties": {
                                  "campaign_id": STRING, "vault": SUBMIT["vault"],
                                  "submissions": {"type": "array", "minItems": 1, "maxItems": 5,
                                                  "items": {"type": "object", "properties": ITEM,
                                                            "required": list(ITEM), "additionalProperties": False}}}}})


def submit_wave(oracle, campaign_id, submissions, vault="V1"):
    if not isinstance(submissions, list) or not 1 <= len(submissions) <= 5:
        raise OracleError("INVALID_SUBMISSION")
    from quant_research_blind_oracle.ledger import identity
    from quant_research_blind_oracle.schema import SubmissionSpec
    results = []
    seen_v2 = set()
    for index, item in enumerate(submissions):
        try:
            if not isinstance(item, dict) or item.keys() != ITEM.keys():
                raise OracleError("INVALID_SUBMISSION")
            if vault == "V2":
                defn = identity(SubmissionSpec(**item).record())
                if defn in seen_v2:
                    raise OracleError("DUPLICATE_IN_WAVE")
                seen_v2.add(defn)
            trial = oracle.submit(campaign_id, **item, vault=vault)
            report = oracle.get_feedback(campaign_id, trial["trial_id"])
            results.append(dict(index=index, trial_id=trial["trial_id"], feedback=report))
        except Exception as exc:
            code = exc.public_code() if isinstance(exc, OracleError) else "ORACLE_FAILURE"
            results.append(dict(index=index, error=code))
    return {"results": results}


def rpc_error(rid, code, message):
    return dict(jsonrpc="2.0", id=rid, error=dict(code=code, message=message))


def serve(oracle, campaign, reader, writer):
    ready = False
    while line := reader.readline(65537):
        rid = None
        try:
            if len(line) > 65536:
                while line and not line.endswith(b"\n"):
                    line = reader.readline(65537)
                raise ValueError()
            msg = json.loads(line)
            if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
                raise ValueError()
            method, params, rid = msg["method"], msg.get("params", {}), msg.get("id")
            if "id" not in msg:
                continue
            if type(rid) not in (str, int):
                rid = None
                raise ValueError()
            if method == "initialize":
                version = params.get("protocolVersion")
                result = dict(protocolVersion=version if version in (VERSION, "2024-11-05", "2025-03-26") else VERSION,
                              capabilities={"tools": {}}, serverInfo={"name": "blind-oracle", "version": "1"})
                ready = True
            elif method == "ping":
                result = {}
            elif not ready:
                raise ValueError()
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                name, args = params["name"], params["arguments"]
                spec = next((t for t in TOOLS if t["name"] == name), None)
                if spec is None or not isinstance(args, dict):
                    raise ValueError()
                schema = spec["inputSchema"]
                if not set(schema["required"]) <= set(args) <= set(schema["properties"]) or args["campaign_id"] != campaign:
                    raise ValueError()
                try:
                    if name == "oracle_submit_wave":
                        value = submit_wave(oracle, **args)
                    else:
                        value = getattr(oracle, name[len("oracle_"):])(**args)
                    result = {"content": [{"type": "text", "text": json.dumps(value, allow_nan=False)}]}
                except Exception as exc:
                    error = exc.public_code() if isinstance(exc, OracleError) else "ORACLE_FAILURE"
                    result = {"isError": True, "content": [{"type": "text", "text": error}]}
            else:
                reply = rpc_error(rid, -32601, "Unknown method")
            if method in ("initialize", "ping", "tools/list", "tools/call"):
                reply = dict(jsonrpc="2.0", id=rid, result=result)
        except json.JSONDecodeError:
            reply = rpc_error(None, -32700, "Parse error")
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
            reply = rpc_error(rid, -32602, "Invalid request parameters")
        writer.write((json.dumps(reply, allow_nan=False)+"\n").encode())
        writer.flush()


def preflight(oracle, campaign):
    schema = oracle.describe_schema(campaign)
    budget = oracle.budget_status(campaign)
    return {"campaign_id": campaign, "features": len(schema["features"]), "menu": schema["menu"], "budget": budget}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factory", default=DEFAULT_FACTORY)
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--preflight", action="store_true",
                        help="Verify oracle schema and budget reads in the current environment, then exit.")
    args = parser.parse_args()
    if args.preflight:
        try:
            summary = preflight(load_oracle(args.factory), args.campaign)
        except Exception as exc:
            print(f"PREFLIGHT_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
            raise SystemExit(1) from None
        print(json.dumps(summary, ensure_ascii=True, allow_nan=False))
        return
    with os.fdopen(os.dup(sys.stdout.fileno()), "wb") as protocol, open(os.devnull, "wb") as quiet:
        os.dup2(quiet.fileno(), sys.stdout.fileno())
        os.dup2(quiet.fileno(), sys.stderr.fileno())
        serve(load_oracle(args.factory), args.campaign, sys.stdin.buffer, protocol)


if __name__ == "__main__":
    main()
