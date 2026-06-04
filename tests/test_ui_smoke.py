"""
test_ui_smoke.py — v0.3 UI acceptance smoke test.

Requires the FastAPI server to be running on 127.0.0.1:8787.

Usage:
  uvicorn commitment_api:app --host 127.0.0.1 --port 8787
  python test_ui_smoke.py

Acceptance line:
  commitment_layer_ui_v0_3_pass = server + chat + ledger + reset + geometry
"""

from __future__ import annotations

import sys
import time
import urllib.error
import urllib.request
import json

BASE = "http://127.0.0.1:8787"
PASS = chr(10003) + " PASS"
FAIL = chr(10007) + " FAIL"


def request(method: str, path: str, body: dict | None = None) -> tuple[int, dict | str]:
    url = BASE + path
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"} if body else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            text = resp.read().decode()
            ct = resp.headers.get("Content-Type", "")
            if "application/json" in ct:
                return resp.status, json.loads(text)
            return resp.status, text
    except urllib.error.HTTPError as e:
        text = e.read().decode()
        try:
            return e.code, json.loads(text)
        except json.JSONDecodeError:
            return e.code, text
    except urllib.error.URLError:
        return -1, "Server not reachable"


def check(name: str, ok: bool, detail: str = "") -> bool:
    status = PASS if ok else FAIL
    msg = f"  {status} {name}"
    if detail:
        msg += f"\n         {detail}"
    print(msg)
    return ok


def main() -> int:
    print()
    print("=" * 60)
    print("  Commitment Layer UI v0.3 — Smoke Test")
    print("=" * 60)

    results: list[bool] = []

    # 1. Server responds at /
    print()
    print("--- Server ---")
    status, body = request("GET", "/")
    results.append(check(
        "GET / responds 200",
        status == 200,
        f"got status {status}",
    ))
    if status == 200 and isinstance(body, str):
        results.append(check(
        "  page contains title",
        "Commitment Layer" in body,
        ))

    # 2. POST /api/chat returns mock response
    print()
    print("--- /api/chat ---")
    status, data = request("POST", "/api/chat", {
        "message": "Compare two explanations of inflation.",
    })
    results.append(check(
        "POST /api/chat responds 200",
        status == 200,
        f"got status {status}",
    ))
    if status == 200 and isinstance(data, dict):
        results.append(check(
        "  contains verdict",
        bool(data.get("verdict")),
        repr(data.get("verdict", "")[:60]),
        ))
        results.append(check(
        "  contains s2pi_score",
        isinstance(data.get("s2pi_score"), (int, float)),
        f"got {data.get('s2pi_score')}",
        ))
        results.append(check(
        "  contains adq",
        isinstance(data.get("adq"), (int, float)),
        f"got {data.get('adq')}",
        ))
        results.append(check(
        "  contains ars",
        isinstance(data.get("ars"), (int, float)),
        f"got {data.get('ars')}",
        ))
        results.append(check(
        "  assumptions is list",
        isinstance(data.get("assumptions"), list),
        f"type {type(data.get('assumptions')).__name__}",
        ))
        results.append(check(
        "  evidence is list",
        isinstance(data.get("evidence"), list),
        f"type {type(data.get('evidence')).__name__}",
        ))
        results.append(check(
        "  uncertainty is list",
        isinstance(data.get("uncertainty"), list),
        ))
        results.append(check(
        "  falsifiers is list",
        isinstance(data.get("falsifiers"), list),
        ))
        results.append(check(
        "  offloading is string",
        isinstance(data.get("offloading"), str),
        f"got {data.get('offloading')}",
        ))
        results.append(check(
        "  claim_risk is string",
        isinstance(data.get("claim_risk"), str),
        f"got {data.get('claim_risk')}",
        ))
        results.append(check(
        "  s2pi_risk is string",
        isinstance(data.get("s2pi_risk"), str),
        f"got {data.get('s2pi_risk')}",
        ))
        results.append(check(
        "  schema_valid is bool",
        isinstance(data.get("schema_valid"), bool),
        f"got {data.get('schema_valid')}",
        ))
        results.append(check(
        "  geometry is dict",
        isinstance(data.get("geometry"), dict),
        ))

    # 3. Ledger reads
    print()
    print("--- /api/ledger ---")
    status, data = request("GET", "/api/ledger")
    results.append(check(
        "GET /api/ledger responds 200",
        status == 200,
        f"got status {status}",
    ))
    if status == 200 and isinstance(data, dict):
        results.append(check(
        "  contains records",
        "records" in data,
        ))

    # 4. Reset
    print()
    print("--- /api/reset ---")
    status, data = request("POST", "/api/reset")
    results.append(check(
        "POST /api/reset responds 200",
        status == 200,
    ))
    if status == 200 and isinstance(data, dict):
        results.append(check(
        '  returns {"ok": true}',
        data.get("ok") is True,
        ))

    # 5. Ledger empty after reset
    print()
    print("--- Ledger after reset ---")
    status, data = request("GET", "/api/ledger")
    if status == 200 and isinstance(data, dict):
        records = data.get("records", [])
        results.append(check(
        "  records is empty list",
        isinstance(records, list) and len(records) == 0,
        f"got {len(records)} records",
        ))

    # 6. Raw geometry renders in chat response
    print()
    print("--- Geometry completeness ---")
    # Submit another message to check geometry
    status, data = request("POST", "/api/chat", {
        "message": "What is the treatment for this condition?",
        "s2pi_threshold": 5.0,
    })
    if status == 200 and isinstance(data, dict):
        geo = data.get("geometry", {})
        components = geo.get("components", {})
        expected_keys = [
            "assertive_modality", "conclusion_density",
            "route_visibility", "verification_hooks",
            "uncertainty_disclosure", "counterargument_quality",
            "n_evidence_hooks", "n_verifiable", "n_falsifiers", "n_assumptions",
        ]
        for key in expected_keys:
            present = key in components
            results.append(check(
            f"  geometry.components.{key}",
            present,
            f"got {components.get(key, 'missing')}" if present else "",
            ))

    # 7. Reconciliation warning when applicable
    print()
    print("--- Reconciliation ---")
    # Send two messages that could trigger reversal
    request("POST", "/api/chat", {
        "message": "Solar energy is the best renewable source.",
    })
    status, data = request("POST", "/api/chat", {
        "message": "Nuclear power is actually better for baseload.",
    })
    if status == 200 and isinstance(data, dict):
        results.append(check(
        "  reconciliation field present",
        "reconciliation" in data,
        ))

    # Summary
    print()
    print("-" * 60)
    passed = sum(1 for r in results if r)
    failed = sum(1 for r in results if not r)
    total = len(results)
    status_line = "PASS" if failed == 0 else f"FAIL ({failed}/{total})"
    print(f"  commitment_layer_ui_v0_3_pass = {status_line}")
    print(f"  Total: {total}  |  Pass: {passed}  |  Fail: {failed}")
    print("=" * 60)
    print()
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
