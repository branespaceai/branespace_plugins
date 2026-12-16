import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from ollama_setup.process import run_owned, setup_environment


def gone(pid):
    try:
        os.kill(pid, 0)
        return False
    except ProcessLookupError:
        return True


class ProcessCustodyTests(unittest.TestCase):
    def test_native_setup_does_not_inherit_cloud_credentials_or_remote_listener(self):
        with patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "synthetic-secret",
                "AWS_SECRET_ACCESS_KEY": "synthetic-secret",
                "OLLAMA_HOST": "0.0.0.0:11434",
                "OLLAMA_MODELS": "/synthetic/models",
            },
        ):
            environment = setup_environment()
        self.assertNotIn("OPENAI_API_KEY", environment)
        self.assertNotIn("AWS_SECRET_ACCESS_KEY", environment)
        self.assertEqual(environment["OLLAMA_HOST"], "127.0.0.1:11434")
        self.assertEqual(environment["OLLAMA_NO_CLOUD"], "1")
        self.assertEqual(environment["OLLAMA_MODELS"], "/synthetic/models")

    def test_cancellation_reaps_owned_process(self):
        with tempfile.TemporaryDirectory() as directory:
            record = Path(directory) / "pid"
            args = [
                sys.executable,
                "-c",
                "import os,time;from pathlib import Path;"
                f"Path({str(record)!r}).write_text(str(os.getpid()));time.sleep(30)",
            ]

            def progress(*unused):
                if record.exists():
                    raise RuntimeError("cancel")

            with (
                patch.object(subprocess, "Popen", wraps=subprocess.Popen) as launch,
                self.assertRaisesRegex(RuntimeError, "cancel"),
            ):
                run_owned(args, progress, timeout=3)
            self.assertTrue(gone(int(record.read_text())))
            command = launch.call_args.args[0]
            self.assertIn("-B", command[1 : command.index("-c")])

    @unittest.skipIf(os.name == "nt", "POSIX parent-death process observation")
    def test_core_parent_death_closes_custody_pipe(self):
        with tempfile.TemporaryDirectory() as directory:
            record = Path(directory) / "pid"
            child = [
                sys.executable,
                "-c",
                "import os,time;from pathlib import Path;"
                f"Path({str(record)!r}).write_text(str(os.getpid()));time.sleep(30)",
            ]
            code = f"from ollama_setup.process import run_owned;run_owned({child!r},lambda *args:None,timeout=10)"
            parent = subprocess.Popen(
                [sys.executable, "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            try:
                deadline = time.monotonic() + 3
                while not record.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue(record.exists())
                pid = int(record.read_text())
                parent.kill()
                parent.wait(timeout=3)
                deadline = time.monotonic() + 3
                while not gone(pid) and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue(gone(pid))
            finally:
                if parent.poll() is None:
                    parent.kill()
                parent.wait(timeout=3)
