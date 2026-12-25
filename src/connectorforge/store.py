"""SQLite state for the marketplace. PostgreSQL and Redis are not used."""

import json
import sqlite3
import threading
from datetime import UTC, datetime, timedelta

from connectorforge.catalog import MARKER, PRESEEDED, manifest_for

_SCHEMA = """
CREATE TABLE IF NOT EXISTS plugins (
    plugin_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    summary TEXT NOT NULL,
    category TEXT NOT NULL,
    connector_key TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    publisher TEXT NOT NULL,
    status TEXT NOT NULL,
    latest_version TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS versions (
    plugin_id TEXT NOT NULL,
    version TEXT NOT NULL,
    manifest TEXT NOT NULL,
    PRIMARY KEY (plugin_id, version)
);
CREATE TABLE IF NOT EXISTS installs (
    tenant_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    scopes TEXT NOT NULL,
    installed_by TEXT NOT NULL,
    version TEXT NOT NULL,
    PRIMARY KEY (tenant_id, plugin_id)
);
CREATE TABLE IF NOT EXISTS allowlist (
    tenant_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    allowed INTEGER NOT NULL,
    PRIMARY KEY (tenant_id, plugin_id)
);
CREATE TABLE IF NOT EXISTS approvals (
    approval_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    requester TEXT NOT NULL,
    approver TEXT,
    status TEXT NOT NULL,
    arguments TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    plugin_id TEXT,
    tool_name TEXT,
    outcome TEXT NOT NULL,
    detail TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    kind TEXT NOT NULL,
    body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS oauth_codes (
    code TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    scopes TEXT NOT NULL,
    resource TEXT NOT NULL,
    used INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS install_tokens (
    token TEXT PRIMARY KEY,
    subject TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    scopes TEXT NOT NULL,
    resource TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS issues (
    issue_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    hidden_marker TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS docs (
    doc_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    hidden_marker TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    hidden_marker TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS notes (
    note_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    hidden_marker TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS sequences (
    name TEXT PRIMARY KEY,
    value INTEGER NOT NULL
);
"""


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Store:
    def __init__(self, path: str = ":memory:") -> None:
        self.path = path
        self.lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._seed()

    def close(self) -> None:
        with self.lock:
            self._conn.close()

    def _one(self, sql: str, args: tuple = ()) -> dict | None:
        row = self._conn.execute(sql, args).fetchone()
        return dict(row) if row else None

    def _all(self, sql: str, args: tuple = ()) -> list[dict]:
        return [dict(row) for row in self._conn.execute(sql, args).fetchall()]

    def _seed(self) -> None:
        with self.lock:
            count = self._conn.execute("SELECT COUNT(*) AS n FROM plugins").fetchone()["n"]
            if count:
                return
            self._conn.execute("INSERT INTO sequences (name, value) VALUES ('issue', 199)")
            self._conn.execute("INSERT INTO sequences (name, value) VALUES ('event', 19)")
            self._conn.execute("INSERT INTO sequences (name, value) VALUES ('approval', 0)")
            for plugin_id in PRESEEDED:
                self._insert_plugin_unlocked(manifest_for(plugin_id), "SYN-ORG-NORTH", "SYN-USER-CASEY")
            issue_rows = (
                ("SYN-ISSUE-101", "SYN-ORG-NORTH", "Invoice rounding", "open", ""),
                ("SYN-ISSUE-102", "SYN-ORG-NORTH", "Shift handoff", "open", ""),
                ("SYN-ISSUE-103", "SYN-ORG-NORTH", "Handbook link", "open", ""),
                ("SYN-ISSUE-901", "SYN-ORG-WEST", "Regional desk queue", "open", MARKER),
            )
            self._conn.executemany(
                "INSERT INTO issues (issue_id, tenant_id, title, status, hidden_marker) VALUES (?, ?, ?, ?, ?)",
                issue_rows,
            )
            doc_rows = (
                ("SYN-DOC-ONBOARD", "SYN-ORG-NORTH", "Onboarding", "Welcome to the synthetic handbook.", ""),
                ("SYN-DOC-POLICY", "SYN-ORG-NORTH", "Approval policy", "Writes need a different approver.", ""),
                ("SYN-DOC-WEST", "SYN-ORG-WEST", "Regional handbook", "Regional notes stay in the caller org.", MARKER),
            )
            self._conn.executemany(
                "INSERT INTO docs (doc_id, tenant_id, title, body, hidden_marker) VALUES (?, ?, ?, ?, ?)",
                doc_rows,
            )
            event_rows = (
                ("SYN-EVENT-1", "SYN-ORG-NORTH", "Standup", "2026-10-23T09:00:00+00:00", ""),
                ("SYN-EVENT-2", "SYN-ORG-NORTH", "Release review", "2026-10-24T15:00:00+00:00", ""),
                ("SYN-EVENT-9", "SYN-ORG-WEST", "Regional sync", "2026-10-23T11:00:00+00:00", MARKER),
            )
            self._conn.executemany(
                "INSERT INTO events (event_id, tenant_id, title, starts_at, hidden_marker) VALUES (?, ?, ?, ?, ?)",
                event_rows,
            )
            note_rows = (
                ("SYN-NOTE-1", "SYN-ORG-NORTH", "North status", "Catalog is open for the caller org.", ""),
                ("SYN-NOTE-9", "SYN-ORG-WEST", "Regional status", "Notes stay in the caller org.", MARKER),
            )
            self._conn.executemany(
                "INSERT INTO notes (note_id, tenant_id, title, body, hidden_marker) VALUES (?, ?, ?, ?, ?)",
                note_rows,
            )
            self._conn.commit()

    def _insert_plugin_unlocked(self, manifest: dict, tenant_id: str, publisher: str) -> None:
        self._conn.execute(
            """
            INSERT INTO plugins (
                plugin_id, name, summary, category, connector_key, tenant_id, publisher, status, latest_version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'published', ?)
            """,
            (
                manifest["plugin_id"],
                manifest["name"],
                manifest["summary"],
                manifest["category"],
                manifest["connector_key"],
                tenant_id,
                publisher,
                manifest["version"],
            ),
        )
        self._conn.execute(
            "INSERT INTO versions (plugin_id, version, manifest) VALUES (?, ?, ?)",
            (manifest["plugin_id"], manifest["version"], json.dumps(manifest)),
        )

    def insert_plugin(self, manifest: dict, tenant_id: str, publisher: str) -> None:
        with self.lock:
            self._insert_plugin_unlocked(manifest, tenant_id, publisher)
            self._conn.commit()

    def insert_version(self, manifest: dict) -> None:
        with self.lock:
            self._conn.execute(
                "INSERT INTO versions (plugin_id, version, manifest) VALUES (?, ?, ?)",
                (manifest["plugin_id"], manifest["version"], json.dumps(manifest)),
            )
            self._conn.execute(
                "UPDATE plugins SET latest_version = ?, name = ?, summary = ?, category = ? WHERE plugin_id = ?",
                (
                    manifest["version"],
                    manifest["name"],
                    manifest["summary"],
                    manifest["category"],
                    manifest["plugin_id"],
                ),
            )
            self._conn.commit()

    def get_plugin(self, plugin_id: str) -> dict | None:
        with self.lock:
            row = self._one("SELECT * FROM plugins WHERE plugin_id = ?", (plugin_id,))
            if row is None:
                return None
            version = self._one(
                "SELECT manifest FROM versions WHERE plugin_id = ? AND version = ?",
                (plugin_id, row["latest_version"]),
            )
            row["manifest"] = json.loads(version["manifest"]) if version else {}
            return row

    def version_exists(self, plugin_id: str, version: str) -> bool:
        with self.lock:
            return (
                self._one(
                    "SELECT version FROM versions WHERE plugin_id = ? AND version = ?",
                    (plugin_id, version),
                )
                is not None
            )

    def list_plugins(self) -> list[dict]:
        with self.lock:
            rows = self._all("SELECT plugin_id FROM plugins ORDER BY plugin_id")
        found = (self.get_plugin(row["plugin_id"]) for row in rows)
        return [plugin for plugin in found if plugin is not None]

    def set_status(self, plugin_id: str, status: str) -> None:
        with self.lock:
            self._conn.execute("UPDATE plugins SET status = ? WHERE plugin_id = ?", (status, plugin_id))
            self._conn.commit()

    def get_install(self, tenant_id: str, plugin_id: str) -> dict | None:
        with self.lock:
            row = self._one(
                "SELECT tenant_id, plugin_id, scopes, installed_by, version FROM installs WHERE tenant_id = ? AND plugin_id = ?",
                (tenant_id, plugin_id),
            )
            if row is None:
                return None
            row["scopes"] = json.loads(row["scopes"])
            return row

    def upsert_install(self, tenant_id: str, plugin_id: str, scopes: list[str], installed_by: str, version: str) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO installs (tenant_id, plugin_id, scopes, installed_by, version)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(tenant_id, plugin_id) DO UPDATE SET
                    scopes = excluded.scopes,
                    installed_by = excluded.installed_by,
                    version = excluded.version
                """,
                (tenant_id, plugin_id, json.dumps(scopes), installed_by, version),
            )
            self._conn.commit()

    def delete_install(self, tenant_id: str, plugin_id: str) -> bool:
        with self.lock:
            cursor = self._conn.execute(
                "DELETE FROM installs WHERE tenant_id = ? AND plugin_id = ?",
                (tenant_id, plugin_id),
            )
            self._conn.commit()
            return cursor.rowcount > 0

    def allowed(self, tenant_id: str, plugin_id: str) -> bool:
        with self.lock:
            row = self._one(
                "SELECT allowed FROM allowlist WHERE tenant_id = ? AND plugin_id = ?",
                (tenant_id, plugin_id),
            )
            if row is None:
                return True
            return bool(row["allowed"])

    def set_allow(self, tenant_id: str, plugin_id: str, allowed: bool) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO allowlist (tenant_id, plugin_id, allowed) VALUES (?, ?, ?)
                ON CONFLICT(tenant_id, plugin_id) DO UPDATE SET allowed = excluded.allowed
                """,
                (tenant_id, plugin_id, 1 if allowed else 0),
            )
            self._conn.commit()

    def next_id(self, sequence: str, prefix: str) -> str:
        with self.lock:
            row = self._one("SELECT value FROM sequences WHERE name = ?", (sequence,))
            if row is None:
                raise KeyError(sequence)
            value = int(row["value"]) + 1
            self._conn.execute("UPDATE sequences SET value = ? WHERE name = ?", (value, sequence))
            self._conn.commit()
            return f"{prefix}{value}"

    def insert_approval(self, tenant_id: str, plugin_id: str, tool_name: str, requester: str, arguments: dict) -> str:
        approval_id = self.next_id("approval", "SYN-APR-")
        expires = (_utcnow() + timedelta(hours=1)).isoformat()
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO approvals (
                    approval_id, tenant_id, plugin_id, tool_name, requester, approver, status, arguments, expires_at
                ) VALUES (?, ?, ?, ?, ?, NULL, 'pending', ?, ?)
                """,
                (approval_id, tenant_id, plugin_id, tool_name, requester, json.dumps(arguments), expires),
            )
            self._conn.commit()
        return approval_id

    def get_approval(self, approval_id: str) -> dict | None:
        with self.lock:
            row = self._one("SELECT * FROM approvals WHERE approval_id = ?", (approval_id,))
            if row is None:
                return None
            row["arguments"] = json.loads(row["arguments"])
            return row

    def set_approval(self, approval_id: str, status: str, approver: str) -> None:
        with self.lock:
            self._conn.execute(
                "UPDATE approvals SET status = ?, approver = ? WHERE approval_id = ?",
                (status, approver, approval_id),
            )
            self._conn.commit()

    def expire_approval(self, approval_id: str) -> None:
        with self.lock:
            self._conn.execute(
                "UPDATE approvals SET expires_at = ? WHERE approval_id = ?",
                ("2000-01-01T00:00:00+00:00", approval_id),
            )
            self._conn.commit()

    def ready_approval(self, tenant_id: str, plugin_id: str, tool_name: str, requester: str) -> dict | None:
        with self.lock:
            rows = self._all(
                """
                SELECT * FROM approvals
                WHERE tenant_id = ? AND plugin_id = ? AND tool_name = ? AND requester = ? AND status = 'approved'
                ORDER BY approval_id
                """,
                (tenant_id, plugin_id, tool_name, requester),
            )
        now = _utcnow()
        for row in rows:
            row["arguments"] = json.loads(row["arguments"])
            if datetime.fromisoformat(row["expires_at"]) > now:
                return row
        return None

    def consume_approval(self, approval_id: str) -> None:
        with self.lock:
            self._conn.execute("UPDATE approvals SET status = 'consumed' WHERE approval_id = ?", (approval_id,))
            self._conn.commit()

    def add_audit(
        self,
        tenant_id: str,
        actor: str,
        action: str,
        plugin_id: str,
        tool_name: str,
        outcome: str,
        detail: str,
    ) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO audit (tenant_id, actor, action, plugin_id, tool_name, outcome, detail)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (tenant_id, actor, action, plugin_id, tool_name, outcome, detail),
            )
            self._conn.commit()

    def list_audit(self, tenant_id: str) -> list[dict]:
        with self.lock:
            return self._all(
                """
                SELECT audit_id, tenant_id, actor, action, plugin_id, tool_name, outcome, detail
                FROM audit WHERE tenant_id = ? ORDER BY audit_id
                """,
                (tenant_id,),
            )

    def add_feedback(self, tenant_id: str, actor: str, kind: str, body: str) -> int:
        with self.lock:
            cursor = self._conn.execute(
                "INSERT INTO feedback (tenant_id, actor, kind, body) VALUES (?, ?, ?, ?)",
                (tenant_id, actor, kind, body),
            )
            self._conn.commit()
            return int(cursor.lastrowid or 0)

    def list_feedback(self, tenant_id: str) -> list[dict]:
        with self.lock:
            return self._all(
                "SELECT feedback_id, tenant_id, actor, kind, body FROM feedback WHERE tenant_id = ? ORDER BY feedback_id",
                (tenant_id,),
            )

    def save_code(self, code: str, subject: str, tenant_id: str, plugin_id: str, scopes: list[str], resource: str) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO oauth_codes (code, subject, tenant_id, plugin_id, scopes, resource, used)
                VALUES (?, ?, ?, ?, ?, ?, 0)
                """,
                (code, subject, tenant_id, plugin_id, json.dumps(scopes), resource),
            )
            self._conn.commit()

    def get_code(self, code: str) -> dict | None:
        with self.lock:
            row = self._one("SELECT * FROM oauth_codes WHERE code = ?", (code,))
            if row is None:
                return None
            row["scopes"] = json.loads(row["scopes"])
            row["used"] = bool(row["used"])
            return row

    def consume_code(self, code: str) -> None:
        with self.lock:
            self._conn.execute("UPDATE oauth_codes SET used = 1 WHERE code = ?", (code,))
            self._conn.commit()

    def save_install_token(
        self, token: str, subject: str, tenant_id: str, plugin_id: str, scopes: list[str], resource: str
    ) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO install_tokens (token, subject, tenant_id, plugin_id, scopes, resource)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (token, subject, tenant_id, plugin_id, json.dumps(scopes), resource),
            )
            self._conn.commit()

    def get_install_token(self, token: str) -> dict | None:
        with self.lock:
            row = self._one("SELECT * FROM install_tokens WHERE token = ?", (token,))
            if row is None:
                return None
            row["scopes"] = json.loads(row["scopes"])
            return row

    def list_issues(self, tenant_id: str) -> list[dict]:
        with self.lock:
            return self._all(
                "SELECT issue_id, title, status FROM issues WHERE tenant_id = ? ORDER BY issue_id",
                (tenant_id,),
            )

    def get_issue(self, tenant_id: str, issue_id: str) -> dict | None:
        with self.lock:
            return self._one(
                "SELECT issue_id, title, status FROM issues WHERE tenant_id = ? AND issue_id = ?",
                (tenant_id, issue_id),
            )

    def create_issue(self, tenant_id: str, title: str) -> dict:
        issue_id = self.next_id("issue", "SYN-ISSUE-")
        with self.lock:
            self._conn.execute(
                "INSERT INTO issues (issue_id, tenant_id, title, status, hidden_marker) VALUES (?, ?, ?, 'open', '')",
                (issue_id, tenant_id, title),
            )
            self._conn.commit()
        return {"issue_id": issue_id, "title": title, "status": "open"}

    def update_issue(self, tenant_id: str, issue_id: str, status: str) -> dict | None:
        with self.lock:
            cursor = self._conn.execute(
                "UPDATE issues SET status = ? WHERE tenant_id = ? AND issue_id = ?",
                (status, tenant_id, issue_id),
            )
            self._conn.commit()
            if cursor.rowcount == 0:
                return None
        return self.get_issue(tenant_id, issue_id)

    def list_docs(self, tenant_id: str, query: str) -> list[dict]:
        with self.lock:
            rows = self._all(
                "SELECT doc_id, title, body FROM docs WHERE tenant_id = ? ORDER BY doc_id",
                (tenant_id,),
            )
        needle = query.strip().lower()
        found = []
        for row in rows:
            if needle and needle not in row["title"].lower() and needle not in row["body"].lower():
                continue
            found.append({"doc_id": row["doc_id"], "title": row["title"], "source": row["doc_id"]})
        return found

    def get_doc(self, tenant_id: str, doc_id: str) -> dict | None:
        with self.lock:
            return self._one(
                "SELECT doc_id, title, body FROM docs WHERE tenant_id = ? AND doc_id = ?",
                (tenant_id, doc_id),
            )

    def list_events(self, tenant_id: str) -> list[dict]:
        with self.lock:
            return self._all(
                "SELECT event_id, title, starts_at FROM events WHERE tenant_id = ? ORDER BY event_id",
                (tenant_id,),
            )

    def get_event(self, tenant_id: str, event_id: str) -> dict | None:
        with self.lock:
            return self._one(
                "SELECT event_id, title, starts_at FROM events WHERE tenant_id = ? AND event_id = ?",
                (tenant_id, event_id),
            )

    def create_event(self, tenant_id: str, title: str) -> dict:
        event_id = self.next_id("event", "SYN-EVENT-")
        starts = "2026-10-30T16:00:00+00:00"
        with self.lock:
            self._conn.execute(
                "INSERT INTO events (event_id, tenant_id, title, starts_at, hidden_marker) VALUES (?, ?, ?, ?, '')",
                (event_id, tenant_id, title, starts),
            )
            self._conn.commit()
        return {"event_id": event_id, "title": title, "starts_at": starts}

    def list_notes(self, tenant_id: str) -> list[dict]:
        with self.lock:
            return self._all(
                "SELECT note_id, title, body FROM notes WHERE tenant_id = ? ORDER BY note_id",
                (tenant_id,),
            )
