"""Check the Ollama RAM estimate inside disposable Windows jobs."""

import ctypes as c
import runpy
import struct
import subprocess
import sys
from ctypes.wintypes import BOOL, DWORD, HANDLE
from pathlib import Path

KILL_ON_CLOSE, JOB_MEMORY = 0x2000, 0x0200
LIMIT = 256 * 1024**2
EXTENDED = 9  # JobObjectExtendedLimitInformation
Limits = c.c_uint64 * 18  # Win64 JOBOBJECT_EXTENDED_LIMIT_INFORMATION, 144 bytes
FIELDS = struct.Struct("<16xI92xQQ")  # Flags at 16, process and Job memory caps at 112 and 120.


def checked(value):
    if not value:
        raise c.WinError(c.get_last_error())
    return value


def observe(kernel):
    mode = sys.stdin.buffer.read()
    member = BOOL()
    checked(kernel.IsProcessInJob(HANDLE(-1), None, c.byref(member)))
    source = Path(__file__).resolve().parents[1] / "provider.ollama/ollama_provider/sizing.py"
    budget = runpy.run_path(str(source))["host_memory_budget"]()
    if mode == b"inherited":
        # The runner may have a restrictive Job which we cannot inspect or modify.
        print("Inherited Job", bool(member.value), "budget known", budget is not None)
        if budget is None:
            assert member.value
            return
    else:
        assert member.value and mode in (b"launcher", b"limited")
        limits, length = Limits(), DWORD()
        checked(
            kernel.QueryInformationJobObject(
                None, EXTENDED, limits, c.sizeof(limits), c.byref(length)
            )
        )
        assert length.value == c.sizeof(limits)
        flags, process_limit, job_limit = FIELDS.unpack_from(limits)
        assert not process_limit
        if mode == b"limited":
            assert flags == (KILL_ON_CLOSE | JOB_MEMORY) and job_limit == LIMIT
            assert budget is None
            print("Memory-limited Job returned unknown")
            return
        assert flags == KILL_ON_CLOSE and not job_limit
    status = (c.c_uint64 * 8)(64)  # MEMORYSTATUSEX
    checked(kernel.GlobalMemoryStatusEx(status))
    assert type(budget) is int and 0 < budget <= status[1] * 3 // 4
    print(mode.decode(), "budget within physical RAM bound")


def probe(kernel):
    command = [sys.executable, "-ISB", __file__, "observe"]
    subprocess.run(command, input=b"inherited", check=True, timeout=15)
    for mode, flags, limit in (
        (b"launcher", KILL_ON_CLOSE, 0),
        (b"limited", KILL_ON_CLOSE | JOB_MEMORY, LIMIT),
    ):
        job = checked(kernel.CreateJobObjectW(None, None))
        try:
            limits = Limits()
            FIELDS.pack_into(limits, 0, flags, 0, limit)
            checked(kernel.SetInformationJobObject(job, EXTENDED, limits, c.sizeof(limits)))
            with subprocess.Popen(command, stdin=subprocess.PIPE) as child:
                try:
                    # Only this exact child waits for assignment. No PID lookup or breakaway.
                    checked(kernel.AssignProcessToJobObject(job, int(child._handle)))
                    child.communicate(mode, timeout=15)
                    assert child.returncode == 0
                finally:
                    if child.poll() is None:
                        child.kill()
        finally:
            checked(kernel.CloseHandle(job))


if __name__ == "__main__":
    if not __debug__ or sys.platform != "win32" or c.sizeof(HANDLE) != 8:
        raise SystemExit("Requires Win64 with assertions enabled")
    kernel = c.WinDLL("kernel32", use_last_error=True)
    for name, result, args in (
        ("CreateJobObjectW", HANDLE, [HANDLE, c.c_wchar_p]),
        ("SetInformationJobObject", BOOL, [HANDLE, c.c_int, HANDLE, DWORD]),
        ("AssignProcessToJobObject", BOOL, [HANDLE, HANDLE]),
        ("IsProcessInJob", BOOL, [HANDLE, HANDLE, c.POINTER(BOOL)]),
        ("QueryInformationJobObject", BOOL, [HANDLE, c.c_int, HANDLE, DWORD, c.POINTER(DWORD)]),
        ("GlobalMemoryStatusEx", BOOL, [HANDLE]),
        ("CloseHandle", BOOL, [HANDLE]),
    ):
        call = getattr(kernel, name)
        call.argtypes, call.restype = args, result
    (observe if sys.argv[1:] == ["observe"] else probe)(kernel)
