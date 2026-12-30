"""Advisory RAM budget for this host. Loopback does not establish daemon identity."""

import os
import re
import sys
from pathlib import Path


def host_memory_budget() -> int | None:
    """Bytes for initial setup suggestions only. Unknown is distinct from exhausted."""
    try:
        if sys.platform == "darwin":
            # No portable available or Metal counter. Unified memory is shared.
            pages, size = os.sysconf("SC_PHYS_PAGES"), os.sysconf("SC_PAGE_SIZE")
            return pages * size * 3 // 4 if pages > 0 and size > 0 else None
        if sys.platform == "linux":
            return _linux_budget()
        if sys.platform == "win32":
            return _windows_budget()
    except OSError, ValueError, ImportError, AttributeError, KeyError:
        return None
    return None


def _linux_budget():
    info = Path("/proc/meminfo").read_text("ascii")
    kb = dict(re.findall(r"^(MemTotal|MemAvailable): +([0-9]+) kB$", info, re.M))
    total, available = int(kb["MemTotal"]) * 1024, int(kb["MemAvailable"]) * 1024
    if not total or available > total:
        return None
    # Ignore unrelated legacy controllers, never a competing v1 memory hierarchy.
    root, node = Path("/sys/fs/cgroup"), None
    for row in Path("/proc/self/cgroup").read_text("ascii").splitlines():
        hierarchy, controllers, group = row.split(":", 2)
        if not hierarchy.isdecimal() or not group.startswith("/") or group.startswith("//"):
            return None
        if hierarchy == "0":
            if controllers or node is not None or ".." in group.split("/"):
                return None
            node = root / group[1:]
        elif not controllers or "memory" in controllers.split(","):
            return None
    if node is None or "memory" not in (root / "cgroup.controllers").read_text("ascii").split():
        return None
    budget = min(total * 3 // 4, available)
    while True:
        try:
            maximum = (node / "memory.max").read_text("ascii").strip()
        except FileNotFoundError:
            if node == root:  # The actual hierarchy root has no memory limits.
                return budget
            # A parent can enforce a cap without delegating the controller.
            if (
                not node.is_dir()
                or "memory" in (node / "cgroup.controllers").read_text("ascii").split()
            ):
                return None
            node = node.parent
            continue
        for limit in (maximum, (node / "memory.high").read_text("ascii").strip()):
            if limit != "max":
                current = (node / "memory.current").read_text("ascii").strip()
                if not limit.isdecimal() or not current.isdecimal():
                    return None
                budget = min(budget, int(limit) * 3 // 4, max(0, int(limit) - int(current)))
        if node == root:
            return budget
        node = node.parent


def _windows_budget():
    import ctypes as c

    if c.sizeof(c.c_void_p) != 8:
        return None

    class MemoryStatus(c.Structure):
        _fields_ = [
            ("length", c.c_uint32),
            ("load", c.c_uint32),
            ("total", c.c_uint64),
            ("available", c.c_uint64),
            ("pagefile_and_virtual", c.c_uint64 * 5),
        ]

    kernel = c.WinDLL("kernel32")
    member = kernel.IsProcessInJob
    member.argtypes = [c.c_void_p, c.c_void_p, c.POINTER(c.c_int32)]
    member.restype = c.c_int32
    in_job = c.c_int32()
    if not member(c.c_void_p(-1), None, c.byref(in_job)):
        return None
    if in_job.value:
        # JobObjectExtendedLimitInformation for the immediate Job only.
        class Limits(c.Structure):
            _fields_ = [
                ("times", c.c_int64 * 2),
                ("flags", c.c_uint32),
                ("working_set", c.c_size_t * 2),
                ("processes", c.c_uint32),
                ("affinity", c.c_size_t),
                ("priority_and_scheduling", c.c_uint32 * 2),
                ("io", c.c_uint64 * 6),
                ("process_memory", c.c_size_t),
                ("job_memory", c.c_size_t),
                ("peaks", c.c_size_t * 2),
            ]

        query = kernel.QueryInformationJobObject
        query.argtypes = [
            c.c_void_p,
            c.c_int32,
            c.POINTER(Limits),
            c.c_uint32,
            c.POINTER(c.c_uint32),
        ]
        query.restype = c.c_int32
        limits, length = Limits(), c.c_uint32()
        if not query(None, 9, c.byref(limits), c.sizeof(limits), c.byref(length)):
            return None
        # Allow only exception, breakaway and kill-on-close flags. None cap memory.
        launcher_flags = 0x0400 | 0x0800 | 0x1000 | 0x2000
        if length.value != c.sizeof(limits) or limits.flags & ~launcher_flags:
            return None
        if limits.process_memory or limits.job_memory:
            return None

    read = kernel.GlobalMemoryStatusEx
    read.argtypes = [c.POINTER(MemoryStatus)]
    read.restype = c.c_int32
    status = MemoryStatus(c.sizeof(MemoryStatus))
    if not read(c.byref(status)) or not status.total or status.available > status.total:
        return None
    return min(status.total * 3 // 4, status.available)


def _positive(value):
    return type(value) is int and 0 < value < 2**53


def sizing_budget(base_url, running):
    # Estimate only the standard endpoint. A forwarded daemon may live elsewhere.
    if base_url not in (
        "http://127.0.0.1:11434/api",
        "http://localhost:11434/api",
        "http://[::1]:11434/api",
    ):
        return None
    if type(running) is not dict or type(running.get("models")) is not list:
        return None
    budget = host_memory_budget()
    if budget is not None and sys.platform == "darwin":
        # Only the Mac estimate uses total RAM. Other OS counters already reflect pressure.
        for row in running["models"]:
            if type(row) is not dict or not _positive(row.get("size")):
                return None
            budget -= row["size"]
    return budget


def model_advice(details, weights, budget, running, model_id, digest, configured):
    info = details.get("model_info", {})
    result = {
        "parameter_count": info.get("general.parameter_count"),
        "memory_fit": "unknown",
        "supports_thinking": "thinking" in details["capabilities"],
    }
    prefix = str(info.get("general.architecture")) + "."
    window = info.get(prefix + "context_length")
    # Use the configured allocation or a typical cold context for suggestions.
    target = configured or min(32_000, window or 32_000)
    if window and target > window:
        return result
    rows = running.get("models") if type(running) is dict else None
    if type(rows) is not list:
        return result
    matches = [row for row in rows if type(row) is dict and row.get("name") == model_id]
    if matches:
        # Never charge an already loaded model twice, or reuse evidence for a new revision.
        row = matches[0]
        size, tokens = row.get("size"), row.get("context_length")
        if (
            len(matches) == 1
            and row.get("digest") == digest
            and _positive(size)
            and _positive(tokens)
            and tokens >= target
        ):
            vram = row.get("size_vram")
            result["memory_fit"] = "accelerated" if _positive(vram) and vram == size else "loaded"
        return result
    layers = info.get(prefix + "block_count")
    width = info.get(prefix + "embedding_length")
    if budget is None or not _positive(weights) or not (layers and width and window):
        return result
    # FP16 keys and values. Prefer declared dimensions and otherwise estimate
    # from grouped attention, falling back to full width if unavailable.
    k = info.get(prefix + "attention.key_length")
    v = info.get(prefix + "attention.value_length")
    heads = info.get(prefix + "attention.head_count")
    kv = info.get(prefix + "attention.head_count_kv")
    if kv and k and v:
        elements = (k + v) * kv
    elif heads and kv and kv <= heads and width % heads == 0:
        elements = ((k or width // heads) + (v or width // heads)) * kv
    else:
        elements = 2 * width
    required = weights + 2 * layers * elements * target
    result["memory_fit"] = "estimated" if required <= budget else "tight"
    return result
