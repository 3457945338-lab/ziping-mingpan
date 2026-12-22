"""SQLite persistence for optional G8-01 accounts and report history."""

from __future__ import annotations

import base64
import json
import os
import sqlite3
import threading
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "g8-01-v1"
REPO_ROOT = Path(__file__).resolve().parents[2]


def _default_db_path() -> Path:
    configured = os.environ.get("G8_01_DB_PATH", "").strip()
    if configured:
        return Path(configured).expanduser()
    if os.name == "nt":
        return Path(r"E:\AI-PROJECT-HUB\codex-workspace\zhiming-data\g8-01\account-history.sqlite3")
    return Path.home() / ".local" / "share" / "zhiming" / "g8-01" / "account-history.sqlite3"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class StoreError(RuntimeError):
    pass


class HistoryLimitExceeded(StoreError):
    pass


class G801Store:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self.path = Path(db_path or _default_db_path()).expanduser().resolve()
        try:
            self.path.relative_to(REPO_ROOT.resolve())
        except ValueError:
            pass
        else:
            raise StoreError("G8-01 database path must be outside the Git repository")
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        self._lock = threading.RLock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            str(self.path),
            timeout=5,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA secure_delete = ON")
        connection.execute("PRAGMA trusted_schema = OFF")
        return connection

    def _initialize(self) -> None:
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("PRAGMA journal_mode = WAL")
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS meta (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS users (
                        id TEXT PRIMARY KEY,
                        login_key TEXT UNIQUE NOT NULL,
                        login_display TEXT NOT NULL,
                        password_hash TEXT NOT NULL,
                        privacy_version TEXT NOT NULL,
                        privacy_consent_at TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS history_records (
                        id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        kind TEXT NOT NULL CHECK (kind IN ('single', 'pair')),
                        title TEXT NOT NULL,
                        birth_payload_json TEXT NOT NULL,
                        method_payload_json TEXT NOT NULL,
                        report_summary_json TEXT NOT NULL,
                        note TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_history_user_updated
                    ON history_records(user_id, updated_at DESC, id DESC);

                    CREATE TABLE IF NOT EXISTS sessions (
                        id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        token_sha256 TEXT UNIQUE NOT NULL,
                        created_at TEXT NOT NULL,
                        last_seen_at TEXT NOT NULL,
                        expires_at TEXT NOT NULL,
                        revoked_at TEXT
                    );
                    CREATE INDEX IF NOT EXISTS idx_sessions_user
                    ON sessions(user_id);
                    CREATE INDEX IF NOT EXISTS idx_sessions_token
                    ON sessions(token_sha256);

                    CREATE TABLE IF NOT EXISTS auth_attempts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        client_key_hash TEXT NOT NULL,
                        account_key_hash TEXT NOT NULL,
                        event TEXT NOT NULL,
                        succeeded INTEGER NOT NULL,
                        attempted_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_auth_attempts_pair
                    ON auth_attempts(client_key_hash, account_key_hash, attempted_at);
                    CREATE INDEX IF NOT EXISTS idx_auth_attempts_account
                    ON auth_attempts(account_key_hash, attempted_at);
                    """
                )
                connection.execute(
                    "INSERT OR REPLACE INTO meta(key, value) VALUES('schema_version', ?)",
                    (SCHEMA_VERSION,),
                )
            finally:
                connection.close()
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass

    @staticmethod
    def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
        return dict(row) if row is not None else None

    def create_user(
        self,
        *,
        login_key: str,
        login_display: str,
        password_hash: str,
        privacy_version: str,
        privacy_consent_at: str | None = None,
    ) -> dict[str, Any]:
        now = privacy_consent_at or _utc_now()
        user_id = str(uuid.uuid4())
        with self._lock:
            connection = self._connect()
            try:
                connection.execute(
                    """
                    INSERT INTO users(
                        id, login_key, login_display, password_hash,
                        privacy_version, privacy_consent_at, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        login_key,
                        login_display,
                        password_hash,
                        privacy_version,
                        now,
                        now,
                        now,
                    ),
                )
            finally:
                connection.close()
        user = self.get_user_by_id(user_id)
        if user is None:
            raise StoreError("user insert failed")
        return user

    def get_user_by_login(self, login_key: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE login_key = ?",
                (login_key,),
            ).fetchone()
        return self._row(row)

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        return self._row(row)

    def count_history(self, user_id: str) -> int:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS n FROM history_records WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        return int(row["n"])

    def create_history(
        self,
        *,
        user_id: str,
        kind: str,
        title: str,
        birth_payload: dict[str, Any],
        method_payload: dict[str, Any],
        report_summary: dict[str, Any],
        note: str,
        max_records: int = 200,
    ) -> dict[str, Any]:
        now = _utc_now()
        record_id = str(uuid.uuid4())
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                count = connection.execute(
                    "SELECT COUNT(*) AS n FROM history_records WHERE user_id = ?",
                    (user_id,),
                ).fetchone()["n"]
                if int(count) >= max_records:
                    connection.rollback()
                    raise HistoryLimitExceeded("history limit reached")
                connection.execute(
                    """
                    INSERT INTO history_records(
                        id, user_id, kind, title, birth_payload_json,
                        method_payload_json, report_summary_json, note,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record_id,
                        user_id,
                        kind,
                        title,
                        json.dumps(birth_payload, ensure_ascii=False, sort_keys=True),
                        json.dumps(method_payload, ensure_ascii=False, sort_keys=True),
                        json.dumps(report_summary, ensure_ascii=False, sort_keys=True),
                        note,
                        now,
                        now,
                    ),
                )
                connection.commit()
            except Exception:
                if connection.in_transaction:
                    connection.rollback()
                raise
            finally:
                connection.close()
        record = self.get_history(user_id, record_id)
        if record is None:
            raise StoreError("history insert failed")
        return record

    def _decode_history(self, row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["birth_payload"] = json.loads(item.pop("birth_payload_json"))
        item["method_payload"] = json.loads(item.pop("method_payload_json"))
        item["report_summary"] = json.loads(item.pop("report_summary_json"))
        return item

    def list_history(
        self,
        user_id: str,
        *,
        limit: int = 20,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        limit = max(1, min(int(limit), 50))
        params: list[Any] = [user_id]
        where = "user_id = ?"
        if cursor:
            try:
                decoded = json.loads(
                    base64.urlsafe_b64decode(cursor.encode("ascii")).decode("utf-8")
                )
                cursor_updated = str(decoded["updated_at"])
                cursor_id = str(decoded["id"])
            except Exception as exc:
                raise StoreError("invalid cursor") from exc
            where += " AND (updated_at < ? OR (updated_at = ? AND id < ?))"
            params.extend([cursor_updated, cursor_updated, cursor_id])
        params.append(limit + 1)
        with closing(self._connect()) as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM history_records
                WHERE {where}
                ORDER BY updated_at DESC, id DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
        has_more = len(rows) > limit
        rows = rows[:limit]
        items = [self._decode_history(row) for row in rows]
        next_cursor = None
        if has_more and items:
            next_cursor = base64.urlsafe_b64encode(
                json.dumps(
                    {
                        "updated_at": items[-1]["updated_at"],
                        "id": items[-1]["id"],
                    },
                    separators=(",", ":"),
                ).encode("utf-8")
            ).decode("ascii")
        return {"items": items, "next_cursor": next_cursor}

    def get_history(self, user_id: str, record_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT * FROM history_records
                WHERE id = ? AND user_id = ?
                """,
                (record_id, user_id),
            ).fetchone()
        return self._decode_history(row) if row is not None else None

    def update_history(
        self,
        user_id: str,
        record_id: str,
        *,
        title: str | None = None,
        note: str | None = None,
    ) -> dict[str, Any] | None:
        fields: list[str] = []
        values: list[Any] = []
        if title is not None:
            fields.append("title = ?")
            values.append(title)
        if note is not None:
            fields.append("note = ?")
            values.append(note)
        if not fields:
            return self.get_history(user_id, record_id)
        fields.append("updated_at = ?")
        values.append(_utc_now())
        values.extend([record_id, user_id])
        with closing(self._connect()) as connection:
            cursor = connection.execute(
                f"""
                UPDATE history_records
                SET {", ".join(fields)}
                WHERE id = ? AND user_id = ?
                """,
                values,
            )
            if cursor.rowcount != 1:
                return None
        return self.get_history(user_id, record_id)

    def delete_history(self, user_id: str, record_id: str) -> bool:
        with closing(self._connect()) as connection:
            cursor = connection.execute(
                "DELETE FROM history_records WHERE id = ? AND user_id = ?",
                (record_id, user_id),
            )
        return cursor.rowcount == 1

    def clear_history(self, user_id: str) -> int:
        with closing(self._connect()) as connection:
            cursor = connection.execute(
                "DELETE FROM history_records WHERE user_id = ?",
                (user_id,),
            )
        return int(cursor.rowcount)

    def create_session(
        self,
        *,
        user_id: str,
        token_sha256: str,
        expires_at: str,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        now = created_at or _utc_now()
        session_id = str(uuid.uuid4())
        with closing(self._connect()) as connection:
            connection.execute(
                """
                INSERT INTO sessions(
                    id, user_id, token_sha256, created_at,
                    last_seen_at, expires_at, revoked_at
                ) VALUES (?, ?, ?, ?, ?, ?, NULL)
                """,
                (session_id, user_id, token_sha256, now, now, expires_at),
            )
            row = connection.execute(
                "SELECT * FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
        return dict(row)

    def get_session(self, token_sha256: str) -> dict[str, Any] | None:
        with closing(self._connect()) as connection:
            row = connection.execute(
                """
                SELECT * FROM sessions
                WHERE token_sha256 = ? AND revoked_at IS NULL AND expires_at > ?
                """,
                (token_sha256, _utc_now()),
            ).fetchone()
        return self._row(row)

    def touch_session(self, session_id: str, *, last_seen_at: str | None = None) -> None:
        with closing(self._connect()) as connection:
            connection.execute(
                "UPDATE sessions SET last_seen_at = ? WHERE id = ?",
                (last_seen_at or _utc_now(), session_id),
            )

    def revoke_session(self, session_id: str) -> bool:
        with closing(self._connect()) as connection:
            cursor = connection.execute(
                """
                UPDATE sessions SET revoked_at = ?
                WHERE id = ? AND revoked_at IS NULL
                """,
                (_utc_now(), session_id),
            )
        return cursor.rowcount == 1

    def revoke_all_sessions(self, user_id: str) -> int:
        with closing(self._connect()) as connection:
            cursor = connection.execute(
                """
                UPDATE sessions SET revoked_at = ?
                WHERE user_id = ? AND revoked_at IS NULL
                """,
                (_utc_now(), user_id),
            )
        return int(cursor.rowcount)

    def record_attempt(
        self,
        *,
        client_key_hash: str,
        account_key_hash: str,
        event: str,
        succeeded: bool,
    ) -> None:
        with closing(self._connect()) as connection:
            connection.execute(
                """
                INSERT INTO auth_attempts(
                    client_key_hash, account_key_hash, event,
                    succeeded, attempted_at
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    client_key_hash,
                    account_key_hash,
                    event,
                    int(succeeded),
                    _utc_now(),
                ),
            )

    def failure_count(
        self,
        *,
        client_key_hash: str,
        account_key_hash: str,
        since: str,
        event: str | None = None,
    ) -> int:
        params: list[Any] = [client_key_hash, account_key_hash, since]
        event_clause = ""
        if event:
            event_clause = " AND event = ?"
            params.append(event)
        with closing(self._connect()) as connection:
            row = connection.execute(
                f"""
                SELECT COUNT(*) AS n FROM auth_attempts
                WHERE client_key_hash = ?
                  AND account_key_hash = ?
                  AND succeeded = 0
                  AND attempted_at >= ?
                  {event_clause}
                """,
                params,
            ).fetchone()
        return int(row["n"])

    def client_failure_count(
        self,
        client_key_hash: str,
        since: str,
        *,
        event: str | None = None,
    ) -> int:
        params: list[Any] = [client_key_hash, since]
        event_clause = ""
        if event:
            event_clause = " AND event = ?"
            params.append(event)
        with closing(self._connect()) as connection:
            row = connection.execute(
                f"""
                SELECT COUNT(*) AS n FROM auth_attempts
                WHERE client_key_hash = ? AND succeeded = 0 AND attempted_at >= ?
                  {event_clause}
                """,
                params,
            ).fetchone()
        return int(row["n"])

    def prune_attempts(self, before: str) -> int:
        with closing(self._connect()) as connection:
            cursor = connection.execute(
                "DELETE FROM auth_attempts WHERE attempted_at < ?",
                (before,),
            )
        return int(cursor.rowcount)

    def account_counts(self, user_id: str, account_key_hash: str) -> dict[str, int]:
        with closing(self._connect()) as connection:
            users = connection.execute(
                "SELECT COUNT(*) AS n FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()["n"]
            history = connection.execute(
                "SELECT COUNT(*) AS n FROM history_records WHERE user_id = ?",
                (user_id,),
            ).fetchone()["n"]
            sessions = connection.execute(
                "SELECT COUNT(*) AS n FROM sessions WHERE user_id = ?",
                (user_id,),
            ).fetchone()["n"]
            attempts = connection.execute(
                "SELECT COUNT(*) AS n FROM auth_attempts WHERE account_key_hash = ?",
                (account_key_hash,),
            ).fetchone()["n"]
        return {
            "users": int(users),
            "history_records": int(history),
            "sessions": int(sessions),
            "auth_attempts": int(attempts),
        }

    def delete_account(self, user_id: str, account_key_hash: str) -> dict[str, int]:
        before = self.account_counts(user_id, account_key_hash)
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    "DELETE FROM auth_attempts WHERE account_key_hash = ?",
                    (account_key_hash,),
                )
                connection.execute("DELETE FROM users WHERE id = ?", (user_id,))
                connection.commit()
            except Exception:
                if connection.in_transaction:
                    connection.rollback()
                raise
            finally:
                connection.close()

            maintenance = self._connect()
            try:
                maintenance.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                maintenance.execute("VACUUM")
            finally:
                maintenance.close()
        after = self.account_counts(user_id, account_key_hash)
        return {
            "before": before,
            "after": after,
        }
