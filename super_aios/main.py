"""Main entry point for Super AIOS."""

from __future__ import annotations

import asyncio
import logging
import signal
from typing import Optional

from rich.console import Console
from rich.panel import Panel

from super_aios.config import SuperAIOSConfig
from super_aios.core.orchestrator import Orchestrator
from super_aios.core.silvia import Silvia

console = Console()
logger = logging.getLogger(__name__)


async def run_aios(config: Optional[SuperAIOSConfig] = None) -> None:
    """Bootstrap and run the Super AIOS system.

    Creates the Silvia agent, registers it with the orchestrator,
    and runs the main event loop until interrupted.
    """
    cfg = config or SuperAIOSConfig()
    cfg.ensure_dirs()

    logging.basicConfig(
        level=getattr(logging, cfg.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )

    console.print(
        Panel(
            "[bold green]Super AIOS[/bold green] is starting...\n"
            "Core Agent: [cyan]Silvia[/cyan]\n"
            "Modules: LLM | Memory | Vision | Speech | OS Control",
            title="Initializing",
            border_style="blue",
        )
    )

    orchestrator = Orchestrator()
    silvia = Silvia(cfg)
    orchestrator.register_agent(silvia)

    await orchestrator.start_all()

    console.print("[bold green]Super AIOS is running.[/bold green] Press Ctrl+C to stop.\n")

    stop_event = asyncio.Event()

    def _signal_handler() -> None:
        console.print("\n[yellow]Shutting down...[/yellow]")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _signal_handler)

    await stop_event.wait()
    await orchestrator.stop_all()
    console.print("[bold green]Super AIOS shut down cleanly.[/bold green]")


def main() -> None:
    """Synchronous wrapper to run Super AIOS."""
    asyncio.run(run_aios())


if __name__ == "__main__":
    main()
