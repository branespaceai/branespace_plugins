import ctypes
import os
import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from ollama_provider.protocol import retained_model_details
from ollama_provider.sizing import host_memory_budget, model_advice, sizing_budget


class HostBudgetTests(unittest.TestCase):
    def test_mac_total_only_and_unavailable_counters(self):
        with (
            patch.object(sys, "platform", "darwin"),
            patch.object(os, "sysconf", create=True) as read,
        ):
            read.side_effect = [2**20, 16384, -1, -1, OSError()]
            self.assertEqual(host_memory_budget(), 12 * 1024**3)
            self.assertIsNone(host_memory_budget())
            self.assertIsNone(host_memory_budget())

    def test_unknown_platform(self):
        with patch.object(sys, "platform", "unknown"):
            self.assertIsNone(host_memory_budget())

    def test_windows_available_limit_and_unknown_job(self):
        def counters(pointer):
            fields = ctypes.cast(pointer, ctypes.POINTER(ctypes.c_uint64))
            self.assertEqual(fields[0], 64)
            fields[1], fields[2] = 8 * 1024**3, available
            return 1

        def job(handle, unused, pointer):
            ctypes.cast(pointer, ctypes.POINTER(ctypes.c_int))[0] = assigned
            return 1

        with (
            patch.object(sys, "platform", "win32"),
            patch.object(ctypes, "WinDLL", create=True) as dll,
        ):
            kernel = dll.return_value
            kernel.IsProcessInJob.side_effect = job
            kernel.GlobalMemoryStatusEx.side_effect = counters
            assigned = 0
            for available, expected in (
                (7 * 1024**3, 6 * 1024**3),
                (1024, 1024),
                (0, 0),
                (2**34, None),
            ):
                self.assertEqual(host_memory_budget(), expected, available)
            kernel.QueryInformationJobObject.assert_not_called()
            available, assigned = 4096, 1
            kernel.QueryInformationJobObject.return_value = 0
            self.assertIsNone(host_memory_budget())
            assigned = 0
            kernel.GlobalMemoryStatusEx.side_effect = None
            kernel.GlobalMemoryStatusEx.return_value = 0
            self.assertIsNone(host_memory_budget())

    def test_windows_only_verified_unlimited_job(self):
        def query(job, kind, limits, size, written):
            self.assertIsNone(job)
            self.assertEqual((kind, size), (9, 144))
            # Independent Win64 offsets for LimitFlags, ProcessMemoryLimit, JobMemoryLimit.
            buffer = ctypes.cast(limits, ctypes.POINTER(ctypes.c_ubyte * size)).contents
            struct.pack_into("<I", buffer, 16, flags)
            struct.pack_into("<QQ", buffer, 112, process_limit, job_limit)
            ctypes.cast(written, ctypes.POINTER(ctypes.c_uint32))[0] = length
            return succeeded

        def job(handle, unused, pointer):
            ctypes.cast(pointer, ctypes.POINTER(ctypes.c_int))[0] = 1
            return 1

        def counters(pointer):
            fields = ctypes.cast(pointer, ctypes.POINTER(ctypes.c_uint64))
            fields[1], fields[2] = 8192, 8192
            return 1

        with (
            patch.object(sys, "platform", "win32"),
            patch.object(ctypes, "WinDLL", create=True) as dll,
        ):
            kernel = dll.return_value
            kernel.IsProcessInJob.side_effect = job
            kernel.QueryInformationJobObject.side_effect = query
            kernel.GlobalMemoryStatusEx.side_effect = counters
            succeeded, length, process_limit, job_limit = 1, 144, 0, 0
            launcher_flags = (0, 0x2000, 0x0400, 0x0800, 0x1000, 0x2C00)
            for flags in launcher_flags:
                with self.subTest(flags=hex(flags)):
                    self.assertEqual(host_memory_budget(), 6144)
            for flags in (0x100, 0x200, 0x2100, 1, 0x2C01, 0x1200, 0x8000, 0x80000000):
                with self.subTest(flags=hex(flags)):
                    self.assertIsNone(host_memory_budget())
            flags = 0x2000
            for process_limit, job_limit in ((4096, 0), (0, 4096)):
                with self.subTest(process_limit=process_limit, job_limit=job_limit):
                    self.assertIsNone(host_memory_budget())
            job_limit, length = 0, 143
            self.assertIsNone(host_memory_budget())
            length, succeeded = 144, 0
            self.assertIsNone(host_memory_budget())
            self.assertEqual(kernel.GlobalMemoryStatusEx.call_count, len(launcher_flags))
            for api, argc in (
                (kernel.IsProcessInJob, 3),
                (kernel.QueryInformationJobObject, 5),
                (kernel.GlobalMemoryStatusEx, 1),
            ):
                self.assertEqual(len(api.argtypes), argc)
                self.assertIs(api.restype, ctypes.c_int32)

    def test_linux_visible_limits_and_pressure(self):
        root = "/sys/fs/cgroup"
        files = {
            "/proc/meminfo": "MemTotal:       16384 kB\nMemAvailable:    14336 kB\n",
            "/proc/self/cgroup": "0::/\n",
            root + "/cgroup.controllers": "cpu memory io\n",
            root + "/parent/memory.max": "4096",
            root + "/parent/memory.high": "max",
            root + "/parent/memory.current": "0",
            root + "/parent/leaf/memory.max": "max",
            root + "/parent/leaf/memory.high": "max",
        }

        def read(path, encoding):
            if path.as_posix() not in files:
                raise FileNotFoundError
            return files[path.as_posix()]

        with (
            patch.object(sys, "platform", "linux"),
            patch.object(Path, "read_text", read),
            patch.object(Path, "is_dir", return_value=True) as directory,
        ):
            self.assertEqual(host_memory_budget(), 12 * 1024**2)
            files["/proc/meminfo"] = "MemTotal: 16384 kB\nMemAvailable: 32 kB\n"
            self.assertEqual(host_memory_budget(), 32768)
            files["/proc/self/cgroup"] = "0::/parent/leaf\n"
            self.assertEqual(host_memory_budget(), 3072)
            files["/proc/self/cgroup"] = "1:cpu,cpuacct:/x\n0::/parent/leaf\n2:name=systemd:/x\n"
            del files[root + "/parent/leaf/memory.max"]
            del files[root + "/parent/leaf/memory.high"]
            files[root + "/parent/leaf/cgroup.controllers"] = "cpu io"
            self.assertEqual(host_memory_budget(), 3072)
            directory.return_value = False
            self.assertIsNone(host_memory_budget())
            directory.return_value = True
            files[root + "/parent/leaf/cgroup.controllers"] = "memory"
            self.assertIsNone(host_memory_budget())
            files[root + "/parent/leaf/memory.max"] = "max"
            files[root + "/parent/leaf/memory.high"] = "max"
            files[root + "/parent/memory.current"] = "4000"
            self.assertEqual(host_memory_budget(), 96)
            files[root + "/parent/leaf/memory.high"] = "1024"
            self.assertIsNone(host_memory_budget())
            files[root + "/parent/leaf/memory.current"] = "1050"
            self.assertEqual(host_memory_budget(), 0)
            files[root + "/parent/leaf/memory.current"] = "?"
            self.assertIsNone(host_memory_budget())
            files[root + "/parent/leaf/memory.current"] = "0"
            files[root + "/memory.max"] = "512"
            files[root + "/memory.current"] = "500"
            files[root + "/memory.high"] = "max"
            self.assertEqual(host_memory_budget(), 12)
            for group in (
                "0::/../x",
                "0:://x",
                "1:memory:/x",
                "0::/gone",
                "1:memory:/x\n0::/",
                "0::/\n1:cpu,memory:/",
                "0::/\n0::/",
                "1:io:/",
                "0::/\nbad",
            ):
                files["/proc/self/cgroup"] = group
                self.assertIsNone(host_memory_budget(), group)
            files["/proc/self/cgroup"] = "0::/"
            files[root + "/cgroup.controllers"] = "io cpu"
            self.assertIsNone(host_memory_budget())


class SizingTests(unittest.TestCase):
    def setUp(self):
        self.info = {
            "general.architecture": "test",
            "general.parameter_count": 4_000_000_000,
            "test.block_count": 32,
            "test.embedding_length": 4096,
            "test.context_length": 65536,
            "test.attention.head_count": 32,
            "test.attention.head_count_kv": 8,
        }
        self.running = {"models": []}
        self.name = "example:0.1b"
        self.row = {"name": self.name, "digest": "exact", "size": 2**32, "context_length": 32000}
        self.base = "http://127.0.0.1:11434/api"

    def advice(self, *, ctx=None, budget=7 * 2**30, weights=2**31):
        details = retained_model_details({"model_info": self.info}, {"completion"})
        return model_advice(details, weights, budget, self.running, self.name, "exact", ctx)

    def test_exact_residence_and_acceleration(self):
        self.running["models"] = [self.row]
        self.assertEqual(self.advice(budget=None)["memory_fit"], "loaded")
        self.row["size_vram"] = 2**32
        self.assertEqual(self.advice(budget=0)["memory_fit"], "accelerated")
        self.assertEqual(self.advice(ctx=64000)["memory_fit"], "unknown")
        self.row["context_length"] = 2048
        self.assertEqual(self.advice()["memory_fit"], "unknown")
        self.row["context_length"] = 32000
        self.row["digest"] = "stale"
        self.assertEqual(self.advice()["memory_fit"], "unknown")
        self.running["models"] = [self.row, self.row | {"digest": "exact"}]
        self.assertEqual(self.advice()["memory_fit"], "unknown")

    def test_weights_and_kv_change_estimate_without_changing_model(self):
        self.assertEqual(
            self.advice(),
            {
                "parameter_count": 4_000_000_000,
                "memory_fit": "estimated",
                "supports_thinking": False,
            },
        )
        self.assertEqual(self.advice(ctx=64000)["memory_fit"], "tight")
        self.assertEqual(self.advice(weights=4 * 2**30)["memory_fit"], "tight")
        self.info["test.attention.key_length"] = 256
        self.info["test.attention.value_length"] = 128
        self.assertEqual(self.advice()["memory_fit"], "tight")
        self.info.pop("test.attention.head_count_kv")
        self.assertEqual(self.advice()["memory_fit"], "tight")
        self.assertEqual(self.advice(ctx=4096)["memory_fit"], "estimated")
        for value in (True, 0, None, "4B", 2**53):
            self.info["general.parameter_count"] = value
            self.assertEqual(
                self.advice(weights=value),
                {"parameter_count": None, "memory_fit": "unknown", "supports_thinking": False},
            )
        self.info["test.block_count"] = False
        self.assertEqual(self.advice()["memory_fit"], "unknown")

    def test_estimate_requires_standard_endpoint_and_accounts_for_other_models(self):
        with patch("ollama_provider.sizing.host_memory_budget", return_value=8 * 2**30) as read:
            self.assertIsNone(sizing_budget("http://localhost:6789/api", self.running))
            self.assertIsNone(sizing_budget(self.base, None))
            read.assert_not_called()
            self.running["models"] = [self.row | {"name": "other"}]
            with patch.object(sys, "platform", "darwin"):
                self.assertEqual(
                    self.advice(budget=sizing_budget(self.base, self.running))["memory_fit"],
                    "tight",
                )
            with patch.object(sys, "platform", "linux"):
                self.assertEqual(
                    self.advice(budget=sizing_budget(self.base, self.running))["memory_fit"],
                    "estimated",
                )

    def test_only_opted_in_inference_emits_advice_and_no_extra_http_reads(self):
        from tests.provider.support import (
            DIGEST_A,
            FakeOptionsContext,
            load_ollama_provider_module,
            tag_model,
        )

        provider = load_ollama_provider_module()
        tags = {"models": [tag_model(self.name, DIGEST_A) | {"size": 2**31}]}
        query = SimpleNamespace(requested_model_id=None, max_options=2)
        context = FakeOptionsContext(settings={"base_url": self.base})
        with (
            patch.object(
                provider,
                "_get_ollama_json",
                side_effect=[tags, self.running, tags, tags, self.running, tags],
            ) as get,
            patch.object(
                provider,
                "_post_ollama_json",
                return_value={"capabilities": ["completion"], "model_info": self.info},
            ) as show,
            patch("ollama_provider.sizing.host_memory_budget", return_value=7 * 2**30) as read,
        ):
            original = provider.resolve_ollama_inference_options(query, context)["options"][0]
            read.assert_not_called()
            query.include_model_advice = True
            current = provider.resolve_ollama_inference_options(query, context)["options"][0]
            self.assertEqual(current, original | {"model_advice": self.advice()})
            self.assertNotIn("model_advice", original)
            self.assertEqual(get.call_count, 6)
            show.assert_called_once()
            read.assert_called_once()
