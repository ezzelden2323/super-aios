"""Tests for the OS Control module."""

from super_aios.os_control.system import SystemController


def test_cpu_info() -> None:
    ctrl = SystemController()
    info = ctrl.get_cpu_info()
    assert info.count_logical >= 1
    assert info.count_physical >= 1
    assert 0 <= info.percent <= 100


def test_memory_info() -> None:
    ctrl = SystemController()
    info = ctrl.get_memory_info()
    assert info.total_bytes > 0
    assert info.available_bytes > 0
    assert 0 <= info.percent <= 100


def test_disk_info() -> None:
    ctrl = SystemController()
    disks = ctrl.get_disk_info()
    assert isinstance(disks, list)
    if disks:
        assert disks[0].total_bytes > 0


def test_network_info() -> None:
    ctrl = SystemController()
    info = ctrl.get_network_info()
    assert info.bytes_sent >= 0
    assert info.bytes_recv >= 0


def test_system_snapshot() -> None:
    ctrl = SystemController()
    snapshot = ctrl.get_system_snapshot()
    assert snapshot.platform != ""
    assert snapshot.cpu.count_logical >= 1
    assert snapshot.memory.total_bytes > 0


def test_list_processes() -> None:
    ctrl = SystemController()
    procs = ctrl.list_processes(limit=5)
    assert isinstance(procs, list)
    assert len(procs) <= 5


def test_check_alerts() -> None:
    ctrl = SystemController()
    alerts = ctrl.check_alerts()
    assert isinstance(alerts, list)
