"""Base agent framework for Super AIOS."""

from __future__ import annotations

import asyncio
import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    """Status of an agent."""

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    ERROR = "error"
    STOPPED = "stopped"


class TaskPriority(int, Enum):
    """Priority levels for tasks."""

    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class Task(BaseModel):
    """A task to be executed by an agent."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str = ""
    priority: TaskPriority = TaskPriority.NORMAL
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    result: Optional[dict[str, Any]] = None
    error: Optional[str] = None


class AgentCapability(BaseModel):
    """Describes a capability that an agent provides."""

    name: str
    description: str
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)


class AgentInfo(BaseModel):
    """Metadata about an agent."""

    id: str
    name: str
    description: str
    status: AgentStatus
    capabilities: list[AgentCapability]
    created_at: datetime
    task_count: int = 0


class BaseAgent(ABC):
    """Abstract base class for all Super AIOS agents."""

    def __init__(self, name: str, description: str = "") -> None:
        self.id = str(uuid.uuid4())
        self.name = name
        self.description = description
        self.status = AgentStatus.IDLE
        self.created_at = datetime.utcnow()
        self._task_queue: asyncio.Queue[Task] = asyncio.Queue()
        self._task_history: list[Task] = []
        self._running = False

    @abstractmethod
    def capabilities(self) -> list[AgentCapability]:
        """Return the list of capabilities this agent provides."""
        ...

    @abstractmethod
    async def execute_task(self, task: Task) -> dict[str, Any]:
        """Execute a single task and return the result."""
        ...

    async def initialize(self) -> None:
        """Initialize the agent. Override for custom setup."""

    async def shutdown(self) -> None:
        """Shutdown the agent. Override for custom cleanup."""
        self._running = False
        self.status = AgentStatus.STOPPED

    async def submit_task(self, task: Task) -> str:
        """Submit a task to the agent's queue. Returns the task ID."""
        await self._task_queue.put(task)
        return task.id

    async def run(self) -> None:
        """Main agent loop - processes tasks from the queue."""
        self._running = True
        self.status = AgentStatus.RUNNING
        await self.initialize()

        while self._running:
            try:
                task = await asyncio.wait_for(self._task_queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue

            try:
                result = await self.execute_task(task)
                task.result = result
                task.completed_at = datetime.utcnow()
            except Exception as e:
                task.error = str(e)
                task.completed_at = datetime.utcnow()

            self._task_history.append(task)

    def get_info(self) -> AgentInfo:
        """Return metadata about this agent."""
        return AgentInfo(
            id=self.id,
            name=self.name,
            description=self.description,
            status=self.status,
            capabilities=self.capabilities(),
            created_at=self.created_at,
            task_count=len(self._task_history),
        )

    def get_task_history(self) -> list[Task]:
        """Return the history of completed tasks."""
        return list(self._task_history)
