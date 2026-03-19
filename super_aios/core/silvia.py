"""Silvia - the core agent of Super AIOS.

Silvia is the primary orchestrating agent that combines:
- Semantic Memory (ChromaDB + ONNX)
- Vision (Moondream)
- OS Control (psutil)
- LLM Intelligence (Ollama/Llama-3)
- Speech Recognition (Faster-Whisper)
- Persistent Settings (SQLite)
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from super_aios.agents.base import AgentCapability, BaseAgent, Task
from super_aios.config import SuperAIOSConfig
from super_aios.db.settings_store import SettingsStore
from super_aios.llm.ollama_client import SilviaLLM
from super_aios.memory.semantic import SemanticMemory
from super_aios.os_control.system import SystemController
from super_aios.speech.whisper_engine import WhisperEngine
from super_aios.vision.moondream import MoondreamVision

logger = logging.getLogger(__name__)


class Silvia(BaseAgent):
    """Silvia is the maestro agent of Super AIOS.

    She orchestrates sub-tools and modules to provide a full
    AI Operating System experience on top of Windows/Linux.

    Modules:
    - memory:  ChromaDB semantic vector memory (RAG)
    - vision:  Moondream image/screen understanding
    - system:  psutil OS resource control
    - llm:     Ollama/Llama-3 language intelligence
    - speech:  Faster-Whisper speech-to-text
    - db:      SQLite persistent settings
    """

    def __init__(self, config: Optional[SuperAIOSConfig] = None) -> None:
        super().__init__(
            name="Silvia",
            description=(
                "Core AI orchestrator with memory, vision, "
                "OS control, LLM intelligence, and speech"
            ),
        )
        self._config = config or SuperAIOSConfig()
        self._memory = SemanticMemory(self._config.memory)
        self._vision = MoondreamVision(self._config.vision)
        self._system = SystemController(self._config.os_control)
        self._llm = SilviaLLM(
            base_url=self._config.llm.base_url,
            model=self._config.llm.model,
        )
        self._speech = WhisperEngine(
            model_size=self._config.speech.model_size,
            device=self._config.speech.device,
            compute_type=self._config.speech.compute_type,
        )
        self._db = SettingsStore(self._config.db_path)

    # --- Module accessors ---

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

    @property
    def llm(self) -> SilviaLLM:
        """Access the LLM module."""
        return self._llm

    @property
    def speech(self) -> WhisperEngine:
        """Access the speech recognition module."""
        return self._speech

    @property
    def db(self) -> SettingsStore:
        """Access the settings database."""
        return self._db

    def capabilities(self) -> list[AgentCapability]:
        """Return Silvia's full capability set."""
        return [
            # Memory
            AgentCapability(
                name="memory_store",
                description="Store information in persistent semantic memory",
                input_schema={"content": "string", "metadata": "object"},
                output_schema={"id": "string"},
            ),
            AgentCapability(
                name="memory_query",
                description="Search semantic memory by similarity (RAG)",
                input_schema={"query": "string", "n_results": "integer"},
                output_schema={"results": "array"},
            ),
            AgentCapability(
                name="memory_delete",
                description="Delete an entry from semantic memory",
                input_schema={"id": "string"},
                output_schema={"deleted": "boolean"},
            ),
            # Vision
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
                description="Analyze a screenshot for contextual OS awareness",
                input_schema={"screenshot_path": "string"},
                output_schema={"description": "string", "answers": "object"},
            ),
            # System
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
            # LLM
            AgentCapability(
                name="llm_chat",
                description="Chat with Silvia via Llama-3",
                input_schema={"message": "string", "context": "string"},
                output_schema={"response": "string"},
            ),
            # Speech
            AgentCapability(
                name="speech_transcribe",
                description="Transcribe audio to text",
                input_schema={"audio_path": "string", "language": "string"},
                output_schema={"text": "string", "segments": "array"},
            ),
        ]

    async def initialize(self) -> None:
        """Initialize Silvia and all subsystems."""
        logger.info("Initializing Silvia agent...")
        self._config.ensure_dirs()
        self._memory.initialize()
        self._db.initialize()
        logger.info("Silvia agent initialized successfully.")

    async def shutdown(self) -> None:
        """Shutdown Silvia and free resources."""
        logger.info("Shutting down Silvia agent...")
        if self._vision.is_loaded:
            self._vision.unload()
        if self._speech.is_loaded:
            self._speech.unload()
        self._db.close()
        await super().shutdown()
        logger.info("Silvia agent shut down.")

    async def execute_task(self, task: Task) -> dict[str, Any]:
        """Route and execute a task based on its name."""
        handlers: dict[str, Any] = {
            "memory_store": self._handle_memory_store,
            "memory_query": self._handle_memory_query,
            "memory_delete": self._handle_memory_delete,
            "memory_list": self._handle_memory_list,
            "vision_describe": self._handle_vision_describe,
            "vision_ask": self._handle_vision_ask,
            "vision_analyze_screen": self._handle_vision_analyze_screen,
            "system_snapshot": self._handle_system_snapshot,
            "system_processes": self._handle_system_processes,
            "system_alerts": self._handle_system_alerts,
            "system_kill": self._handle_system_kill,
            "llm_chat": self._handle_llm_chat,
            "speech_transcribe": self._handle_speech_transcribe,
        }
        handler = handlers.get(task.name)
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
            raise ValueError("vision_ask requires 'image_path' and 'question'")
        answer = self._vision.ask(image_path, question)
        return {"answer": answer}

    async def _handle_vision_analyze_screen(self, payload: dict[str, Any]) -> dict[str, Any]:
        screenshot_path = payload.get("screenshot_path", "")
        if not screenshot_path:
            raise ValueError("vision_analyze_screen requires 'screenshot_path'")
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

    # --- LLM handlers ---

    async def _handle_llm_chat(self, payload: dict[str, Any]) -> dict[str, Any]:
        message = payload.get("message", "")
        context = payload.get("context", "")
        if not message:
            raise ValueError("llm_chat requires 'message' in payload")
        response = await self._llm.think(message, context=context)
        return {"response": response}

    # --- Speech handlers ---

    async def _handle_speech_transcribe(self, payload: dict[str, Any]) -> dict[str, Any]:
        audio_path = payload.get("audio_path", "")
        language = payload.get("language")
        if not audio_path:
            raise ValueError("speech_transcribe requires 'audio_path'")
        result = self._speech.transcribe(audio_path, language=language)
        return {
            "text": result.text,
            "segments": [s.model_dump() for s in result.segments],
            "language": result.language,
            "duration": result.duration,
        }
