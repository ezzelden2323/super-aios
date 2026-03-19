# Super AIOS

**An AI Operating System that orchestrates local agents and manages system resources.**

Super AIOS is built around **Silvia**, a core AI orchestrator that combines LLM intelligence, persistent semantic memory, computer vision, speech recognition, and OS-level control into a unified intelligent system — with a Cyber-OS dashboard powered by Three.js.

## Architecture

```
Super AIOS
├── Silvia (Core Agent / Orchestrator)
│   ├── LLM Intelligence   (Ollama/Llama-3) - Conversational AI & reasoning
│   ├── Semantic Memory     (ChromaDB/ONNX)  - Persistent vector knowledge store (RAG)
│   ├── Vision              (Moondream)      - Image understanding & screen analysis
│   ├── Speech Recognition  (Faster-Whisper) - Audio transcription (STT)
│   ├── OS Control          (psutil)         - System monitoring & process management
│   └── Settings Store      (SQLite)         - Persistent configuration & task history
├── Orchestrator                             - Agent lifecycle & task scheduling
├── SocketIO Server         (Flask-SocketIO) - REST API + WebSocket real-time telemetry
└── Cyber-OS Frontend       (Three.js)       - Dashboard with live system visualization
```

## Features

### LLM Intelligence (Ollama / Llama-3)
- Conversational AI powered by Llama-3 via local Ollama server
- Multi-turn conversation with history management
- Context-aware reasoning using memory and system info
- Silvia personality with autonomous agent capabilities

### Semantic Memory (ChromaDB + ONNX)
- Store and retrieve documents with vector similarity search
- Persistent across sessions with ONNX-optimized embeddings
- Metadata filtering and pagination
- RAG (Retrieval-Augmented Generation) support

### Vision (Moondream)
- Natural language image descriptions
- Visual question answering (VQA)
- Screenshot/screen analysis for OS-level understanding
- Lazy model loading to conserve memory

### Speech Recognition (Faster-Whisper)
- Audio transcription from files or raw bytes
- Multiple model sizes (tiny, base, small, medium, large)
- Language detection with probability scores
- Segment-level timestamps and confidence

### OS Control (psutil)
- Real-time CPU, memory, disk, and network monitoring
- Process listing and management (sort, inspect, terminate)
- Configurable threshold-based alerting
- Full system snapshots

### Settings Store (SQLite)
- Persistent key-value configuration with categories
- Agent state persistence and recovery
- Task history tracking with full audit trail

### Real-time Telemetry (Flask-SocketIO)
- WebSocket-based live system metrics streaming
- REST API for all agent capabilities
- Chat interface via WebSocket events
- Configurable telemetry interval

### Cyber-OS Frontend (Three.js)
- Animated particle background with Three.js
- Real-time CPU, memory, disk, and network gauges
- Process manager with kill capability
- Semantic memory browser (store and search)
- Live chat with Silvia (Llama-3)
- Alert dashboard with threshold monitoring
- Responsive design with cyberpunk aesthetics

## Quick Start

### Prerequisites

- Python 3.10+
- [Ollama](https://ollama.ai/) (for LLM) — `ollama pull llama3`
- Poetry (package manager)

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd super-aios

# Install with Poetry
poetry install
```

### CLI Usage

```bash
# Show agent info
super-aios info

# Start the Cyber-OS server (dashboard + API)
super-aios serve --port 5000

# System monitoring
super-aios system status
super-aios system processes --sort cpu_percent --limit 10
super-aios system alerts

# Memory operations
super-aios memory store "Important information to remember"
super-aios memory query "search for something"
super-aios memory list
super-aios memory clear
```

### Cyber-OS Dashboard

Start the server and open `http://localhost:5000` in your browser:

```bash
super-aios serve
```

The dashboard provides:
- Live system telemetry (CPU, RAM, disk, network)
- Process manager with kill controls
- Semantic memory browser
- Chat interface with Silvia

### REST API

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | GET | Health check |
| `/api/system/snapshot` | GET | Full system snapshot |
| `/api/system/processes` | POST | List processes |
| `/api/system/kill` | POST | Terminate a process |
| `/api/memory/store` | POST | Store a document in memory |
| `/api/memory/query` | POST | Search memory by similarity |
| `/api/memory` | GET | List memory entries |
| `/api/memory/<id>` | DELETE | Delete a memory entry |
| `/api/agents` | GET | List registered agents |
| `/api/settings` | GET/POST | Read/write settings |
| `/api/settings/<key>` | GET/DELETE | Get/delete a setting |

### WebSocket Events

| Event | Direction | Description |
|---|---|---|
| `telemetry` | Server → Client | Live system metrics |
| `processes` | Server → Client | Process list |
| `chat` | Client → Server | Send chat message |
| `chat_response` | Server → Client | Silvia's response |
| `memory_store` | Client → Server | Store in memory |
| `memory_query` | Client → Server | Search memory |
| `kill_process` | Client → Server | Kill a process |

### Python API

```python
import asyncio
from super_aios.core.silvia import Silvia
from super_aios.config import SuperAIOSConfig

async def main():
    config = SuperAIOSConfig()
    silvia = Silvia(config)
    await silvia.initialize()

    # Store in memory
    silvia.memory.store("The capital of France is Paris")

    # Query memory (RAG)
    results = silvia.memory.query("What is the capital of France?")

    # System snapshot
    snapshot = silvia.system.get_system_snapshot()
    print(f"CPU: {snapshot.cpu.percent}%")

    # Chat with Silvia (requires Ollama + Llama-3)
    # response = await silvia.llm.think("What can you help me with?")

    # Vision (requires Moondream model)
    # description = silvia.vision.describe("screenshot.png")

    # Settings
    silvia.db.set("theme", "dark", category="ui")

asyncio.run(main())
```

## Configuration

Configuration via environment variables (prefix `SUPER_AIOS_`):

| Variable | Default | Description |
|---|---|---|
| `SUPER_AIOS_DATA_DIR` | `~/.super_aios` | Root data directory |
| `SUPER_AIOS_LOG_LEVEL` | `INFO` | Logging level |
| `SUPER_AIOS_DB_PATH` | `~/.super_aios/settings.db` | SQLite database path |

All module configs (LLM, memory, vision, speech, OS control, API) are also configurable programmatically via `SuperAIOSConfig`.

## Development

```bash
# Install dev dependencies
poetry install --with dev

# Run tests
poetry run pytest

# Lint
poetry run ruff check .

# Type check
poetry run mypy super_aios/
```

## Tech Stack

- **Python 3.10+**
- **Ollama / Llama-3** — Local LLM for conversational AI
- **ChromaDB** — Vector database for semantic memory
- **Faster-Whisper** — Speech-to-text transcription
- **Moondream** — Lightweight vision-language model
- **psutil** — Cross-platform system monitoring
- **Flask-SocketIO** — Real-time WebSocket server
- **SQLite** — Persistent settings and task history
- **Three.js** — 3D animated dashboard background
- **Rich** — Beautiful terminal output
- **Click** — CLI framework
- **Pydantic** — Data validation and settings

## License

MIT
