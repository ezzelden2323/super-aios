"""FastAPI server for Super AIOS - exposes Delta capabilities via REST API."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from super_aios.config import SuperAIOSConfig
from super_aios.core.delta import Delta
from super_aios.core.orchestrator import Orchestrator

# --- Request / Response models ---


class MemoryStoreRequest(BaseModel):
    content: str
    metadata: Optional[dict[str, Any]] = None
    id: Optional[str] = None


class MemoryStoreResponse(BaseModel):
    id: str


class MemoryQueryRequest(BaseModel):
    query: str
    n_results: int = 10


class MemoryQueryResponse(BaseModel):
    results: list[dict[str, Any]]


class MemoryDeleteRequest(BaseModel):
    id: str


class MemoryDeleteResponse(BaseModel):
    deleted: bool


class MemoryListResponse(BaseModel):
    entries: list[dict[str, Any]]
    count: int


class VisionDescribeRequest(BaseModel):
    image_path: str


class VisionDescribeResponse(BaseModel):
    description: str


class VisionAskRequest(BaseModel):
    image_path: str
    question: str


class VisionAskResponse(BaseModel):
    answer: str


class SystemSnapshotResponse(BaseModel):
    snapshot: dict[str, Any]


class ProcessListRequest(BaseModel):
    sort_by: str = "cpu_percent"
    limit: int = 20


class ProcessListResponse(BaseModel):
    processes: list[dict[str, Any]]


class AlertsResponse(BaseModel):
    alerts: list[dict[str, Any]]


class KillProcessRequest(BaseModel):
    pid: int


class KillProcessResponse(BaseModel):
    killed: bool


class TaskSubmitRequest(BaseModel):
    task_name: str
    payload: dict[str, Any] = Field(default_factory=dict)
    description: str = ""


class TaskSubmitResponse(BaseModel):
    task_id: Optional[str]


class AgentListResponse(BaseModel):
    agents: list[dict[str, Any]]


class HealthResponse(BaseModel):
    status: str
    version: str
    agent: str


# --- Application state ---

_config = SuperAIOSConfig()
_orchestrator = Orchestrator()
_delta: Optional[Delta] = None


def _get_delta() -> Delta:
    if _delta is None:
        raise HTTPException(status_code=503, detail="Delta agent not initialized")
    return _delta


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup and shutdown lifecycle for the FastAPI app."""
    global _delta
    _delta = Delta(_config)
    _orchestrator.register_agent(_delta)
    await _orchestrator.start_all()
    yield
    await _orchestrator.stop_all()


app = FastAPI(
    title="Super AIOS",
    description="AI Operating System - orchestrates local agents and manages system resources",
    version="0.1.0",
    lifespan=lifespan,
)


# --- Health ---


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse(status="ok", version="0.1.0", agent="Delta")


# --- Memory endpoints ---


@app.post("/memory/store", response_model=MemoryStoreResponse)
async def memory_store(req: MemoryStoreRequest) -> MemoryStoreResponse:
    """Store a document in semantic memory."""
    delta = _get_delta()
    stored_id = delta.memory.store(req.content, memory_id=req.id, metadata=req.metadata)
    return MemoryStoreResponse(id=stored_id)


@app.post("/memory/query", response_model=MemoryQueryResponse)
async def memory_query(req: MemoryQueryRequest) -> MemoryQueryResponse:
    """Search semantic memory by similarity."""
    delta = _get_delta()
    results = delta.memory.query(req.query, n_results=req.n_results)
    return MemoryQueryResponse(results=[r.model_dump() for r in results])


@app.delete("/memory/{memory_id}", response_model=MemoryDeleteResponse)
async def memory_delete(memory_id: str) -> MemoryDeleteResponse:
    """Delete a memory entry by ID."""
    delta = _get_delta()
    deleted = delta.memory.delete(memory_id)
    return MemoryDeleteResponse(deleted=deleted)


@app.get("/memory", response_model=MemoryListResponse)
async def memory_list(limit: int = 100, offset: int = 0) -> MemoryListResponse:
    """List memory entries with pagination."""
    delta = _get_delta()
    entries = delta.memory.list_entries(limit=limit, offset=offset)
    return MemoryListResponse(
        entries=[e.model_dump() for e in entries],
        count=delta.memory.count(),
    )


# --- Vision endpoints ---


@app.post("/vision/describe", response_model=VisionDescribeResponse)
async def vision_describe(req: VisionDescribeRequest) -> VisionDescribeResponse:
    """Describe the contents of an image."""
    delta = _get_delta()
    description = delta.vision.describe(req.image_path)
    return VisionDescribeResponse(description=description)


@app.post("/vision/ask", response_model=VisionAskResponse)
async def vision_ask(req: VisionAskRequest) -> VisionAskResponse:
    """Answer a question about an image."""
    delta = _get_delta()
    answer = delta.vision.ask(req.image_path, req.question)
    return VisionAskResponse(answer=answer)


# --- System endpoints ---


@app.get("/system/snapshot", response_model=SystemSnapshotResponse)
async def system_snapshot() -> SystemSnapshotResponse:
    """Get a complete system resource snapshot."""
    delta = _get_delta()
    snapshot = delta.system.get_system_snapshot()
    return SystemSnapshotResponse(snapshot=snapshot.model_dump())


@app.post("/system/processes", response_model=ProcessListResponse)
async def system_processes(req: ProcessListRequest) -> ProcessListResponse:
    """List running processes sorted by resource usage."""
    delta = _get_delta()
    processes = delta.system.list_processes(sort_by=req.sort_by, limit=req.limit)
    return ProcessListResponse(processes=[p.model_dump() for p in processes])


@app.get("/system/alerts", response_model=AlertsResponse)
async def system_alerts() -> AlertsResponse:
    """Check for system resource alerts."""
    delta = _get_delta()
    alerts = delta.system.check_alerts()
    return AlertsResponse(alerts=[a.model_dump() for a in alerts])


@app.post("/system/kill", response_model=KillProcessResponse)
async def system_kill(req: KillProcessRequest) -> KillProcessResponse:
    """Terminate a process by PID."""
    delta = _get_delta()
    killed = delta.system.kill_process(req.pid)
    return KillProcessResponse(killed=killed)


# --- Orchestrator endpoints ---


@app.get("/agents", response_model=AgentListResponse)
async def list_agents() -> AgentListResponse:
    """List all registered agents."""
    agents = _orchestrator.list_agents()
    return AgentListResponse(agents=[a.model_dump() for a in agents])


@app.post("/tasks/submit", response_model=TaskSubmitResponse)
async def submit_task(req: TaskSubmitRequest) -> TaskSubmitResponse:
    """Submit a task to be routed to the appropriate agent."""
    task_id = await _orchestrator.route_task(
        task_name=req.task_name,
        payload=req.payload,
        description=req.description,
    )
    if task_id is None:
        raise HTTPException(
            status_code=404,
            detail=f"No agent found with capability '{req.task_name}'",
        )
    return TaskSubmitResponse(task_id=task_id)
