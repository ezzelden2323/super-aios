"""SQLite-based persistent settings store."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = str(Path.home() / ".super_aios" / "settings.db")


class SettingEntry(BaseModel):
    """A single setting entry."""

    key: str
    value: Any
    category: str = "general"
    updated_at: str = ""


class AgentState(BaseModel):
    """Persisted state of an agent."""

    agent_id: str
    agent_name: str
    status: str
    config_json: str = "{}"
    last_active: str = ""


class TaskRecord(BaseModel):
    """Record of a completed task."""

    task_id: str
    agent_id: str
    task_name: str
    status: str
    payload_json: str = "{}"
    result_json: str = "{}"
    error: Optional[str] = None
    created_at: str = ""
    completed_at: Optional[str] = None


class SettingsStore:
    """SQLite-backed store for application settings, agent state, and task history.

    Provides persistent storage for:
    - Key-value settings organized by category
    - Agent state snapshots
    - Task execution history
    """

    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        self._db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None

    def initialize(self) -> None:
        """Create the database and tables if they don't exist."""
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row
        self._create_tables()
        logger.info("SettingsStore initialized at %s", self._db_path)

    def _create_tables(self) -> None:
        """Create database tables."""
        assert self._conn is not None
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'general',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_states (
                agent_id TEXT PRIMARY KEY,
                agent_name TEXT NOT NULL,
                status TEXT NOT NULL,
                config_json TEXT NOT NULL DEFAULT '{}',
                last_active TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS task_history (
                task_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                task_name TEXT NOT NULL,
                status TEXT NOT NULL,
                payload_json TEXT NOT NULL DEFAULT '{}',
                result_json TEXT NOT NULL DEFAULT '{}',
                error TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_settings_category ON settings(category);
            CREATE INDEX IF NOT EXISTS idx_tasks_agent ON task_history(agent_id);
            CREATE INDEX IF NOT EXISTS idx_tasks_status ON task_history(status);
            """
        )

    @property
    def conn(self) -> sqlite3.Connection:
        """Return the active database connection, initializing if needed."""
        if self._conn is None:
            self.initialize()
        assert self._conn is not None
        return self._conn

    # --- Settings ---

    def set(self, key: str, value: Any, category: str = "general") -> None:
        """Set a configuration value.

        Args:
            key: Setting key.
            value: Setting value (serialized as JSON).
            category: Optional category for grouping.
        """
        now = datetime.utcnow().isoformat()
        serialized = json.dumps(value)
        self.conn.execute(
            """INSERT INTO settings (key, value, category, updated_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(key) DO UPDATE SET value=?, category=?, updated_at=?""",
            (key, serialized, category, now, serialized, category, now),
        )
        self.conn.commit()

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value.

        Args:
            key: Setting key.
            default: Default value if key not found.

        Returns:
            The stored value, or default.
        """
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key = ?", (key,)
        ).fetchone()
        if row is None:
            return default
        return json.loads(row["value"])

    def get_category(self, category: str) -> dict[str, Any]:
        """Get all settings in a category.

        Args:
            category: The category name.

        Returns:
            Dictionary of key-value pairs.
        """
        rows = self.conn.execute(
            "SELECT key, value FROM settings WHERE category = ?", (category,)
        ).fetchall()
        return {row["key"]: json.loads(row["value"]) for row in rows}

    def delete_setting(self, key: str) -> bool:
        """Delete a setting by key.

        Returns:
            True if deleted, False if not found.
        """
        cursor = self.conn.execute("DELETE FROM settings WHERE key = ?", (key,))
        self.conn.commit()
        return cursor.rowcount > 0

    def list_settings(self) -> list[SettingEntry]:
        """List all settings."""
        rows = self.conn.execute(
            "SELECT key, value, category, updated_at FROM settings ORDER BY category, key"
        ).fetchall()
        return [
            SettingEntry(
                key=row["key"],
                value=json.loads(row["value"]),
                category=row["category"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    # --- Agent State ---

    def save_agent_state(
        self,
        agent_id: str,
        agent_name: str,
        status: str,
        config: Optional[dict[str, Any]] = None,
    ) -> None:
        """Persist an agent's state."""
        now = datetime.utcnow().isoformat()
        config_json = json.dumps(config or {})
        self.conn.execute(
            """INSERT INTO agent_states (agent_id, agent_name, status, config_json, last_active)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(agent_id) DO UPDATE SET
                 status=?, config_json=?, last_active=?""",
            (agent_id, agent_name, status, config_json, now, status, config_json, now),
        )
        self.conn.commit()

    def get_agent_state(self, agent_id: str) -> Optional[AgentState]:
        """Load an agent's persisted state."""
        row = self.conn.execute(
            "SELECT * FROM agent_states WHERE agent_id = ?", (agent_id,)
        ).fetchone()
        if row is None:
            return None
        return AgentState(
            agent_id=row["agent_id"],
            agent_name=row["agent_name"],
            status=row["status"],
            config_json=row["config_json"],
            last_active=row["last_active"],
        )

    def list_agent_states(self) -> list[AgentState]:
        """List all persisted agent states."""
        rows = self.conn.execute(
            "SELECT * FROM agent_states ORDER BY last_active DESC"
        ).fetchall()
        return [
            AgentState(
                agent_id=row["agent_id"],
                agent_name=row["agent_name"],
                status=row["status"],
                config_json=row["config_json"],
                last_active=row["last_active"],
            )
            for row in rows
        ]

    # --- Task History ---

    def record_task(self, record: TaskRecord) -> None:
        """Save a task execution record."""
        self.conn.execute(
            """INSERT INTO task_history
               (task_id, agent_id, task_name, status, payload_json,
                result_json, error, created_at, completed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(task_id) DO UPDATE SET
                 status=?, result_json=?, error=?, completed_at=?""",
            (
                record.task_id,
                record.agent_id,
                record.task_name,
                record.status,
                record.payload_json,
                record.result_json,
                record.error,
                record.created_at,
                record.completed_at,
                record.status,
                record.result_json,
                record.error,
                record.completed_at,
            ),
        )
        self.conn.commit()

    def get_task_history(
        self,
        agent_id: Optional[str] = None,
        limit: int = 50,
    ) -> list[TaskRecord]:
        """Retrieve task history, optionally filtered by agent."""
        if agent_id:
            rows = self.conn.execute(
                "SELECT * FROM task_history WHERE agent_id = ? "
                "ORDER BY created_at DESC LIMIT ?",
                (agent_id, limit),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM task_history ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()

        return [
            TaskRecord(
                task_id=row["task_id"],
                agent_id=row["agent_id"],
                task_name=row["task_name"],
                status=row["status"],
                payload_json=row["payload_json"],
                result_json=row["result_json"],
                error=row["error"],
                created_at=row["created_at"],
                completed_at=row["completed_at"],
            )
            for row in rows
        ]

    def close(self) -> None:
        """Close the database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None
