from fastapi import Request
from uuid import uuid4
import json


def extract_request_context(req: Request):
    trace_id = req.headers.get("x-b3-traceid") or str(uuid4())
    request_id = req.headers.get("x-request-id") or str(uuid4())
    return {"trace_id": trace_id, "request_id": request_id}


def log_with_context(context: dict, message: str, data: dict = None):
    out = {
        "timestamp": __import__("datetime").datetime.utcnow().isoformat() + "Z",
        "trace_id": context.get("trace_id"),
        "request_id": context.get("request_id"),
        "message": message,
    }
    if data:
        out["data"] = data
    print(json.dumps(out))
