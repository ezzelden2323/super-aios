"""Configuration for Super AIOS."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


class MemoryConfig(BaseSettings):
    """Configuration for the semantic memory module."""

    persist_directory: str = Field(
        default=str(Path.home() / ".super_aios" / "chromadb"),
        description="Directory where ChromaDB persists data",
    )
    collection_name: str = Field(
        default="silvia_memory",
        description="Name of the default ChromaDB collection",
    )
    max_results: int = Field(
        default=10,
        description="Maximum number of results to return from memory queries",
    )


class VisionConfig(BaseSettings):
    """Configuration for the vision module."""

    model_name: str = Field(
        default="vikhyatk/moondream2",
        description="Moondream model identifier",
    )
    device: str = Field(
        default="cpu",
        description="Device to run the vision model on (cpu/cuda)",
    )
    revision: str = Field(
        default="2025-01-09",
        description="Model revision to use",
    )


class OSControlConfig(BaseSettings):
    """Configuration for OS control module."""

    poll_interval: float = Field(
        default=2.0,
        description="Interval in seconds for polling system metrics",
    )
    cpu_alert_threshold: float = Field(
        default=90.0,
        description="CPU usage percentage threshold for alerts",
    )
    memory_alert_threshold: float = Field(
        default=90.0,
        description="Memory usage percentage threshold for alerts",
    )
    disk_alert_threshold: float = Field(
        default=95.0,
        description="Disk usage percentage threshold for alerts",
    )


class LLMConfig(BaseSettings):
    """Configuration for the Ollama/Llama-3 LLM module."""

    base_url: str = Field(
        default="http://localhost:11434",
        description="Ollama server URL",
    )
    model: str = Field(
        default="llama3",
        description="Model name to use",
    )
    timeout: float = Field(
        default=120.0,
        description="Request timeout in seconds",
    )


class SpeechConfig(BaseSettings):
    """Configuration for the Faster-Whisper speech module."""

    model_size: str = Field(
        default="base",
        description="Whisper model size (tiny, base, small, medium, large)",
    )
    device: str = Field(
        default="cpu",
        description="Device to run the model on (cpu/cuda)",
    )
    compute_type: str = Field(
        default="int8",
        description="Compute type for inference",
    )


class APIConfig(BaseSettings):
    """Configuration for the SocketIO server."""

    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=5000, description="Server port")
    debug: bool = Field(default=False, description="Enable debug mode")


class SuperAIOSConfig(BaseSettings):
    """Root configuration for Super AIOS."""

    model_config = {"env_prefix": "SUPER_AIOS_"}

    data_dir: str = Field(
        default=str(Path.home() / ".super_aios"),
        description="Root data directory for Super AIOS",
    )
    log_level: str = Field(default="INFO", description="Logging level")
    db_path: str = Field(
        default=str(Path.home() / ".super_aios" / "settings.db"),
        description="Path to the SQLite settings database",
    )

    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    vision: VisionConfig = Field(default_factory=VisionConfig)
    os_control: OSControlConfig = Field(default_factory=OSControlConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    speech: SpeechConfig = Field(default_factory=SpeechConfig)
    api: APIConfig = Field(default_factory=APIConfig)

    def ensure_dirs(self) -> None:
        """Ensure all required directories exist."""
        Path(self.data_dir).mkdir(parents=True, exist_ok=True)
        Path(self.memory.persist_directory).mkdir(parents=True, exist_ok=True)
