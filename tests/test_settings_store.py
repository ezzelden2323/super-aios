"""Tests for the SQLite settings store."""

import tempfile

from super_aios.db.settings_store import SettingsStore, TaskRecord


def _make_store() -> SettingsStore:
    """Create a SettingsStore with a temporary database."""
    tmp = tempfile.mkdtemp()
    store = SettingsStore(db_path=tmp + "/test.db")
    store.initialize()
    return store


def test_set_and_get() -> None:
    store = _make_store()
    store.set("name", "Silvia")
    assert store.get("name") == "Silvia"


def test_get_default() -> None:
    store = _make_store()
    assert store.get("missing", default="fallback") == "fallback"


def test_get_category() -> None:
    store = _make_store()
    store.set("model", "llama3", category="llm")
    store.set("temp", 0.7, category="llm")
    store.set("port", 5000, category="server")

    llm_settings = store.get_category("llm")
    assert llm_settings["model"] == "llama3"
    assert llm_settings["temp"] == 0.7
    assert "port" not in llm_settings


def test_delete() -> None:
    store = _make_store()
    store.set("to_delete", True)
    assert store.delete_setting("to_delete") is True
    assert store.get("to_delete") is None
    assert store.delete_setting("to_delete") is False


def test_list_settings() -> None:
    store = _make_store()
    store.set("a", 1)
    store.set("b", 2)
    entries = store.list_settings()
    assert len(entries) == 2


def test_agent_state() -> None:
    store = _make_store()
    store.save_agent_state("agent-1", "Silvia", "running", {"model": "llama3"})
    state = store.get_agent_state("agent-1")
    assert state is not None
    assert state.agent_name == "Silvia"
    assert state.status == "running"


def test_task_history() -> None:
    store = _make_store()
    record = TaskRecord(
        task_id="task-1",
        agent_id="agent-1",
        task_name="memory_store",
        status="completed",
        created_at="2024-01-01T00:00:00",
        completed_at="2024-01-01T00:00:01",
    )
    store.record_task(record)
    history = store.get_task_history()
    assert len(history) == 1
    assert history[0].task_name == "memory_store"
