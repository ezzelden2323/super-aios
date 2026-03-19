"""Tests for the Silvia core agent."""

import asyncio
import tempfile

from super_aios.config import MemoryConfig, SuperAIOSConfig
from super_aios.core.silvia import Silvia


def _make_silvia() -> Silvia:
    """Create a Silvia agent with temporary storage."""
    tmp = tempfile.mkdtemp()
    config = SuperAIOSConfig(
        data_dir=tmp,
        db_path=tmp + "/settings.db",
        memory=MemoryConfig(
            persist_directory=tmp + "/chromadb",
            collection_name="test_silvia",
        ),
    )
    return Silvia(config)


def test_silvia_info() -> None:
    silvia = _make_silvia()
    info = silvia.get_info()
    assert info.name == "Silvia"
    assert len(silvia.capabilities()) > 0


def test_silvia_memory_store_and_query() -> None:
    silvia = _make_silvia()
    asyncio.run(silvia.initialize())
    entry_id = silvia.memory.store("Silvia test entry")
    assert entry_id != ""
    assert silvia.memory.count() == 1


def test_silvia_system_snapshot() -> None:
    silvia = _make_silvia()
    snapshot = silvia.system.get_system_snapshot()
    assert snapshot.cpu.count_logical >= 1


def test_silvia_capabilities_list() -> None:
    silvia = _make_silvia()
    caps = silvia.capabilities()
    cap_names = [c.name for c in caps]
    assert "memory_store" in cap_names
    assert "memory_query" in cap_names
    assert "vision_describe" in cap_names
    assert "system_snapshot" in cap_names
    assert "system_processes" in cap_names
    assert "llm_chat" in cap_names
    assert "speech_transcribe" in cap_names


def test_silvia_db_settings() -> None:
    silvia = _make_silvia()
    asyncio.run(silvia.initialize())
    silvia.db.set("test_key", "test_value")
    assert silvia.db.get("test_key") == "test_value"
    assert silvia.db.delete_setting("test_key") is True
    assert silvia.db.get("test_key") is None
