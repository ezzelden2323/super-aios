"""Tests for the Orchestrator."""

import asyncio
import tempfile

from super_aios.agents.base import AgentStatus
from super_aios.config import MemoryConfig, SuperAIOSConfig
from super_aios.core.orchestrator import Orchestrator
from super_aios.core.silvia import Silvia


def _make_silvia() -> Silvia:
    tmp = tempfile.mkdtemp()
    config = SuperAIOSConfig(
        data_dir=tmp,
        db_path=tmp + "/settings.db",
        memory=MemoryConfig(
            persist_directory=tmp + "/chromadb",
            collection_name="test_orch",
        ),
    )
    return Silvia(config)


def test_register_agent() -> None:
    orch = Orchestrator()
    silvia = _make_silvia()
    agent_id = orch.register_agent(silvia)
    assert agent_id == silvia.id
    assert len(orch.list_agents()) == 1


def test_unregister_agent() -> None:
    orch = Orchestrator()
    silvia = _make_silvia()
    orch.register_agent(silvia)
    assert orch.unregister_agent(silvia.id) is True
    assert len(orch.list_agents()) == 0


def test_find_by_capability() -> None:
    orch = Orchestrator()
    silvia = _make_silvia()
    orch.register_agent(silvia)
    found = orch.find_agent_by_capability("memory_store")
    assert found is not None
    assert found.id == silvia.id


def test_find_missing_capability() -> None:
    orch = Orchestrator()
    silvia = _make_silvia()
    orch.register_agent(silvia)
    found = orch.find_agent_by_capability("nonexistent_capability")
    assert found is None


def test_start_stop_agent() -> None:
    orch = Orchestrator()
    silvia = _make_silvia()
    orch.register_agent(silvia)

    async def _run() -> None:
        started = await orch.start_agent(silvia.id)
        assert started is True
        # Yield to let the agent's run() coroutine set status
        await asyncio.sleep(0.5)
        assert silvia.status == AgentStatus.RUNNING
        stopped = await orch.stop_agent(silvia.id)
        assert stopped is True

    asyncio.run(_run())
