"""Tests for the Semantic Memory module."""

import tempfile

from super_aios.config import MemoryConfig
from super_aios.memory.semantic import SemanticMemory


def _make_memory() -> SemanticMemory:
    """Create a SemanticMemory with a temporary directory."""
    tmp = tempfile.mkdtemp()
    config = MemoryConfig(
        persist_directory=tmp,
        collection_name="test_collection",
    )
    mem = SemanticMemory(config)
    mem.initialize()
    return mem


def test_store_and_count() -> None:
    mem = _make_memory()
    assert mem.count() == 0
    mem.store("Hello world")
    assert mem.count() == 1


def test_store_with_id() -> None:
    mem = _make_memory()
    stored_id = mem.store("Test content", memory_id="my-id-1")
    assert stored_id == "my-id-1"


def test_get_by_id() -> None:
    mem = _make_memory()
    mem.store("Retrievable content", memory_id="get-test")
    entry = mem.get("get-test")
    assert entry is not None
    assert entry.content == "Retrievable content"


def test_get_missing() -> None:
    mem = _make_memory()
    entry = mem.get("nonexistent")
    assert entry is None


def test_delete() -> None:
    mem = _make_memory()
    mem.store("To delete", memory_id="del-1")
    assert mem.count() == 1
    deleted = mem.delete("del-1")
    assert deleted is True
    assert mem.count() == 0


def test_delete_missing() -> None:
    mem = _make_memory()
    deleted = mem.delete("nonexistent")
    assert deleted is False


def test_query_empty() -> None:
    mem = _make_memory()
    results = mem.query("anything")
    assert results == []


def test_query_returns_results() -> None:
    mem = _make_memory()
    mem.store("The quick brown fox jumps over the lazy dog")
    mem.store("Python is a programming language")
    results = mem.query("programming", n_results=2)
    assert len(results) > 0


def test_clear() -> None:
    mem = _make_memory()
    mem.store("Entry 1")
    mem.store("Entry 2")
    assert mem.count() == 2
    mem.clear()
    assert mem.count() == 0


def test_list_entries() -> None:
    mem = _make_memory()
    mem.store("A", memory_id="a")
    mem.store("B", memory_id="b")
    entries = mem.list_entries(limit=10)
    assert len(entries) == 2
