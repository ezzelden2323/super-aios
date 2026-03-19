"""Agent Orchestrator for Super AIOS.

Manages agent lifecycle, task scheduling, and inter-agent communication.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from super_aios.agents.base import AgentInfo, AgentStatus, BaseAgent, Task, TaskPriority

logger = logging.getLogger(__name__)


class Orchestrator:
    """Orchestrates multiple agents, manages their lifecycle, and schedules tasks.

    The Orchestrator is responsible for:
    - Registering and managing agents
    - Routing tasks to the appropriate agent
    - Managing agent lifecycle (start, stop, pause)
    - Priority-based task scheduling
    """

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}
        self._agent_tasks: dict[str, asyncio.Task[None]] = {}
        self._running = False
        self._task_log: list[Task] = []

    @property
    def agents(self) -> dict[str, BaseAgent]:
        """Return the registry of agents."""
        return dict(self._agents)

    def register_agent(self, agent: BaseAgent) -> str:
        """Register a new agent with the orchestrator.

        Args:
            agent: The agent to register.

        Returns:
            The agent's ID.

        Raises:
            ValueError: If an agent with the same ID is already registered.
        """
        if agent.id in self._agents:
            raise ValueError(f"Agent with ID {agent.id} is already registered")
        self._agents[agent.id] = agent
        logger.info("Registered agent '%s' (id=%s)", agent.name, agent.id)
        return agent.id

    def unregister_agent(self, agent_id: str) -> bool:
        """Remove an agent from the orchestrator.

        Args:
            agent_id: The ID of the agent to unregister.

        Returns:
            True if unregistered, False if not found.
        """
        if agent_id not in self._agents:
            return False

        if agent_id in self._agent_tasks:
            self._agent_tasks[agent_id].cancel()
            del self._agent_tasks[agent_id]

        del self._agents[agent_id]
        logger.info("Unregistered agent %s", agent_id)
        return True

    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """Get an agent by its ID."""
        return self._agents.get(agent_id)

    def list_agents(self) -> list[AgentInfo]:
        """List all registered agents and their status."""
        return [agent.get_info() for agent in self._agents.values()]

    def find_agent_by_capability(self, capability_name: str) -> Optional[BaseAgent]:
        """Find an agent that provides a given capability.

        Args:
            capability_name: The name of the capability to search for.

        Returns:
            The first agent that provides the capability, or None.
        """
        for agent in self._agents.values():
            for cap in agent.capabilities():
                if cap.name == capability_name:
                    return agent
        return None

    async def start_agent(self, agent_id: str) -> bool:
        """Start an agent's task processing loop.

        Args:
            agent_id: The ID of the agent to start.

        Returns:
            True if started, False if not found or already running.
        """
        agent = self._agents.get(agent_id)
        if agent is None:
            logger.warning("Cannot start unknown agent %s", agent_id)
            return False
        if agent.status == AgentStatus.RUNNING:
            logger.warning("Agent %s is already running", agent_id)
            return False

        task = asyncio.create_task(agent.run())
        self._agent_tasks[agent_id] = task
        logger.info("Started agent '%s' (id=%s)", agent.name, agent_id)
        return True

    async def stop_agent(self, agent_id: str) -> bool:
        """Stop an agent's task processing loop.

        Args:
            agent_id: The ID of the agent to stop.

        Returns:
            True if stopped, False if not found.
        """
        agent = self._agents.get(agent_id)
        if agent is None:
            return False

        await agent.shutdown()

        if agent_id in self._agent_tasks:
            self._agent_tasks[agent_id].cancel()
            try:
                await self._agent_tasks[agent_id]
            except asyncio.CancelledError:
                pass
            del self._agent_tasks[agent_id]

        logger.info("Stopped agent '%s' (id=%s)", agent.name, agent_id)
        return True

    async def submit_task(
        self,
        agent_id: str,
        task_name: str,
        payload: Optional[dict] = None,
        priority: TaskPriority = TaskPriority.NORMAL,
        description: str = "",
    ) -> Optional[str]:
        """Submit a task to a specific agent.

        Args:
            agent_id: Target agent ID.
            task_name: Name of the task (maps to agent capability).
            payload: Task payload data.
            priority: Task priority level.
            description: Human-readable description.

        Returns:
            Task ID if submitted, None if agent not found.
        """
        agent = self._agents.get(agent_id)
        if agent is None:
            logger.warning("Cannot submit task to unknown agent %s", agent_id)
            return None

        task = Task(
            name=task_name,
            description=description,
            priority=priority,
            payload=payload or {},
        )
        task_id = await agent.submit_task(task)
        self._task_log.append(task)
        logger.info(
            "Submitted task '%s' (id=%s) to agent '%s'",
            task_name,
            task_id,
            agent.name,
        )
        return task_id

    async def route_task(
        self,
        task_name: str,
        payload: Optional[dict] = None,
        priority: TaskPriority = TaskPriority.NORMAL,
        description: str = "",
    ) -> Optional[str]:
        """Automatically route a task to the agent that can handle it.

        Args:
            task_name: Name of the task / capability.
            payload: Task payload data.
            priority: Task priority level.
            description: Human-readable description.

        Returns:
            Task ID if routed, None if no agent can handle it.
        """
        agent = self.find_agent_by_capability(task_name)
        if agent is None:
            logger.warning("No agent found with capability '%s'", task_name)
            return None
        return await self.submit_task(
            agent.id, task_name, payload, priority, description
        )

    async def start_all(self) -> None:
        """Start all registered agents."""
        self._running = True
        for agent_id in list(self._agents.keys()):
            await self.start_agent(agent_id)
        logger.info("All agents started.")

    async def stop_all(self) -> None:
        """Stop all running agents."""
        self._running = False
        for agent_id in list(self._agent_tasks.keys()):
            await self.stop_agent(agent_id)
        logger.info("All agents stopped.")

    def get_task_log(self) -> list[Task]:
        """Return the global task log."""
        return list(self._task_log)
