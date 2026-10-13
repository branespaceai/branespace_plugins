"""Disposable native test: duplicate an exact child handle, then kill its owner."""

import ctypes as c
import json
import subprocess
import sys
import threading
import time
from pathlib import Path


def api():
    kernel = c.WinDLL("kernel32", use_last_error=True)
    for name, args, result in (
        ("GetCurrentProcess", [], c.c_void_p),
        (
            "DuplicateHandle",
            [
                c.c_void_p,
                c.c_void_p,
                c.c_void_p,
                c.POINTER(c.c_void_p),
                c.c_uint32,
                c.c_int32,
                c.c_uint32,
            ],
            c.c_int32,
        ),
        ("WaitForSingleObject", [c.c_void_p, c.c_uint32], c.c_uint32),
        ("CloseHandle", [c.c_void_p], c.c_int32),
    ):
        function = getattr(kernel, name)
        function.argtypes, function.restype = args, result
    return kernel


def exercise_parent_death(root):
    import branespace
    import branespace_computer_local_windows

    source_roots = [
        str(Path(package.__file__).resolve().parent.parent)
        for package in (branespace, branespace_computer_local_windows)
    ]
    kernel = api()
    current = kernel.GetCurrentProcess()
    parent = c.c_void_p()
    assert kernel.DuplicateHandle(current, current, current, c.byref(parent), 0x40, True, 0)
    worker = None
    child = None
    captured = []
    try:
        worker = subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-B",
                str(Path(__file__).resolve()),
                str(parent.value),
                str(root),
                *source_roots,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            startupinfo=subprocess.STARTUPINFO(lpAttributeList={"handle_list": [parent.value]}),
        )
        reader = threading.Thread(
            target=lambda: captured.append(worker.stdout.readline()), daemon=True
        )
        reader.start()
        reader.join(5)
        assert not reader.is_alive(), "fixture did not publish its exact child handle"
        assert captured and captured[0], "fixture exited before its child handshake"
        child = json.loads(captured[0])["child_handle"]
        assert type(child) is int and child > 0
        assert kernel.WaitForSingleObject(child, 0) == 258
        worker.kill()  # Popen retains the exact worker process handle on Windows.
        worker.wait(timeout=3)
        assert kernel.WaitForSingleObject(child, 2000) == 0, "child survived owner job closure"
    finally:
        if worker is not None:
            if worker.poll() is None:
                worker.kill()
                worker.wait(timeout=3)
            worker.stdout.close()
            worker.stderr.close()
        if child is not None:
            assert kernel.CloseHandle(child)
        assert kernel.CloseHandle(parent)


def worker(parent_handle, root, source_roots):
    sys.path[:0] = source_roots
    from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
        COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID,
        ComputerExecutionRequest,
        render_windows_msvcrt_command_line,
    )
    from branespace_computer_local_windows.native import NativeApi, NativeAttempt

    request = ComputerExecutionRequest.from_payload(
        {
            "schema_version": 1,
            "executable": sys.executable,
            "arguments": ["-I", "-S", "-c", "import time; time.sleep(30)"],
            "cwd": root,
        },
        contract_id=COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID,
    )
    attempt = NativeAttempt(NativeApi())
    try:
        attempt.launch(
            executable=request.executable,
            cwd=request.cwd,
            before_create=lambda: None,
            command_line=render_windows_msvcrt_command_line(
                request, maximum_utf16_code_units=32767
            ),
        )
        kernel = api()
        destination = c.c_void_p()
        assert kernel.DuplicateHandle(
            kernel.GetCurrentProcess(),
            attempt.process,
            parent_handle,
            c.byref(destination),
            0x100000,
            False,
            0,
        )
        assert kernel.CloseHandle(parent_handle)
        print(json.dumps({"child_handle": destination.value}), flush=True)
        time.sleep(10)
    finally:
        attempt.close()


if __name__ == "__main__":
    worker(int(sys.argv[1]), sys.argv[2], sys.argv[3:])
