"""OS Control module using psutil for system resource management."""

from __future__ import annotations

import logging
import platform
from datetime import datetime
from typing import Optional

import psutil
from pydantic import BaseModel, Field

from super_aios.config import OSControlConfig

logger = logging.getLogger(__name__)


class CPUInfo(BaseModel):
    """CPU usage and information."""

    percent: float
    count_physical: int
    count_logical: int
    frequency_mhz: Optional[float] = None
    per_cpu_percent: list[float] = Field(default_factory=list)


class MemoryInfo(BaseModel):
    """System memory information."""

    total_bytes: int
    available_bytes: int
    used_bytes: int
    percent: float
    swap_total_bytes: int = 0
    swap_used_bytes: int = 0
    swap_percent: float = 0.0


class DiskInfo(BaseModel):
    """Disk usage information for a partition."""

    device: str
    mountpoint: str
    filesystem: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    percent: float


class NetworkInfo(BaseModel):
    """Network interface information."""

    bytes_sent: int
    bytes_recv: int
    packets_sent: int
    packets_recv: int
    interfaces: dict[str, list[str]] = Field(default_factory=dict)


class ProcessInfo(BaseModel):
    """Information about a running process."""

    pid: int
    name: str
    status: str
    cpu_percent: float
    memory_percent: float
    username: Optional[str] = None
    create_time: Optional[str] = None


class SystemSnapshot(BaseModel):
    """Complete snapshot of the system state."""

    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    platform: str = Field(default_factory=lambda: platform.system())
    hostname: str = Field(default_factory=lambda: platform.node())
    cpu: CPUInfo
    memory: MemoryInfo
    disks: list[DiskInfo]
    network: NetworkInfo
    boot_time: str
    uptime_seconds: float


class SystemAlert(BaseModel):
    """Alert generated when a resource exceeds its threshold."""

    resource: str
    message: str
    current_value: float
    threshold: float
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class SystemController:
    """Controls and monitors the operating system via psutil.

    Provides real-time metrics, process management, and alerting
    based on configurable thresholds.
    """

    def __init__(self, config: Optional[OSControlConfig] = None) -> None:
        self._config = config or OSControlConfig()

    def get_cpu_info(self) -> CPUInfo:
        """Get current CPU usage information."""
        freq = psutil.cpu_freq()
        return CPUInfo(
            percent=psutil.cpu_percent(interval=0.1),
            count_physical=psutil.cpu_count(logical=False) or 1,
            count_logical=psutil.cpu_count(logical=True) or 1,
            frequency_mhz=freq.current if freq else None,
            per_cpu_percent=psutil.cpu_percent(interval=0.1, percpu=True),
        )

    def get_memory_info(self) -> MemoryInfo:
        """Get current memory usage information."""
        vm = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return MemoryInfo(
            total_bytes=vm.total,
            available_bytes=vm.available,
            used_bytes=vm.used,
            percent=vm.percent,
            swap_total_bytes=swap.total,
            swap_used_bytes=swap.used,
            swap_percent=swap.percent,
        )

    def get_disk_info(self) -> list[DiskInfo]:
        """Get disk usage for all mounted partitions."""
        disks: list[DiskInfo] = []
        for partition in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                disks.append(
                    DiskInfo(
                        device=partition.device,
                        mountpoint=partition.mountpoint,
                        filesystem=partition.fstype,
                        total_bytes=usage.total,
                        used_bytes=usage.used,
                        free_bytes=usage.free,
                        percent=usage.percent,
                    )
                )
            except PermissionError:
                logger.debug("Permission denied for partition %s", partition.device)
        return disks

    def get_network_info(self) -> NetworkInfo:
        """Get network I/O statistics and interface addresses."""
        counters = psutil.net_io_counters()
        addrs = psutil.net_if_addrs()

        interfaces: dict[str, list[str]] = {}
        for iface, addr_list in addrs.items():
            interfaces[iface] = [addr.address for addr in addr_list]

        return NetworkInfo(
            bytes_sent=counters.bytes_sent if counters else 0,
            bytes_recv=counters.bytes_recv if counters else 0,
            packets_sent=counters.packets_sent if counters else 0,
            packets_recv=counters.packets_recv if counters else 0,
            interfaces=interfaces,
        )

    def get_system_snapshot(self) -> SystemSnapshot:
        """Get a complete snapshot of the current system state."""
        boot = datetime.fromtimestamp(psutil.boot_time())
        uptime = (datetime.utcnow() - boot).total_seconds()

        return SystemSnapshot(
            cpu=self.get_cpu_info(),
            memory=self.get_memory_info(),
            disks=self.get_disk_info(),
            network=self.get_network_info(),
            boot_time=boot.isoformat(),
            uptime_seconds=uptime,
        )

    def list_processes(
        self,
        sort_by: str = "cpu_percent",
        limit: int = 20,
    ) -> list[ProcessInfo]:
        """List running processes sorted by the given attribute.

        Args:
            sort_by: Attribute to sort by (cpu_percent, memory_percent, name).
            limit: Maximum number of processes to return.

        Returns:
            Sorted list of ProcessInfo objects.
        """
        procs: list[ProcessInfo] = []
        for proc in psutil.process_iter(
            ["pid", "name", "status", "cpu_percent", "memory_percent", "username", "create_time"]
        ):
            try:
                info = proc.info
                create_time = None
                if info.get("create_time"):
                    create_time = datetime.fromtimestamp(info["create_time"]).isoformat()
                procs.append(
                    ProcessInfo(
                        pid=info["pid"],
                        name=info.get("name", ""),
                        status=info.get("status", ""),
                        cpu_percent=info.get("cpu_percent", 0.0) or 0.0,
                        memory_percent=info.get("memory_percent", 0.0) or 0.0,
                        username=info.get("username"),
                        create_time=create_time,
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        procs.sort(key=lambda p: getattr(p, sort_by, 0.0), reverse=True)
        return procs[:limit]

    def get_process_detail(self, pid: int) -> Optional[ProcessInfo]:
        """Get detailed information about a specific process.

        Args:
            pid: Process ID.

        Returns:
            ProcessInfo if the process exists, None otherwise.
        """
        try:
            proc = psutil.Process(pid)
            info = proc.as_dict(
                attrs=["pid", "name", "status", "cpu_percent", "memory_percent", "username",
                       "create_time"]
            )
            create_time = None
            if info.get("create_time"):
                create_time = datetime.fromtimestamp(info["create_time"]).isoformat()
            return ProcessInfo(
                pid=info["pid"],
                name=info.get("name", ""),
                status=info.get("status", ""),
                cpu_percent=info.get("cpu_percent", 0.0) or 0.0,
                memory_percent=info.get("memory_percent", 0.0) or 0.0,
                username=info.get("username"),
                create_time=create_time,
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return None

    def kill_process(self, pid: int) -> bool:
        """Terminate a process by PID.

        Args:
            pid: Process ID to terminate.

        Returns:
            True if process was terminated, False otherwise.
        """
        try:
            proc = psutil.Process(pid)
            proc.terminate()
            proc.wait(timeout=5)
            logger.info("Terminated process %d (%s)", pid, proc.name())
            return True
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.TimeoutExpired) as e:
            logger.warning("Failed to terminate process %d: %s", pid, e)
            return False

    def check_alerts(self) -> list[SystemAlert]:
        """Check current system metrics against configured thresholds.

        Returns:
            List of alerts for any metrics exceeding thresholds.
        """
        alerts: list[SystemAlert] = []

        cpu_pct = psutil.cpu_percent(interval=0.1)
        if cpu_pct > self._config.cpu_alert_threshold:
            alerts.append(
                SystemAlert(
                    resource="cpu",
                    message=f"CPU usage is {cpu_pct:.1f}% (threshold: "
                    f"{self._config.cpu_alert_threshold:.1f}%)",
                    current_value=cpu_pct,
                    threshold=self._config.cpu_alert_threshold,
                )
            )

        mem = psutil.virtual_memory()
        if mem.percent > self._config.memory_alert_threshold:
            alerts.append(
                SystemAlert(
                    resource="memory",
                    message=f"Memory usage is {mem.percent:.1f}% (threshold: "
                    f"{self._config.memory_alert_threshold:.1f}%)",
                    current_value=mem.percent,
                    threshold=self._config.memory_alert_threshold,
                )
            )

        for partition in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                if usage.percent > self._config.disk_alert_threshold:
                    alerts.append(
                        SystemAlert(
                            resource=f"disk:{partition.mountpoint}",
                            message=f"Disk usage at {partition.mountpoint} is "
                            f"{usage.percent:.1f}% (threshold: "
                            f"{self._config.disk_alert_threshold:.1f}%)",
                            current_value=usage.percent,
                            threshold=self._config.disk_alert_threshold,
                        )
                    )
            except PermissionError:
                continue

        return alerts
