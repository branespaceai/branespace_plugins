"""Disposable helper double speaking the real JSON-RPC protocol; no network or account.

    python fake_helper.py <mode> <device-folder>

The FAKE_WHATSAPP environment variable carries a JSON scenario.
"""

import json
import os
import sys
import time
from pathlib import Path

ACCOUNT = "420700000001@s.whatsapp.net"
LID = "77000000000001@lid"
PNG = "data:image/png;base64," + "iVBORw0KGgo" + "A" * 64


def emit(method=None, params=None, **frame):
    packet = {"jsonrpc": "2.0", **frame}
    if method is not None:
        packet.update(method=method, params=params or {})
    sys.stdout.write(json.dumps(packet) + "\n")
    sys.stdout.flush()


def log(scenario, value):
    if scenario.get("log"):
        with open(scenario["log"], "a", encoding="utf-8") as stream:
            stream.write(json.dumps(value) + "\n")


def requests():
    for line in sys.stdin:
        yield json.loads(line)


def session(scenario):
    identity = scenario.get("identity", {"account": ACCOUNT, "lid": LID})
    emit("state", {"state": "open"})
    if scenario.get("never_live"):
        for _ in requests():
            pass
        return
    emit("state", {"state": "live", **identity})
    sent = 0
    for request in requests():
        log(scenario, request)
        method, request_id = request["method"], request["id"]
        if method == "authorize":
            emit(id=request_id, result={})
            for message in scenario.get("messages", []):
                time.sleep(scenario.get("message_delay", 0.02))
                emit("message", message)
            if scenario.get("close_after_messages"):
                emit("closed", {"reason": "connection_closed", "code": 428})
                return
        elif method == "send":
            behavior = scenario.get("send", "ok")
            if behavior == "hang":
                continue
            if behavior in ("not_authorized", "send_unknown"):
                emit(id=request_id, error={"code": behavior})
                continue
            sent += 1
            message_id = f"SENT{sent:08d}"
            emit(id=request_id, result={"id": message_id})
            if behavior == "echo":
                emit("message", {"id": message_id, "chat": ACCOUNT, "chat_alt": "", "from_me": True,
                                 "timestamp": int(time.time()), "text": "!brane echo"})
        elif method == "close":
            emit(id=request_id, result={})
            return


def link(scenario, device):
    behavior = scenario.get("link", "ok")
    emit("qr", {"png": "javascript:alert(1)" if behavior == "bad_qr" else PNG})
    if behavior == "bad_qr":
        return
    if behavior == "expire":
        emit("closed", {"reason": "qr_expired", "code": 408})
        return
    emit("qr", {"png": PNG})
    emit("paired", {})
    if behavior == "drop_after_scan":
        emit("closed", {"reason": "connection_closed", "code": 428})
        return
    identity = scenario.get("identity", {"account": ACCOUNT, "lid": LID})
    creds = {"me": {"id": identity["account"].replace("@", ":12@"),
                    "lid": identity["lid"].replace("@", ":12@") or None},
             "noiseKey": {"private": {"type": "Buffer", "data": "c2VjcmV0"}}}
    if behavior != "no_creds":
        (Path(device) / "creds.json").write_text(json.dumps(creds))
    emit("linked", identity)


def logout(scenario, device):
    if scenario.get("logout", "ok") == "ok":
        emit("logged_out", {"already": False})
    else:
        emit("closed", {"reason": "connection_closed", "code": 428})


def rpc(scenario):
    behavior = scenario["rpc"]
    if behavior == "stalled":
        time.sleep(5)
        return
    for request in requests():
        request_id = request["id"]
        if behavior == "malformed":
            os.write(1, b'{"jsonrpc":"2.0","id":[]}\n')
            time.sleep(2)
        elif behavior == "duplicate":
            os.write(1, b'{"jsonrpc":"2.0","id":1,"id":2,"result":true}\n')
        elif behavior == "long_line":
            os.write(1, b"x" * 1_048_576)
        elif behavior == "stderr":
            os.write(2, b"private-diagnostic" * 10_000)
            emit(id=request_id, error={"message": "secret"})
        elif behavior == "refusal":
            emit(id=request_id, error={"code": "not_authorized"})
        elif behavior == "timeout":
            time.sleep(5)
        elif behavior == "flood":
            emit(id=request_id, result={})
            for _ in range(300):
                emit("message", {})
        elif behavior == "unknown_notification":
            emit("inbox", {})
        else:
            emit(id=request_id, result=request["params"])
            emit("message", {"n": 1})


def main():
    scenario = json.loads(os.environ.get("FAKE_WHATSAPP", "{}"))
    if "rpc" in scenario:
        rpc(scenario)
        return
    mode, device = sys.argv[1], sys.argv[2]
    {"session": lambda: session(scenario), "link": lambda: link(scenario, device),
     "logout": lambda: logout(scenario, device)}[mode]()


if __name__ == "__main__":
    main()
