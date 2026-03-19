"""CLI interface for Super AIOS."""

from __future__ import annotations

import asyncio
import json

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from super_aios.config import SuperAIOSConfig
from super_aios.core.silvia import Silvia
from super_aios.os_control.system import SystemController

console = Console()


@click.group()
@click.version_option(version="0.1.0", prog_name="Super AIOS")
def cli() -> None:
    """Super AIOS - AI Operating System with Silvia agent."""


# --- Server commands ---


@cli.command()
@click.option("--host", default="0.0.0.0", help="Server host")
@click.option("--port", default=5000, type=int, help="Server port")
@click.option("--debug", is_flag=True, help="Enable debug mode")
def serve(host: str, port: int, debug: bool) -> None:
    """Start the Super AIOS server with Cyber-OS dashboard."""
    from super_aios.api.socketio_server import run_server

    console.print(
        Panel(
            f"[bold green]Super AIOS[/bold green] starting on [cyan]http://{host}:{port}[/cyan]",
            title="Silvia Agent",
        )
    )
    config = SuperAIOSConfig()
    config.api.host = host
    config.api.port = port
    config.api.debug = debug
    run_server(config)


# --- System commands ---


@cli.group()
def system() -> None:
    """System monitoring and control commands."""


@system.command(name="status")
def system_status() -> None:
    """Show current system status."""
    ctrl = SystemController()
    snapshot = ctrl.get_system_snapshot()

    console.print(Panel("[bold]System Status[/bold]", style="blue"))

    table = Table(title="Overview")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Platform", snapshot.platform)
    table.add_row("Hostname", snapshot.hostname)
    table.add_row("CPU Usage", f"{snapshot.cpu.percent:.1f}%")
    table.add_row("CPU Cores", f"{snapshot.cpu.count_physical}P / {snapshot.cpu.count_logical}L")
    table.add_row("Memory Used", f"{snapshot.memory.percent:.1f}%")
    table.add_row(
        "Memory",
        f"{snapshot.memory.used_bytes / (1024**3):.1f} GB / "
        f"{snapshot.memory.total_bytes / (1024**3):.1f} GB",
    )
    table.add_row("Uptime", f"{snapshot.uptime_seconds / 3600:.1f} hours")

    console.print(table)

    if snapshot.disks:
        disk_table = Table(title="Disks")
        disk_table.add_column("Device", style="cyan")
        disk_table.add_column("Mount", style="white")
        disk_table.add_column("Used", style="yellow")
        disk_table.add_column("Free", style="green")
        disk_table.add_column("Usage", style="red")

        for disk in snapshot.disks:
            disk_table.add_row(
                disk.device,
                disk.mountpoint,
                f"{disk.used_bytes / (1024**3):.1f} GB",
                f"{disk.free_bytes / (1024**3):.1f} GB",
                f"{disk.percent:.1f}%",
            )
        console.print(disk_table)


@system.command(name="processes")
@click.option("--sort", default="cpu_percent", help="Sort by: cpu_percent, memory_percent, name")
@click.option("--limit", default=15, type=int, help="Number of processes to show")
def system_processes(sort: str, limit: int) -> None:
    """List top processes by resource usage."""
    ctrl = SystemController()
    processes = ctrl.list_processes(sort_by=sort, limit=limit)

    table = Table(title=f"Top {limit} Processes (sorted by {sort})")
    table.add_column("PID", style="cyan", justify="right")
    table.add_column("Name", style="white")
    table.add_column("CPU%", style="yellow", justify="right")
    table.add_column("MEM%", style="green", justify="right")
    table.add_column("Status", style="blue")
    table.add_column("User", style="dim")

    for p in processes:
        table.add_row(
            str(p.pid),
            p.name,
            f"{p.cpu_percent:.1f}",
            f"{p.memory_percent:.1f}",
            p.status,
            p.username or "",
        )
    console.print(table)


@system.command(name="alerts")
def system_alerts() -> None:
    """Check for system resource alerts."""
    ctrl = SystemController()
    alerts = ctrl.check_alerts()

    if not alerts:
        console.print("[green]No alerts - all systems nominal.[/green]")
        return

    for alert in alerts:
        console.print(
            Panel(
                f"[bold red]{alert.message}[/bold red]\n"
                f"Current: {alert.current_value:.1f}% | Threshold: {alert.threshold:.1f}%",
                title=f"Alert: {alert.resource}",
                style="red",
            )
        )


# --- Memory commands ---


@cli.group()
def memory() -> None:
    """Semantic memory operations."""


@memory.command(name="store")
@click.argument("content")
@click.option("--metadata", default=None, help="JSON metadata to attach")
def memory_store(content: str, metadata: str | None) -> None:
    """Store a document in semantic memory."""
    config = SuperAIOSConfig()
    config.ensure_dirs()
    silvia = Silvia(config)
    asyncio.run(silvia.initialize())

    meta = json.loads(metadata) if metadata else None
    entry_id = silvia.memory.store(content, metadata=meta)
    console.print(f"[green]Stored with ID:[/green] {entry_id}")


@memory.command(name="query")
@click.argument("query_text")
@click.option("--n", default=5, type=int, help="Number of results")
def memory_query(query_text: str, n: int) -> None:
    """Search semantic memory by similarity."""
    config = SuperAIOSConfig()
    config.ensure_dirs()
    silvia = Silvia(config)
    asyncio.run(silvia.initialize())

    results = silvia.memory.query(query_text, n_results=n)

    if not results:
        console.print("[yellow]No results found.[/yellow]")
        return

    table = Table(title="Memory Search Results")
    table.add_column("ID", style="cyan", max_width=12)
    table.add_column("Content", style="white")
    table.add_column("Distance", style="yellow", justify="right")

    for r in results:
        table.add_row(r.id[:12], r.content[:80], f"{r.distance:.4f}")
    console.print(table)


@memory.command(name="list")
@click.option("--limit", default=20, type=int, help="Number of entries to show")
def memory_list(limit: int) -> None:
    """List entries in semantic memory."""
    config = SuperAIOSConfig()
    config.ensure_dirs()
    silvia = Silvia(config)
    asyncio.run(silvia.initialize())

    entries = silvia.memory.list_entries(limit=limit)
    count = silvia.memory.count()

    console.print(f"[bold]Total entries:[/bold] {count}")

    if not entries:
        console.print("[yellow]Memory is empty.[/yellow]")
        return

    table = Table(title="Memory Entries")
    table.add_column("ID", style="cyan", max_width=12)
    table.add_column("Content", style="white")

    for e in entries:
        table.add_row(e.id[:12], e.content[:80])
    console.print(table)


@memory.command(name="clear")
@click.confirmation_option(prompt="Are you sure you want to clear all memory?")
def memory_clear() -> None:
    """Clear all entries from semantic memory."""
    config = SuperAIOSConfig()
    config.ensure_dirs()
    silvia = Silvia(config)
    asyncio.run(silvia.initialize())

    silvia.memory.clear()
    console.print("[red]All memory entries cleared.[/red]")


# --- Silvia info ---


@cli.command()
def info() -> None:
    """Show information about the Silvia agent."""
    console.print(
        Panel(
            "[bold green]Super AIOS[/bold green] v0.1.0\n\n"
            "[bold]Silvia[/bold] - Core AI Orchestrator\n"
            "  [cyan]LLM:[/cyan]        Llama-3 via Ollama\n"
            "  [cyan]Memory:[/cyan]     ChromaDB Semantic Memory (RAG)\n"
            "  [cyan]Vision:[/cyan]     Moondream Visual Understanding\n"
            "  [cyan]Speech:[/cyan]     Faster-Whisper STT\n"
            "  [cyan]OS Control:[/cyan] psutil System Management\n"
            "  [cyan]Database:[/cyan]   SQLite Settings Store\n"
            "  [cyan]Frontend:[/cyan]   Cyber-OS Dashboard (Three.js)\n",
            title="About",
            border_style="blue",
        )
    )


if __name__ == "__main__":
    cli()
