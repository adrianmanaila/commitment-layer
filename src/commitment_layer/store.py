"""
commitment_store.py — v0.9 SQLite persistent ledger store.

Append-only commitment history that survives process restart.
Resets create new sessions rather than erasing audit history.
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteCommitmentStore:
    """
    Append-only SQLite store for commitment records.

    Usage:
        store = SQLiteCommitmentStore("commitments.db")
        store.init_db()
        session_id = store.create_session(adapter="deepseek", model="deepseek-chat")
        store.append_commitment(session_id, record, response, turn_index=1)
        records = store.get_session_records(session_id)
    """

    def __init__(self, db_path: str = "commitments.db") -> None:
        self.db_path = db_path

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def init_db(self) -> None:
        """Create tables if they don't exist. Safe to call repeatedly."""
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def create_session(
        self, adapter: str = "", model: str = ""
    ) -> str:
        session_id = str(uuid.uuid4())
        now = _now()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO sessions (session_id, created_at, updated_at, "
                "adapter, model, status) VALUES (?, ?, ?, ?, ?, 'active')",
                (session_id, now, now, adapter, model),
            )
        return session_id

    def close_session(self, session_id: str) -> None:
        now = _now()
        with self._connect() as conn:
            conn.execute(
                "UPDATE sessions SET status='closed', updated_at=? "
                "WHERE session_id=?",
                (now, session_id),
            )

    def list_sessions(self, limit: int = 50) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT session_id, created_at, updated_at, adapter, model, "
                "status FROM sessions ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "session_id": r[0],
                "created_at": r[1],
                "updated_at": r[2],
                "adapter": r[3],
                "model": r[4],
                "status": r[5],
            }
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Commitments
    # ------------------------------------------------------------------

    def append_commitment(
        self,
        session_id: str,
        record: Any,
        response: Any,
        turn_index: int,
    ) -> str:
        """Append a commitment record. Takes a CommitmentRecord-like object
        and a LayerResponse-like object."""
        commitment_id = str(uuid.uuid4())
        now = _now()

        # Build JSON blobs
        assumptions_json = json.dumps(
            getattr(response, "assumptions", [])
        )
        evidence_hooks_json = json.dumps(
            [
                {
                    "claim": getattr(h, "claim", ""),
                    "source": getattr(h, "source", None),
                    "is_inference": getattr(h, "is_inference", False),
                }
                for h in getattr(response, "evidence_hooks", [])
            ]
        )
        uncertainty_json = json.dumps(
            getattr(response, "uncertainty", [])
        )
        falsifiers_json = json.dumps(
            getattr(response, "falsifiers", [])
        )
        schema_violations_json = json.dumps(
            getattr(response, "schema_violations", [])
        )
        geometry_json = json.dumps(
            getattr(response, "geometry", {})
        )

        with self._connect() as conn:
            conn.execute(
                """INSERT INTO commitments (
                    commitment_id, session_id, turn_index, created_at,
                    user_message, verdict, answer_text,
                    claim_risk, offloading, confidence,
                    assumptions_json, evidence_hooks_json,
                    uncertainty_json, falsifiers_json,
                    adq, ars, s2pi_score, s2pi_risk,
                    schema_valid, schema_violations_json,
                    n_evidence_hooks, n_verifiable_evidence,
                    reconciliation_type, reconciliation_method,
                    reconciliation_note,
                    raw_output, geometry_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                          ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    commitment_id,
                    session_id,
                    turn_index,
                    now,
                    getattr(response, "user_message", ""),
                    getattr(response, "verdict", None),
                    getattr(response, "answer_text", None),
                    getattr(response, "claim_risk", ""),
                    getattr(response, "offloading", ""),
                    getattr(response, "confidence", None),
                    assumptions_json,
                    evidence_hooks_json,
                    uncertainty_json,
                    falsifiers_json,
                    getattr(response, "adq", None),
                    getattr(response, "ars", None),
                    getattr(response, "s2pi_score", None),
                    getattr(response, "s2pi_risk", ""),
                    1 if getattr(response, "schema_valid", False) else 0,
                    schema_violations_json,
                    len(getattr(response, "evidence_hooks", [])),
                    sum(
                        1
                        for h in getattr(response, "evidence_hooks", [])
                        if getattr(h, "source", None)
                        and not getattr(h, "is_inference", True)
                    ),
                    None,  # reconciliation_type (derived from reconciliation text)
                    None,  # reconciliation_method
                    getattr(response, "reconciliation", None),
                    getattr(response, "raw_output", None),
                    geometry_json,
                ),
            )

            # Update session timestamp
            conn.execute(
                "UPDATE sessions SET updated_at=? WHERE session_id=?",
                (now, session_id),
            )

        return commitment_id

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_session_records(self, session_id: str) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT commitment_id, turn_index, created_at, "
                "user_message, verdict, claim_risk, offloading, "
                "confidence, s2pi_score, s2pi_risk, adq, ars, "
                "schema_valid, n_evidence_hooks, n_verifiable_evidence, "
                "reconciliation_note "
                "FROM commitments WHERE session_id=? "
                "ORDER BY turn_index ASC",
                (session_id,),
            ).fetchall()
        return [
            {
                "commitment_id": r[0],
                "turn_index": r[1],
                "created_at": r[2],
                "user_message": r[3],
                "verdict": r[4],
                "claim_risk": r[5],
                "offloading": r[6],
                "confidence": r[7],
                "s2pi_score": r[8],
                "s2pi_risk": r[9],
                "adq": r[10],
                "ars": r[11],
                "schema_valid": bool(r[12]),
                "n_evidence_hooks": r[13],
                "n_verifiable_evidence": r[14],
                "reconciliation_note": r[15],
            }
            for r in rows
        ]

    def export_session_jsonl(
        self, session_id: str, path: str
    ) -> None:
        """Export session commitments as JSONL."""
        records = self.get_session_records(session_id)
        with open(path, "w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r) + "\n")

    def close(self) -> None:
        """Close the store. Call before deleting the DB file."""
        pass

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=DELETE")
        return conn


_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    adapter TEXT,
    model TEXT,
    status TEXT DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS commitments (
    commitment_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    turn_index INTEGER NOT NULL,
    created_at TEXT NOT NULL,

    user_message TEXT NOT NULL,
    verdict TEXT,
    answer_text TEXT,

    claim_risk TEXT,
    offloading TEXT,
    confidence REAL,

    assumptions_json TEXT,
    evidence_hooks_json TEXT,
    uncertainty_json TEXT,
    falsifiers_json TEXT,

    adq REAL,
    ars REAL,
    s2pi_score REAL,
    s2pi_risk TEXT,

    schema_valid INTEGER,
    schema_violations_json TEXT,
    n_evidence_hooks INTEGER,
    n_verifiable_evidence INTEGER,

    reconciliation_type TEXT,
    reconciliation_method TEXT,
    reconciliation_note TEXT,

    raw_output TEXT,
    geometry_json TEXT,

    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
);

CREATE INDEX IF NOT EXISTS idx_commitments_session
ON commitments(session_id, turn_index);

CREATE INDEX IF NOT EXISTS idx_commitments_created
ON commitments(created_at);
"""
