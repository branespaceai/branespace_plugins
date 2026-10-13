"""Synthetic doubles. Tests never run the real signal-cli or contact Signal."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from signal_channel import devices, signal_cli
from tests.fake_signal_cli import ACI, NUMBER, URI

FAKE = Path(__file__).with_name("fake_signal_cli.py")
__all__ = ("ACI", "NUMBER", "URI")


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def make_signal_cli(directory: Path, version: str = "signal-cli 0.14.8") -> Path:
    """An executable stand-in, as Homebrew would install it."""
    path = directory / "signal-cli"
    path.write_text(
        f"#!{sys.executable} -B\n"
        "import os, runpy, sys\n"
        f"os.environ['FAKE_SIGNAL_VERSION'] = {version!r}\n"
        f"sys.path.insert(0, {str(FAKE.parents[1])!r})\n"
        f"sys.argv = [{str(FAKE)!r}] + sys.argv[1:]\n"
        f"runpy.run_path({str(FAKE)!r}, run_name='__main__')\n"
    )
    os.chmod(path, 0o755)
    return path


@contextlib.contextmanager
def isolated_state(*, version: str = "signal-cli 0.14.8", installed: bool = True):
    """A private state root and a fake signal-cli as the only candidate."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        (root / "bin").mkdir()
        cli = make_signal_cli(root / "bin", version) if installed else root / "bin" / "missing"
        signal_cli._digests.clear()
        signal_cli._versions.clear()
        with (
            patch.object(devices, "state_root", return_value=root / "Signal"),
            patch.object(signal_cli, "_candidates", side_effect=lambda: iter((str(cli),))),
        ):
            yield root


def link_device(*, aci: str = ACI, number: str | None = NUMBER) -> devices.LinkedDevice:
    path = devices.create_device()
    devices.write_identity(path, aci, number)
    return devices.linked_device()


def script(device: Path, **behavior) -> None:
    (device / "fake.json").write_text(json.dumps(behavior))


def sent(device: Path) -> list[dict]:
    path = device / "sent.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def route(device_id: str, cli: signal_cli.SignalCli, **changes) -> dict:
    value = {
        "account_id": ACI,
        "chat_id": ACI,
        "participant_id": ACI,
        "direction": "self",
        "settings_json": canonical(
            {"cli_digest": cli.digest, "cli_path": cli.path, "device_id": device_id}
        ),
    }
    value.update(changes)
    return value


def note(text="!brane Plan my afternoon", *, at_ms=None, **fields) -> dict:
    """A receive notification's params for a Note to Self sync transcript."""
    timestamp = int(time.time() * 1000) + 2000 if at_ms is None else at_ms
    message = {
        "destination": NUMBER,
        "destinationNumber": NUMBER,
        "destinationUuid": ACI,
        "timestamp": timestamp,
        "message": text,
        "expiresInSeconds": 0,
        "viewOnce": False,
        "hasProfileKey": True,
        "attachments": [],
        "mentions": [],
    }
    message.update(fields)
    envelope = {
        "source": NUMBER,
        "sourceNumber": NUMBER,
        "sourceUuid": ACI,
        "sourceName": "Ivan",
        "sourceDevice": 1,
        "timestamp": timestamp,
        "serverReceivedTimestamp": timestamp + 40,
        "serverDeliveredTimestamp": timestamp + 60,
        "syncMessage": {"sentMessage": message},
    }
    return {"subscription": 0, "result": {"envelope": envelope, "account": NUMBER}}


class Receiver:
    context_id = "channel.receive.context.v1"

    def __init__(self, *, stop_after=1, deadline=10.0):
        self.offered = []
        self.stop_after = stop_after
        self._deadline = time.monotonic() + deadline

    @property
    def active(self):
        return len(self.offered) < self.stop_after and time.monotonic() < self._deadline

    def offer(self, message):
        self.offered.append(message)


class Context:
    def __init__(self, receiver=None):
        self._receiver = receiver

    @property
    def channel_receive(self):
        if self._receiver is None:
            raise LookupError("channel receive unavailable")
        return self._receiver
