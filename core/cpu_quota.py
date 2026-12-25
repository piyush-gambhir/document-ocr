"""CPU limit of the current container, for sizing the OCR thread pools.

ONNX Runtime starts one thread per physical host core. It does not see a cgroup
CPU quota (``docker --cpus``, Compose ``cpus``, Kubernetes limits), so in a
container the extra threads busy-wait and the kernel then throttles all of them.
"""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath

_PROC_CGROUP = Path("/proc/self/cgroup")
_CGROUP_ROOT = Path("/sys/fs/cgroup")
_CPU_ROOT = Path("/sys/devices/system/cpu")


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="ascii")
    except (OSError, ValueError):
        return ""


def _ratio(quota: str, period: str) -> float | None:
    """CPUs granted by a quota/period pair; None for "max", -1 or bad values."""
    try:
        quota_us, period_us = int(quota), int(period)
    except ValueError:
        return None
    return quota_us / period_us if quota_us > 0 and period_us > 0 else None


def _v2_quota(group: Path) -> float | None:
    fields = _read(group / "cpu.max").split()
    return _ratio(*fields) if len(fields) == 2 else None


def _v1_quota(group: Path) -> float | None:
    return _ratio(_read(group / "cpu.cfs_quota_us"), _read(group / "cpu.cfs_period_us"))


def cpu_quota(proc_cgroup: Path = _PROC_CGROUP, root: Path = _CGROUP_ROOT) -> float | None:
    """Tightest CPU quota on this process, in CPUs, or None when there is none.

    A parent group's quota also binds its children, so every ancestor counts.
    Inside a container the listed path may not exist under the mount; the walk
    then still ends at the mount root, which is the container's own group.
    """
    quotas = []
    for line in _read(proc_cgroup).splitlines():
        fields = line.split(":", 2)  # hierarchy:controllers:path
        if len(fields) != 3:
            continue
        _, controllers, name = fields
        if not controllers:
            mounts, read_quota = [root], _v2_quota
        elif "cpu" in controllers.split(","):
            mounts, read_quota = [root / "cpu", root / controllers], _v1_quota
        else:
            continue
        path = PurePosixPath(name.lstrip("/"))
        # A group outside the cgroup namespace is listed as "/../x"; only the root is visible.
        groups = [PurePosixPath()] if ".." in path.parts else [path, *path.parents]
        quotas += [read_quota(mount / group) for mount in mounts for group in groups]
    return min((quota for quota in quotas if quota is not None), default=None)


def _physical_cores(cpu_root: Path = _CPU_ROOT) -> int:
    """Physical host cores, ONNX Runtime's default pool size; 0 when unknown."""
    return len({_read(path) for path in cpu_root.glob("cpu[0-9]*/topology/thread_siblings_list")} - {""})


def quota_threads() -> int | None:
    """Threads that fit the CPU quota, or None to keep ONNX Runtime's default.

    Returns a value only when it is below that default, so a quota never adds
    threads. Fractional quotas round down: a thread the quota cannot keep
    running costs more in waiting than it adds.
    """
    quota = cpu_quota()
    if quota is None:
        return None
    threads = max(1, min(int(quota), os.process_cpu_count() or 1))
    return threads if threads < _physical_cores() else None
