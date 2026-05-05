import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List

from .exceptions import AuditError


@dataclass
class AuditEvent:
    event_id: str
    run_id: str
    timestamp: str
    stage: str
    action: str
    status: str
    detail: str


class AuditLogger:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id  TEXT PRIMARY KEY,
                    run_id    TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    stage     TEXT NOT NULL,
                    action    TEXT NOT NULL,
                    status    TEXT NOT NULL,
                    detail    TEXT
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    def log(
        self,
        run_id: str,
        stage: str,
        action: str,
        status: str,
        detail: str = "",
    ) -> AuditEvent:
        event = AuditEvent(
            event_id=str(uuid.uuid4()),
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            stage=stage,
            action=action,
            status=status,
            detail=detail,
        )
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                """
                INSERT INTO audit_events
                (event_id, run_id, timestamp, stage, action, status, detail)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.run_id,
                    event.timestamp,
                    event.stage,
                    event.action,
                    event.status,
                    event.detail,
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return event

    def get_events(self, run_id: str) -> List[AuditEvent]:
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute(
                "SELECT event_id, run_id, timestamp, stage, action, status, detail "
                "FROM audit_events WHERE run_id = ? ORDER BY timestamp",
                (run_id,),
            )
            rows = cursor.fetchall()
        finally:
            conn.close()
        return [
            AuditEvent(
                event_id=r[0],
                run_id=r[1],
                timestamp=r[2],
                stage=r[3],
                action=r[4],
                status=r[5],
                detail=r[6],
            )
            for r in rows
        ]

    def event_count(self, run_id: str) -> int:
        conn = sqlite3.connect(self.db_path)
        try:
            cur = conn.execute(
                "SELECT COUNT(*) FROM audit_events WHERE run_id = ?",
                (run_id,),
            )
            return int(cur.fetchone()[0])
        finally:
            conn.close()
