"""Offline signal-cli stand-in speaking its JSON-RPC over stdio; never contacts Signal.

The plugin runs signal-cli with a closed environment, so the script lives in
``fake.json`` inside the ``--data-dir`` folder. Sent messages go to ``sent.jsonl``.
"""

import json
import os
import sys
import time

ACI = "5e1d2c3b-4a59-4687-9abc-0123456789ab"
NUMBER = "+420123456789"
URI = "sgnl://linkdevice?uuid=AbCdEfGhIjKlMnOpQrStUv&pub_key=BZ7xQ%2BfT4mH9c0s5pY2kL3v8wN1aR6eD0gJ4uI7oP9qS"


def main(argv):
    if argv == ["--version"]:
        print(os.environ.get("FAKE_SIGNAL_VERSION", "signal-cli 0.14.8"))
        return 0
    data = argv[argv.index("--data-dir") + 1]
    try:
        with open(os.path.join(data, "fake.json"), encoding="utf-8") as stream:
            script = json.load(stream)
    except FileNotFoundError:
        script = {}
    with open(os.path.join(data, "argv.json"), "w", encoding="utf-8") as stream:
        json.dump(argv, stream)
    accounts_file = os.path.join(data, "accounts.json")

    def accounts():
        try:
            with open(accounts_file, encoding="utf-8") as stream:
                return json.load(stream)
        except FileNotFoundError:
            return []

    def emit(value):
        sys.stdout.write(json.dumps(value) + "\n")
        sys.stdout.flush()

    def reply(request, result=None, error=None):
        if error is None:
            emit({"jsonrpc": "2.0", "result": result, "id": request["id"]})
        else:
            emit(
                {
                    "jsonrpc": "2.0",
                    "error": {"code": error, "message": "PRIVATE +420123456789", "data": None},
                    "id": request["id"],
                }
            )

    for line in sys.stdin:
        request = json.loads(line)
        method = request["method"]
        behavior = script.get(method, "ok")
        if behavior == "hang":
            time.sleep(120)
            continue
        if behavior == "exit":
            return 3
        if isinstance(behavior, int):
            reply(request, error=behavior)
            continue
        if method == "version":
            reply(request, {"version": "0.14.8"})
        elif method == "subscribeReceive":
            reply(request, 0)
            time.sleep(script.get("delay", 0.2))
            for item in script.get("notifications", []):
                if item == "EXIT":
                    return 4
                if item == "OVERSIZE":
                    sys.stdout.write("x" * 1_048_600 + "\n")
                    sys.stdout.flush()
                    continue
                emit(render(item))
        elif method == "send":
            with open(os.path.join(data, "sent.jsonl"), "a", encoding="utf-8") as stream:
                stream.write(json.dumps(request["params"]) + "\n")
            results = [
                {
                    "recipientAddress": {"uuid": ACI, "number": NUMBER},
                    "groupId": None,
                    "type": "SUCCESS",
                    "token": None,
                    "retryAfterSeconds": None,
                }
            ]
            if behavior == "partial":
                results[0]["type"] = "NETWORK_FAILURE"
            elif behavior == "empty":
                results = []
            elif behavior == "other":
                results[0]["recipientAddress"]["uuid"] = "00000000-0000-4000-8000-000000000000"
            reply(request, {"timestamp": int(time.time() * 1000), "results": results})
        elif method == "startLink":
            reply(request, {"deviceLinkUri": script.get("uri", URI)})
        elif method == "finishLink":
            if behavior in ("ok", "error_after_store", "mismatch"):
                with open(accounts_file, "w", encoding="utf-8") as stream:
                    json.dump([{"number": NUMBER, "aci": ACI}], stream)
            if behavior == "error_after_store":
                reply(request, error=-1)
            elif behavior == "refused":
                reply(request, error=-1)
            elif behavior == "mismatch":
                reply(request, {"number": NUMBER, "aci": "00000000-0000-4000-8000-000000000000"})
            else:
                reply(request, {"number": NUMBER, "aci": ACI})
        elif method == "listAccounts":
            reply(request, accounts())
        else:
            reply(request, error=-32601)
    return 0


def render(item):
    """A receive notification; "at" is milliseconds from now for the message timestamp."""
    if "raw" in item:
        return item["raw"]
    timestamp = int(time.time() * 1000) + item.get("at", 1500)
    message = {
        "destination": item.get("destination", NUMBER),
        "destinationNumber": NUMBER,
        "destinationUuid": item.get("to", ACI),
        "timestamp": timestamp,
        "message": item.get("text", "!brane Plan my afternoon"),
        "expiresInSeconds": 0,
        "viewOnce": False,
        "hasProfileKey": True,
        "attachments": [],
        "mentions": [],
    }
    message.update(item.get("fields", {}))
    envelope = {
        "source": NUMBER,
        "sourceNumber": NUMBER,
        "sourceUuid": item.get("from", ACI),
        "sourceName": "Ivan",
        "sourceDevice": 1,
        "timestamp": timestamp,
        "serverReceivedTimestamp": timestamp + 40,
        "serverDeliveredTimestamp": timestamp + 60,
        "syncMessage": {"sentMessage": message},
    }
    return {
        "jsonrpc": "2.0",
        "method": "receive",
        "params": {"subscription": 0, "result": {"envelope": envelope, "account": NUMBER}},
    }


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
