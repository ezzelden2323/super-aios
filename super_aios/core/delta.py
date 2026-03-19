"""Delta - the core agent of Super AIOS.

Delta is the primary agent that combines semantic memory, vision,
and OS control into a unified intelligent assistant.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from super_aios.agents.base import AgentCapability, BaseAgent, Task
from super_aios.config import SuperAIOSConfig
from super_aios.memory.semantic import SemanticMemory
from super_aios.os_control.system import SystemController
from super_aios.vision.moondream import MoondreamVision

logger = logging.getLogger(__name__)


class Delta(BaseAgent):
    """Delta is the core agent of Super AIOS.

    It integrates:
    - Persistent Semantic Memory (ChromaDB) for long-term knowledge
    - Vision (Moondream) for visual understanding of screens and images
    - OS Control (psutil) for system monitoring and management

    Delta processes tasks by routing them to the appropriate subsystem
    and can combine results across modules for complex operations.
    """

    def __init__(self, config: Optional[SuperAIOSConfig] = None) -> None:
        super().__init__(
            name="Delta",
            description="Core AI agent with semantic memory, vision, and OS control",
        )
        self._config = config or SuperAIOSConfig()
        self._memory = SemanticMemory(self._config.memory)
        self._vision = MoondreamVision(self._config.vision)
        self._system = SystemController(self._config.os_control)

    @property
    def memory(self) -> SemanticMemory:
        """Access the semantic memory module."""
        return self._memory

    @property
    def vision(self) -> MoondreamVision:
        """Access the vision module."""
        return self._vision

    @property
    def system(self) -> SystemController:
        """Access the system controller module."""
        return self._system

    def capabilities(self) -> list[AgentCapability]:
        """Return Delta's capabilities."""
        return [
            AgentCapability(
                name="memory_store",
                description="Store information in persistent semantic memory",
                input_schema={"content": "string", "metadata": "object"},
                output_schema={"id": "string"},
            ),
            AgentCapability(
                name="memory_query",
                description="Search semantic memory by similarity",
                input_schema={"query": "string", "n_results": "integer"},
                output_schema={"results": "array"},
            ),
            AgentCapability(
                name="memory_delete",
                description="Delete an entry from semantic memory",
                input_schema={"id": "string"},
                output_schema={"deleted": "boolean"},
            ),
            AgentCapability(
                name="vision_describe",
                description="Describe the contents of an image",
                input_schema={"image_path": "string"},
                output_schema={"description": "string"},
            ),
            AgentCapability(
                name="vision_ask",
                description="Answer a question about an image",
                input_schema={"image_path": "string", "question": "string"},
                output_schema={"answer": "string"},
            ),
            AgentCapability(
                name="vision_analyze_screen",
                description="Analyze a screenshot for OS-level understanding",
                input_schema={"screenshot_path": "string"},
                output_schema={"description": "string", "answers": "object"},
            ),
            AgentCapability(
                name="system_snapshot",
                description="Get a complete system resource snapshot",
                input_schema={},
                output_schema={"snapshot": "object"},
            ),
            AgentCapability(
                name="system_processes",
                description="List running processes sorted by resource usage",
                input_schema={"sort_by": "string", "limit": "integer"},
                output_schema={"processes": "array"},
            ),
            AgentCapability(
                name="system_alerts",
                description="Check for system resource alerts",
                input_schema={},
                output_schema={"alerts": "array"},
            ),
            AgentCapability(
                name="system_kill",
                description="Terminate a process by PID",
                input_schema={"pid": "integer"},
                output_schema={"killed": "boolean"},
            ),
        ]

    async def initialize(self) -> None:
        """Initialize Delta and all subsystems."""
        logger.info("Initializing Delta agent...")
        self._config.ensure_dirs()
        self._memory.initialize()
        logger.info("Delta agent initialized successfully.")

    async def shutdown(self) -> None:
        """Shutdown Delta and free resources."""
        logger.info("Shutting down Delta agent...")
        if self._vision.is_loaded:
            self._vision.unload()
        await super().shutdown()
        logger.info("Delta agent shut down.")

    async def execute_task(self, task: Task) -> dict[str, Any]:
        """Route and execute a task based on its name.

        Tasks are routed to the appropriate subsystem:
        - memory_* -> SemanticMemory
        - vision_* -> MoondreamVision
        - system_* -> SystemController
        """
        handler_name = f"_handle_{task.name}"
        handler = getattr(self, handler_name, None)
        if handler is None:
            raise ValueError(f"Unknown task type: {task.name}")
        result: dict[str, Any] = await handler(task.payload)
        return result

    # --- Memory handlers ---

    async def _handle_memory_store(self, payload: dict[str, Any]) -> dict[str, Any]:
        content = payload.get("content", "")
        metadata = payload.get("metadata")
        memory_id = payload.get("id")
        if not content:
            raise ValueError("memory_store requires 'content' in payload")
        stored_id = self._memory.store(content, memory_id=memory_id, metadata=metadata)
        return {"id": stored_id}

    async def _handle_memory_query(self, payload: dict[str, Any]) -> dict[str, Any]:
        query = payload.get("query", "")
        n_results = payload.get("n_results")
        if not query:
            raise ValueError("memory_query requires 'query' in payload")
        results = self._memory.query(query, n_results=n_results)
        return {"results": [r.model_dump() for r in results]}

    async def _handle_memory_delete(self, payload: dict[str, Any]) -> dict[str, Any]:
        memory_id = payload.get("id", "")
        if not memory_id:
            raise ValueError("memory_delete requires 'id' in payload")
        deleted = self._memory.delete(memory_id)
        return {"deleted": deleted}

    async def _handle_memory_list(self, payload: dict[str, Any]) -> dict[str, Any]:
        limit = payload.get("limit", 100)
        offset = payload.get("offset", 0)
        entries = self._memory.list_entries(limit=limit, offset=offset)
        return {"entries": [e.model_dump() for e in entries], "count": self._memory.count()}

    # --- Vision handlers ---

    async def _handle_vision_describe(self, payload: dict[str, Any]) -> dict[str, Any]:
        image_path = payload.get("image_path", "")
        if not image_path:
            raise ValueError("vision_describe requires 'image_path' in payload")
        description = self._vision.describe(image_path)
        return {"description": description}

    async def _handle_vision_ask(self, payload: dict[str, Any]) -> dict[str, Any]:
        image_path = payload.get("image_path", "")
        question = payload.get("question", "")
        if not image_path or not question:
            raise ValueError("vision_ask requires 'image_path' and 'question' in payload")
        answer = self._vision.ask(image_path, question)
        return {"answer": answer}

    async def _handle_vision_analyze_screen(self, payload: dict[str, Any]) -> dict[str, Any]:
        screenshot_path = payload.get("screenshot_path", "")
        if not screenshot_path:
            raise ValueError("vision_analyze_screen requires 'screenshot_path' in payload")
        result = self._vision.analyze_screen(screenshot_path)
        return result.model_dump()

    # --- System handlers ---

    async def _handle_system_snapshot(self, payload: dict[str, Any]) -> dict[str, Any]:
        snapshot = self._system.get_system_snapshot()
        return {"snapshot": snapshot.model_dump()}

    async def _handle_system_processes(self, payload: dict[str, Any]) -> dict[str, Any]:
        sort_by = payload.get("sort_by", "cpu_percent")
        limit = payload.get("limit", 20)
        processes = self._system.list_processes(sort_by=sort_by, limit=limit)
        return {"processes": [p.model_dump() for p in processes]}

    async def _handle_system_alerts(self, payload: dict[str, Any]) -> dict[str, Any]:
        alerts = self._system.check_alerts()
        return {"alerts": [a.model_dump() for a in alerts]}

    async def _handle_system_kill(self, payload: dict[str, Any]) -> dict[str, Any]:
        pid = payload.get("pid")
        if pid is None:
            raise ValueError("system_kill requires 'pid' in payload")
        killed = self._system.kill_process(pid)
        return {"killed": killed}
