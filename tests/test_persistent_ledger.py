"""
test_persistent_ledger.py — v0.9 persistent ledger acceptance tests.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from commitment_layer.store import SQLiteCommitmentStore


def check(name: str, ok: bool, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] {name}" + (f"  ({detail})" if detail else ""))


def test_basic_persistence():
    """Create store, init DB, verify tables exist."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        store = SQLiteCommitmentStore(db_path)
        store.init_db()
        # Verify tables exist
        conn = store._connect()
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = [r[0] for r in tables]
        conn.close()
        check("tables created", "sessions" in table_names and "commitments" in table_names)
        check("table count", len(table_names) == 2)
    finally:
        try: os.unlink(db_path)
        except: pass


def test_create_session():
    """Create a session and verify it exists."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        store = SQLiteCommitmentStore(db_path)
        store.init_db()
        sid = store.create_session(adapter="deepseek", model="deepseek-chat")
        sessions = store.list_sessions()
        check("session created", len(sessions) == 1)
        check("session ID matches", sessions[0]["session_id"] == sid)
        check("adapter stored", sessions[0]["adapter"] == "deepseek")
        check("model stored", sessions[0]["model"] == "deepseek-chat")
    finally:
        try: os.unlink(db_path)
        except: pass


def test_append_and_retrieve():
    """Append a commitment and retrieve it."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        store = SQLiteCommitmentStore(db_path)
        store.init_db()
        sid = store.create_session()

        # Mock a response object
        class MockHook:
            def __init__(self, claim, source, is_inference):
                self.claim = claim
                self.source = source
                self.is_inference = is_inference

        class MockResponse:
            pass

        resp = MockResponse()
        resp.assumptions = ["A1", "A2"]
        resp.evidence_hooks = [
            MockHook("Claim 1", "Source 1", False),
            MockHook("Claim 2", None, True),
        ]
        resp.uncertainty = ["U1"]
        resp.falsifiers = ["F1"]
        resp.schema_violations = []
        resp.verdict = "Test verdict"
        resp.answer_text = "Test answer"
        resp.claim_risk = "factual_current"
        resp.offloading = "cognitive"
        resp.confidence = 0.85
        resp.adq = 0.5
        resp.ars = 0.8
        resp.s2pi_score = 0.625
        resp.s2pi_risk = "low"
        resp.schema_valid = True
        resp.reconciliation = None
        resp.raw_output = '{"verdict": "Test"}'
        resp.geometry = {"adq": 0.5, "ars": 0.8, "s2pi": 0.625}
        resp.user_message = "What is Python?"

        store.append_commitment(sid, resp, resp, turn_index=1)

        records = store.get_session_records(sid)
        check("record appended", len(records) == 1)
        check("verdict stored", records[0]["verdict"] == "Test verdict")
        check("s2pi stored", records[0]["s2pi_score"] == 0.625)
        check("turn index", records[0]["turn_index"] == 1)

        # Append second turn
        resp2 = MockResponse()
        resp2.assumptions = ["B1"]
        resp2.evidence_hooks = []
        resp2.uncertainty = []
        resp2.falsifiers = []
        resp2.schema_violations = []
        resp2.verdict = "Second verdict"
        resp2.answer_text = "Second answer"
        resp2.claim_risk = "high_stakes"
        resp2.offloading = "procedural"
        resp2.confidence = 0.9
        resp2.adq = 0.6
        resp2.ars = 0.7
        resp2.s2pi_score = 0.857
        resp2.s2pi_risk = "moderate"
        resp2.schema_valid = True
        resp2.reconciliation = None
        resp2.raw_output = ""
        resp2.geometry = {}
        resp2.user_message = "Second question"

        store.append_commitment(sid, resp2, resp2, turn_index=2)

        records = store.get_session_records(sid)
        check("two records", len(records) == 2)
        check("turn order preserved", records[1]["turn_index"] == 2)

    finally:
        try: os.unlink(db_path)
        except: pass


def test_session_persistence_across_store_instances():
    """Verify data survives store re-initialization (simulates restart)."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        # First instance
        store = SQLiteCommitmentStore(db_path)
        store.init_db()
        sid = store.create_session(adapter="test", model="test-model")

        class MockHook:
            def __init__(self, claim, source, is_inference):
                self.claim = claim; self.source = source; self.is_inference = is_inference

        class MockResp:
            pass

        resp = MockResp()
        resp.assumptions = ["X"]
        resp.evidence_hooks = [MockHook("Claim", "Src", False)]
        resp.uncertainty = []
        resp.falsifiers = []
        resp.schema_violations = []
        resp.verdict = "Persistent verdict"
        resp.answer_text = ""
        resp.claim_risk = "factual"
        resp.offloading = "cognitive"
        resp.confidence = 0.75
        resp.adq = 0.4
        resp.ars = 0.6
        resp.s2pi_score = 0.667
        resp.s2pi_risk = "low"
        resp.schema_valid = True
        resp.reconciliation = None
        resp.raw_output = ""
        resp.geometry = {}
        resp.user_message = "Q"

        store.append_commitment(sid, resp, resp, turn_index=1)

        # Second instance (simulates restart)
        store2 = SQLiteCommitmentStore(db_path)
        store2.init_db()
        sessions = store2.list_sessions()
        check("sessions survive restart", len(sessions) >= 1)
        check("session ID preserved", sessions[0]["session_id"] == sid)

        records = store2.get_session_records(sid)
        check("records survive restart", len(records) == 1)
        check("verdict survives", records[0]["verdict"] == "Persistent verdict")

    finally:
        try: os.unlink(db_path)
        except: pass


def test_multiple_sessions():
    """Multiple sessions don't interfere."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        store = SQLiteCommitmentStore(db_path)
        store.init_db()

        s1 = store.create_session()
        s2 = store.create_session()

        sessions = store.list_sessions()
        check("two sessions", len(sessions) == 2)
        check("distinct IDs", sessions[0]["session_id"] != sessions[1]["session_id"])

        # Close first session
        store.close_session(s1)
        sessions = store.list_sessions()
        closed = [s for s in sessions if s["session_id"] == s1]
        check("session closed", closed[0]["status"] == "closed" if closed else False)

    finally:
        try: os.unlink(db_path)
        except: pass


def test_export_jsonl():
    """Export session as JSONL."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    try:
        store = SQLiteCommitmentStore(db_path)
        store.init_db()
        sid = store.create_session()

        class MockHook:
            def __init__(self, claim, source, is_inference):
                self.claim = claim; self.source = source; self.is_inference = is_inference

        class MockResp:
            pass

        resp = MockResp()
        resp.assumptions = []
        resp.evidence_hooks = []
        resp.uncertainty = []
        resp.falsifiers = []
        resp.schema_violations = []
        resp.verdict = "Export test"
        resp.answer_text = ""
        resp.claim_risk = ""
        resp.offloading = ""
        resp.confidence = 0.5
        resp.adq = 0.0
        resp.ars = 0.0
        resp.s2pi_score = 0.0
        resp.s2pi_risk = ""
        resp.schema_valid = True
        resp.reconciliation = None
        resp.raw_output = ""
        resp.geometry = {}
        resp.user_message = "Export this"

        store.append_commitment(sid, resp, resp, turn_index=1)

        export_path = db_path + "_export.jsonl"
        store.export_session_jsonl(sid, export_path)
        with open(export_path) as f:
            lines = [l.strip() for l in f if l.strip()]
        check("JSONL exported", len(lines) == 1)
        data = json.loads(lines[0])
        check("verdict in export", data.get("verdict") == "Export test")
        try: os.unlink(export_path)
        except: pass
    finally:
        try: os.unlink(db_path)
        except: pass


def main() -> int:
    print()
    print("=" * 60)
    print("  Commitment Layer v0.9 — Persistent Ledger Tests")
    print("=" * 60)
    print()

    tests = [
        ("Basic persistence", test_basic_persistence),
        ("Create session", test_create_session),
        ("Append and retrieve", test_append_and_retrieve),
        ("Survives store re-init", test_session_persistence_across_store_instances),
        ("Multiple sessions", test_multiple_sessions),
        ("Export JSONL", test_export_jsonl),
    ]

    passed = 0
    for name, fn in tests:
        print(f"--- {name} ---")
        try:
            fn()
            passed += 1
        except Exception as e:
            print(f"  [FAIL] {type(e).__name__}: {e}")
        print()

    total = len(tests)
    print(f"  Persistent ledger tests: {passed}/{total} pass")
    print()
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
