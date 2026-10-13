"""Disposable real subprocess; never touches Messages or the network."""

import json
import os
import sys
import time


def emit(packet):
    sys.stdout.write(json.dumps(packet) + "\n")
    sys.stdout.flush()


mode = sys.argv[1]
if mode == "stalled_input":
    time.sleep(5)
    sys.exit(0)
for line in sys.stdin.buffer:
    request = json.loads(line)
    request_id = request["id"]
    if mode == "malformed":
        os.write(1, b'{"jsonrpc":"2.0","id":[]}\n')
        time.sleep(2)
    elif mode == "duplicate":
        os.write(1, b'{"jsonrpc":"2.0","id":1,"id":2,"result":true}\n')
    elif mode == "long_line":
        os.write(1, b"x" * 1_048_576)
    elif mode == "stderr":
        os.write(2, b"private-diagnostic" * 10_000)
        emit({"jsonrpc": "2.0", "id": request_id, "error": {"message": "secret"}})
    elif mode == "timeout":
        time.sleep(5)
    else:
        emit({"jsonrpc": "2.0", "id": request_id, "result": request["params"]})
        if mode == "overflow":
            emit({"jsonrpc": "2.0", "method": "watch.overflow", "params": {}})
        elif mode == "flood":
            for _ in range(300):
                emit({"jsonrpc": "2.0", "method": "message", "params": {}})
