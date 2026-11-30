"""One CreateProcessW attempt with atomic job attachment and exact handles.

Job closure is cleanup, not a sandbox or a hostile-descendant guarantee.
No native library is loaded at module import.
"""

from __future__ import annotations

import ctypes as c
import sys
from contextlib import contextmanager

from .errors import WindowsLaunchFailed, WindowsNativeUnavailable

DWORD = c.c_uint32
BOOL = c.c_int32
HANDLE = c.c_void_p
SIZE = c.c_size_t


class SecurityAttributes(c.Structure):
    _fields_ = [("size", DWORD), ("descriptor", HANDLE), ("inherit", BOOL)]


class StartupInfo(c.Structure):
    _fields_ = [
        ("size", DWORD),
        ("reserved", HANDLE),
        ("desktop", HANDLE),
        ("title", HANDLE),
        ("x", DWORD),
        ("y", DWORD),
        ("x_size", DWORD),
        ("y_size", DWORD),
        ("x_chars", DWORD),
        ("y_chars", DWORD),
        ("fill", DWORD),
        ("flags", DWORD),
        ("show", c.c_uint16),
        ("reserved_size", c.c_uint16),
        ("reserved_data", HANDLE),
        ("stdin", HANDLE),
        ("stdout", HANDLE),
        ("stderr", HANDLE),
    ]


class StartupInfoEx(c.Structure):
    _fields_ = [("startup", StartupInfo), ("attributes", HANDLE)]


class ProcessInfo(c.Structure):
    _fields_ = [("process", HANDLE), ("thread", HANDLE), ("pid", DWORD), ("tid", DWORD)]


class BasicJobLimits(c.Structure):
    _fields_ = [
        ("process_time", c.c_int64),
        ("job_time", c.c_int64),
        ("flags", DWORD),
        ("minimum_working_set", SIZE),
        ("maximum_working_set", SIZE),
        ("active_processes", DWORD),
        ("affinity", SIZE),
        ("priority", DWORD),
        ("scheduling", DWORD),
    ]


class ExtendedJobLimits(c.Structure):
    _fields_ = [
        ("basic", BasicJobLimits),
        ("io", c.c_uint64 * 6),
        ("process_memory", SIZE),
        ("job_memory", SIZE),
        ("peak_process_memory", SIZE),
        ("peak_job_memory", SIZE),
    ]


class NativeApi:
    def __init__(self):
        if sys.platform != "win32" or c.sizeof(HANDLE) != 8:
            raise WindowsNativeUnavailable()
        kernel = c.WinDLL("kernel32", use_last_error=True)
        self.last_error = c.get_last_error
        declarations = (
            ("close", "CloseHandle", [HANDLE], BOOL),
            (
                "create_pipe",
                "CreatePipe",
                [c.POINTER(HANDLE), c.POINTER(HANDLE), c.POINTER(SecurityAttributes), DWORD],
                BOOL,
            ),
            ("set_handle", "SetHandleInformation", [HANDLE, DWORD, DWORD], BOOL),
            ("create_job", "CreateJobObjectW", [HANDLE, c.c_wchar_p], HANDLE),
            ("set_job", "SetInformationJobObject", [HANDLE, c.c_int32, HANDLE, DWORD], BOOL),
            ("terminate_job", "TerminateJobObject", [HANDLE, DWORD], BOOL),
            (
                "init_attributes",
                "InitializeProcThreadAttributeList",
                [HANDLE, DWORD, DWORD, c.POINTER(SIZE)],
                BOOL,
            ),
            (
                "update_attributes",
                "UpdateProcThreadAttribute",
                [HANDLE, DWORD, SIZE, HANDLE, SIZE, HANDLE, HANDLE],
                BOOL,
            ),
            ("delete_attributes", "DeleteProcThreadAttributeList", [HANDLE], None),
            (
                "create_process",
                "CreateProcessW",
                [
                    c.c_wchar_p,
                    HANDLE,
                    HANDLE,
                    HANDLE,
                    BOOL,
                    DWORD,
                    HANDLE,
                    c.c_wchar_p,
                    c.POINTER(StartupInfoEx),
                    c.POINTER(ProcessInfo),
                ],
                BOOL,
            ),
            ("wait", "WaitForSingleObject", [HANDLE, DWORD], DWORD),
            ("exit_code", "GetExitCodeProcess", [HANDLE, c.POINTER(DWORD)], BOOL),
            (
                "peek",
                "PeekNamedPipe",
                [HANDLE, HANDLE, DWORD, HANDLE, c.POINTER(DWORD), HANDLE],
                BOOL,
            ),
            ("read", "ReadFile", [HANDLE, HANDLE, DWORD, c.POINTER(DWORD), HANDLE], BOOL),
            ("windows_directory", "GetWindowsDirectoryW", [c.c_wchar_p, DWORD], DWORD),
            ("system_directory", "GetSystemDirectoryW", [c.c_wchar_p, DWORD], DWORD),
        )
        for alias, name, args, result in declarations:
            function = getattr(kernel, name)
            function.argtypes, function.restype = args, result
            setattr(self, alias, function)

    def directory(self, function):
        buffer = c.create_unicode_buffer(4096)
        size = function(buffer, len(buffer))
        if not 0 < size < len(buffer):
            raise WindowsNativeUnavailable()
        return buffer.value

    def environment(self):
        # Do not inherit the supervisor's credentials or caller-controlled PATH.
        windows = self.directory(self.windows_directory)
        system = self.directory(self.system_directory)
        values = {"SystemRoot": windows, "WINDIR": windows, "PATH": system}
        return c.create_unicode_buffer(
            "\x00".join(
                f"{key}={value}"
                for key, value in sorted(values.items(), key=lambda v: v[0].upper())
            )
            + "\x00\x00"
        )

    @contextmanager
    def attributes(self, child_handles, job):
        size = SIZE()
        if self.init_attributes(None, 2, 0, c.byref(size)):
            raise WindowsNativeUnavailable()
        if self.last_error() != 122 or not 0 < size.value <= 65536:
            raise WindowsNativeUnavailable()
        buffer = c.create_string_buffer(size.value)
        if not self.init_attributes(buffer, 2, 0, c.byref(size)):
            raise WindowsNativeUnavailable()
        try:
            handles = (HANDLE * 3)(*child_handles)
            jobs = (HANDLE * 1)(job)
            for key, value in ((0x20002, handles), (0x2000D, jobs)):
                if not self.update_attributes(buffer, 0, key, value, c.sizeof(value), None, None):
                    raise WindowsNativeUnavailable()
            yield buffer
        finally:
            self.delete_attributes(buffer)

    def poll(self, process):
        status = self.wait(process, 0)
        if status == 258:
            return None
        if status != 0:
            raise WindowsNativeUnavailable()
        code = DWORD()
        if not self.exit_code(process, c.byref(code)):
            raise WindowsNativeUnavailable()
        return code.value  # 259 is a valid exit code after the handle is signalled.

    def read_available(self, pipe, maximum):
        available = DWORD()
        if not self.peek(pipe, None, 0, None, c.byref(available), None):
            if self.last_error() == 109:
                return b"", True
            raise WindowsNativeUnavailable()
        if not available.value:
            return b"", False
        amount = min(available.value, maximum)
        buffer, read = c.create_string_buffer(amount), DWORD()
        if not self.read(pipe, buffer, amount, c.byref(read), None) or not 0 < read.value <= amount:
            raise WindowsNativeUnavailable()
        return buffer.raw[: read.value], False


class NativeAttempt:
    """Retain all live handles; never rediscover a child by numeric PID."""

    def __init__(self, api):
        self.api = api
        self.handles = set()
        self.job = self.process = self.stdout = self.stderr = None
        self.process_info = ProcessInfo()
        self.creation_entered = False

    def retain(self, handle):
        if not handle or handle == HANDLE(-1).value or handle in self.handles:
            raise WindowsNativeUnavailable()
        self.handles.add(handle)
        return handle

    def release(self, handle):
        if handle not in self.handles or not self.api.close(handle):
            raise WindowsNativeUnavailable()
        self.handles.remove(handle)

    def pipe(self, *, parent_reads):
        read, write = HANDLE(), HANDLE()
        attributes = SecurityAttributes(size=c.sizeof(SecurityAttributes), inherit=1)
        if not self.api.create_pipe(c.byref(read), c.byref(write), c.byref(attributes), 65536):
            raise WindowsNativeUnavailable()
        pair = self.retain(read.value), self.retain(write.value)
        if not self.api.set_handle(pair[0 if parent_reads else 1], 1, 0):
            raise WindowsNativeUnavailable()
        return pair

    def prepare_handles(self):
        self.job = self.retain(self.api.create_job(None, None))
        limits = ExtendedJobLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.api.set_job(self.job, 9, c.byref(limits), c.sizeof(limits)):
            raise WindowsNativeUnavailable()
        stdin, stdin_writer = self.pipe(parent_reads=False)
        self.stdout, stdout_writer = self.pipe(parent_reads=True)
        self.stderr, stderr_writer = self.pipe(parent_reads=True)
        self.release(stdin_writer)  # EOF stdin from the first instruction.
        return stdin, stdout_writer, stderr_writer

    def launch(self, *, executable, command_line, cwd, before_create):
        child_handles = self.prepare_handles()
        environment = self.api.environment()
        command = c.create_unicode_buffer(command_line)
        with self.api.attributes(child_handles, self.job) as attributes:
            startup = StartupInfoEx()
            startup.startup.size = c.sizeof(startup)
            startup.startup.flags = 0x100
            startup.startup.stdin, startup.startup.stdout, startup.startup.stderr = child_handles
            startup.attributes = c.addressof(attributes)
            info = self.process_info
            before_create()
            self.creation_entered = True
            try:
                success = self.api.create_process(
                    executable,
                    command,
                    None,
                    None,
                    True,
                    0x08080400,
                    environment,
                    cwd,
                    c.byref(startup),
                    c.byref(info),
                )
            finally:
                self.adopt_process_handles()
            if not success:
                if info.process or info.thread:
                    raise WindowsNativeUnavailable()
                raise WindowsLaunchFailed()
            if not self.process or not info.thread:
                raise WindowsNativeUnavailable()
            self.release(info.thread)
            info.thread = None
        for handle in child_handles:
            self.release(handle)

    def terminate(self):
        if not self.job or not self.api.terminate_job(self.job, 1):
            raise WindowsNativeUnavailable()

    def adopt_process_handles(self):
        # The API writes into retained storage, so interrupted creation still
        # has an owner. No PID search or second CreateProcess attempt is needed.
        info = self.process_info
        if info.process and self.process is None:
            self.process = self.retain(info.process)
        if info.thread and info.thread not in self.handles:
            self.retain(info.thread)

    def close(self):
        failed = False
        try:
            self.adopt_process_handles()
        except Exception:
            failed = True
        # Kill-on-close covers parent death too: no job handle is inherited.
        if self.job in self.handles:
            try:
                self.release(self.job)
            except Exception:
                failed = True
        try:
            if self.process in self.handles and self.api.wait(self.process, 2000) != 0:
                failed = True
        except Exception:
            failed = True
        for handle in tuple(self.handles):
            try:
                self.release(handle)
            except Exception:
                failed = True
        if failed:
            raise WindowsNativeUnavailable()


def check_launch_primitives():
    """Prepare private handles and both process attributes without creating a process."""
    attempt = NativeAttempt(NativeApi())
    try:
        handles = attempt.prepare_handles()
        with attempt.api.attributes(handles, attempt.job):
            pass
    finally:
        attempt.close()
