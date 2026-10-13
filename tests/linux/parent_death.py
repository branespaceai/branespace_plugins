"""Disposable native parent-loss subject; imported only by the explicit Linux test."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from uuid import uuid4

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(root / "plugins" / "provider.computer.local_linux"),
    str(Path(__file__).resolve().parent),
]


def main():
    from native_support import NativeSupervisor

    state = Path(sys.argv[1])
    fixture = NativeSupervisor()
    worker = object.__getattribute__(fixture.proxy, "_custody").exact_pid
    (state / "worker").write_text(str(worker))
    lease = fixture.proxy.freeze_for_operation(str(uuid4()))
    marker = repr(str(state / "payload"))
    program = f"import os,time;from pathlib import Path;Path({marker}).write_text(str(os.getpid()));time.sleep(60)"
    try:
        lease.invoke(
            request=fixture.request(program),
            deadline_monotonic_ns=time.monotonic_ns() + 60_000_000_000,
            limits=fixture.declaration.limits,
        )
    finally:
        fixture.close()


if __name__ == "__main__":
    main()
