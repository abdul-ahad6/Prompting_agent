"""SQLite-backed artifact store for prompt agent sessions."""

import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


@dataclass
class RunRecord:
    """Represents a stored prompt run."""

    run_id: str
    prompt_version: int
    sample_version: int
    model: str
    outputs: list[dict[str, Any]]
    evaluated: bool
    created_at: str


class ArtifactStore:
    """Persist artifacts per session with SQLite."""

    def __init__(self, db_path: str = "data/prompt_agent.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS artifacts (
                    artifact_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    type TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
                );

                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    prompt_version INTEGER NOT NULL,
                    sample_version INTEGER NOT NULL,
                    model TEXT NOT NULL,
                    outputs TEXT NOT NULL,
                    evaluated INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
                );

                CREATE TABLE IF NOT EXISTS eval_criteria (
                    session_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
                );

                CREATE TABLE IF NOT EXISTS eval_results (
                    eval_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id),
                    FOREIGN KEY(run_id) REFERENCES runs(run_id)
                );

                CREATE TABLE IF NOT EXISTS session_evaluations (
                    eval_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    log_file TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
                );
                """
            )

    def create_session(self, session_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO sessions (session_id, created_at) VALUES (?, ?)",
                (session_id, datetime.utcnow().isoformat()),
            )

    def _next_version(self, session_id: str, artifact_type: str) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT MAX(version) AS max_version FROM artifacts WHERE session_id = ? AND type = ?",
                (session_id, artifact_type),
            ).fetchone()
            max_version = row["max_version"] if row and row["max_version"] is not None else 0
            return int(max_version) + 1

    def save_artifact(
        self, session_id: str, artifact_type: str, payload: dict[str, Any]
    ) -> int:
        version = self._next_version(session_id, artifact_type)
        artifact_id = f"{session_id}:{artifact_type}:{version}"
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO artifacts (artifact_id, session_id, type, version, payload, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    artifact_id,
                    session_id,
                    artifact_type,
                    version,
                    json.dumps(payload),
                    datetime.utcnow().isoformat(),
                ),
            )
        return version

    def get_latest_artifact(
        self, session_id: str, artifact_type: str
    ) -> Optional[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT payload, version, created_at
                FROM artifacts
                WHERE session_id = ? AND type = ?
                ORDER BY version DESC
                LIMIT 1
                """,
                (session_id, artifact_type),
            ).fetchone()
            if not row:
                return None
            payload = json.loads(row["payload"])
            payload["_version"] = row["version"]
            payload["_created_at"] = row["created_at"]
            return payload

    def save_prompt(self, session_id: str, content: str, notes: Optional[str] = None) -> int:
        payload = {"content": content, "notes": notes or ""}
        return self.save_artifact(session_id, "prompt", payload)

    def save_samples(self, session_id: str, samples: list[dict[str, Any]]) -> int:
        payload = {"samples": samples}
        return self.save_artifact(session_id, "samples", payload)

    def save_eval_criteria(self, session_id: str, criteria: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO eval_criteria (session_id, payload, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET payload = excluded.payload, updated_at = excluded.updated_at
                """,
                (session_id, json.dumps(criteria), datetime.utcnow().isoformat()),
            )

    def get_eval_criteria(self, session_id: str) -> Optional[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM eval_criteria WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if not row:
                return None
            return json.loads(row["payload"])

    def save_run(
        self,
        session_id: str,
        run_id: str,
        prompt_version: int,
        sample_version: int,
        model: str,
        outputs: list[dict[str, Any]],
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO runs (run_id, session_id, prompt_version, sample_version, model, outputs, evaluated, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    run_id,
                    session_id,
                    prompt_version,
                    sample_version,
                    model,
                    json.dumps(outputs),
                    datetime.utcnow().isoformat(),
                ),
            )

    def get_latest_run(self, session_id: str) -> Optional[RunRecord]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT run_id, prompt_version, sample_version, model, outputs, evaluated, created_at
                FROM runs
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
            if not row:
                return None
            return RunRecord(
                run_id=row["run_id"],
                prompt_version=row["prompt_version"],
                sample_version=row["sample_version"],
                model=row["model"],
                outputs=json.loads(row["outputs"]),
                evaluated=bool(row["evaluated"]),
                created_at=row["created_at"],
            )

    def get_pending_runs(self, session_id: str) -> list[RunRecord]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT run_id, prompt_version, sample_version, model, outputs, evaluated, created_at
                FROM runs
                WHERE session_id = ? AND evaluated = 0
                ORDER BY created_at ASC
                """,
                (session_id,),
            ).fetchall()
            return [
                RunRecord(
                    run_id=row["run_id"],
                    prompt_version=row["prompt_version"],
                    sample_version=row["sample_version"],
                    model=row["model"],
                    outputs=json.loads(row["outputs"]),
                    evaluated=bool(row["evaluated"]),
                    created_at=row["created_at"],
                )
                for row in rows
            ]

    def mark_run_evaluated(self, run_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("UPDATE runs SET evaluated = 1 WHERE run_id = ?", (run_id,))

    def save_eval_result(self, session_id: str, run_id: str, result: dict[str, Any]) -> None:
        eval_id = f"{session_id}:{run_id}:{datetime.utcnow().timestamp()}"
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO eval_results (eval_id, session_id, run_id, payload, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (eval_id, session_id, run_id, json.dumps(result), datetime.utcnow().isoformat()),
            )

    def get_latest_eval_result(self, session_id: str) -> Optional[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT payload FROM eval_results
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
            if not row:
                return None
            return json.loads(row["payload"])

    def get_summary(self, session_id: str) -> dict[str, Any]:
        prompt = self.get_latest_artifact(session_id, "prompt")
        samples = self.get_latest_artifact(session_id, "samples")
        criteria = self.get_eval_criteria(session_id)
        latest_run = self.get_latest_run(session_id)
        latest_eval = self.get_latest_eval_result(session_id)

        return {
            "prompt": prompt,
            "samples_count": len(samples["samples"]) if samples and "samples" in samples else 0,
            "eval_criteria_set": bool(criteria),
            "latest_run": latest_run.__dict__ if latest_run else None,
            "latest_eval": latest_eval,
        }

    def save_session_evaluation(
        self,
        session_id: str,
        log_file: str,
        evaluation: dict[str, Any],
    ) -> str:
        eval_id = f"{session_id}:{datetime.utcnow().timestamp()}"
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO session_evaluations (eval_id, session_id, log_file, payload, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (eval_id, session_id, log_file, json.dumps(evaluation), datetime.utcnow().isoformat()),
            )
        return eval_id

    def get_latest_session_evaluation(self, session_id: str) -> Optional[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT payload FROM session_evaluations
                WHERE session_id = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
            if not row:
                return None
            return json.loads(row["payload"])
