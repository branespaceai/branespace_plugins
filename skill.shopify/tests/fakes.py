"""Fake transport, GraphQL fixtures and temporary homes for the script tests (Python 3.9+).

Every ScriptTestCase blocks real sockets, so an accidental network call fails the test; child
processes get the same block from tests.test_script_args. Every secret here is an obviously fake
placeholder with a distinctive tail, never a real credential and never in Shopify's token shapes.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import socket
import stat
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock
from urllib.parse import urlsplit

from tests.support import MODEL, SCRIPT, SKILL_DIR, load_script

SHOP, OTHER_SHOP = "acme-store.myshopify.com", "other-store.myshopify.com"
# Distinctive tails, so that even a few leaked characters of a secret are detectable.
# The client ID is not secret, but no credential value may ever be printed.
TAILS = ("QzXvKpWmRjNy", "HbTsLqWcVnMd", "PkGzRfXyJuWe", "ZrBnQmTkVyXc")
FAKE_CLIENT_ID = "fake-client-id-for-tests-only-" + TAILS[3]
FAKE_SECRET = "fake-client-secret-for-tests-only-" + TAILS[0]
FAKE_TOKEN = "fake-minted-token-for-tests-only-" + TAILS[1]
FAKE_SAVED_TOKEN = "fake-saved-token-for-tests-only-" + TAILS[2]
CLIENT_CREDENTIAL = {"shop": SHOP, "client_id": FAKE_CLIENT_ID, "client_secret": FAKE_SECRET}
TOKEN_CREDENTIAL = {"shop": SHOP, "access_token": FAKE_SAVED_TOKEN}
WALL = 1790000000  # 2026-09-21T14:13:20Z; the order cutoff is 2026-07-23T14:13:20Z
CUTOFF = "2026-07-23T14:13:20Z"
SHOP_ID, INSTALLATION = "gid://shopify/Shop/6006", "gid://shopify/AppInstallation/5005"
PRODUCT, VARIANT = "gid://shopify/Product/1001", "gid://shopify/ProductVariant/3003"
COLLECTION, ORDER = "gid://shopify/Collection/2002", "gid://shopify/Order/4004"
READ_SCOPES = ("read_products", "read_inventory", "read_locations", "read_orders")
TOKEN_URL = "https://" + SHOP + "/admin/oauth/access_token"
GRAPHQL_URL = "https://" + SHOP + "/admin/api/2026-10/graphql.json"
# Shopify's documented extensions.cost example (graphql-admin-rate-limits), verbatim.
COST = {
    "requestedQueryCost": 101,
    "actualQueryCost": 46,
    "throttleStatus": {"maximumAvailable": 1000, "currentlyAvailable": 954, "restoreRate": 50},
}
# The only keys an error may add to code and message, per error code (commands.md, Output).
ERROR_EXTRAS = {
    "bad_arguments": {"option"},
    "unexpected_environment": {"variable"},
    "scope_missing": {"scope"},
    "scope_excess": {"scopes"},
    "graphql_error": {"codes", "http_status"},
    "credentials_refused": {"http_status", "oauth_error"},
    "unauthorized": {"http_status"},
    "route_not_found": {"http_status"},
    "shop_frozen": {"http_status"},
    "shop_forbidden": {"http_status"},
    "shop_locked": {"http_status"},
    "security_rejected": {"http_status"},
    "shopify_unavailable": {"http_status"},
    "rate_limited": {"http_status", "retry_after_seconds"},
    "throttled": {"retry_after_seconds", "throttle"},
    "internal_error": {"type"},
}
_PLAIN = re.compile(r"[A-Za-z0-9_.-]{1,253}")
OK_KEYS = ["calls", "command", "coverage", "data", "exit", "next", "next_status", "schema"]
OK_KEYS += ["status", "truncated", "untrusted"]
ERROR_KEYS = ["calls", "command", "error", "exit", "schema", "status", "truncated", "untrusted"]


class FakeResponse:
    """A response that hands out its body only through read1, optionally in small chunks."""

    def __init__(self, body=b"", headers=None, status=200, chunk=None, on_read=None):
        self.body, self.status, self.chunk, self.on_read = body, status, chunk, on_read
        self.position, self.read1_calls, self.closed = 0, 0, False
        self.headers = http.client.HTTPMessage()
        for name, value in (headers or {}).items():
            self.headers[name] = value

    def read1(self, size=-1):
        self.read1_calls += 1
        if self.on_read is not None:
            self.on_read(self)
        count = len(self.body) if size is None or size < 0 else size
        count = min(count, self.chunk) if self.chunk else count
        data = self.body[self.position : self.position + count]
        self.position += len(data)
        return data

    def read(self, *arguments):
        raise AssertionError("the script must read bodies with read1 chunks")

    def close(self):
        self.closed = True


class FakeOpener:
    """Returns scripted steps in order and records every request it was asked to open."""

    def __init__(self, *steps):
        self.steps, self.requests = list(steps), []

    def open(self, request, timeout=None):
        headers = dict(request.header_items())
        entry = {"url": request.full_url, "method": request.get_method(), "headers": headers}
        entry.update(data=request.data, timeout=timeout)
        self.requests.append(entry)
        if not self.steps:
            raise AssertionError("unexpected request")
        step = self.steps.pop(0)
        if callable(step) and not isinstance(step, FakeResponse):
            step = step(request)
        if isinstance(step, BaseException):
            raise step
        return step


class FakeClock:
    def __init__(self, start=1000.0, step=0.0):
        self.now, self.step = start, step

    def __call__(self):
        value = self.now
        self.now += self.step
        return value


def sent(opener):
    """The requests an opener saw: "token" or the GraphQL operation name."""
    names = []
    for request in opener.requests:
        if urlsplit(request["url"]).path == "/admin/oauth/access_token":
            names.append("token")
        else:
            names.append(json.loads(request["data"].decode("ascii"))["operationName"])
    return names


def variables(request):
    return json.loads(request["data"].decode("ascii"))["variables"]


def respond(value, headers=None, version="2026-10", status=200, chunk=None):
    headers = dict(headers or {})
    if version is not None:
        headers.setdefault("X-Shopify-API-Version", version)
    body = value if isinstance(value, bytes) else json.dumps(value).encode("utf-8")
    return FakeResponse(body, headers=headers, status=status, chunk=chunk)


def token_reply(lifetime=86399, scope="read_products,read_inventory", **fields):
    value = {"access_token": FAKE_TOKEN, "expires_in": lifetime, "scope": scope}
    value.update(fields)
    return FakeResponse(json.dumps(value).encode("ascii"), status=200)


def http_error(code, headers=None, body=b"private-error-body-text", url=GRAPHQL_URL):
    message = http.client.HTTPMessage()
    for name, value in (headers or {}).items():
        message[name] = value
    return urllib.error.HTTPError(url, code, "reason", message, io.BytesIO(body))


def graphql(data=None, errors=None, cost=COST, **extra):
    value = {} if data is None else {"data": data}
    if errors is not None:
        value["errors"] = errors
    if cost is not None:
        value["extensions"] = {"cost": cost}
    value.update(extra)
    return respond(value)


def identity_data(scopes=READ_SCOPES, shop=SHOP, installation=INSTALLATION, currency="EUR"):
    store = {"id": SHOP_ID, "name": "Acme Store", "myshopifyDomain": shop, "currencyCode": currency}
    handles = [{"handle": scope} for scope in scopes]
    return {"shop": store, "currentAppInstallation": {"id": installation, "accessScopes": handles}}


def identity(**keywords):
    return graphql(identity_data(**keywords))


def connection(nodes, more=False, cursor=None):
    end = cursor if cursor is not None or not more else "cursor-end"
    return {"pageInfo": {"hasNextPage": more, "endCursor": end}, "nodes": list(nodes)}


def product_node(number, **fields):
    value = {"id": f"gid://shopify/Product/{number}", "title": f"Product {number}"}
    value.update(handle=f"product-{number}", status="ACTIVE", vendor="Acme")
    value["updatedAt"] = "2026-09-20T10:00:00Z"
    value.update(fields)
    return value


def variant_node(number, **fields):
    value = {"id": f"gid://shopify/ProductVariant/{number}", "title": f"Size {number}"}
    value.update(sku=f"SKU-{number}", price="19.90")
    value.update(fields)
    return value


def note_value(value="Checked by the team.", **fields):
    note = {"id": "gid://shopify/Metafield/7007", "namespace": "branespace_demo"}
    note.update(key="review_note", type="multi_line_text_field", value=value)
    note["compareDigest"] = "fake-compare-digest-1"
    note.update(fields)
    return note


def product_data(variants=(), more=False, cursor=None, note=None, **fields):
    value = product_node(1001, description="A plain product description.", metafield=note)
    value.update(fields)
    value["variants"] = connection(variants, more, cursor)
    return {"product": value}


def collection_node(number, **fields):
    value = {"id": f"gid://shopify/Collection/{number}", "title": f"Collection {number}"}
    value.update(handle=f"collection-{number}", updatedAt="2026-09-19T10:00:00Z")
    value.update(fields)
    return value


def collection_data(products=(), more=False, cursor=None, **fields):
    value = collection_node(2002, description="Summer things.")
    value.update(fields)
    value["products"] = connection(products, more, cursor)
    return {"collection": value}


def order_node(number, created="2026-09-15T10:00:00Z", **fields):
    value = {"id": f"gid://shopify/Order/{number}", "name": f"#{number}"}
    value.update(createdAt=created, updatedAt="2026-09-16T10:00:00Z")
    value.update(displayFinancialStatus="PAID", displayFulfillmentStatus="UNFULFILLED")
    value["currentTotalPriceSet"] = {"shopMoney": {"amount": "59.70", "currencyCode": "EUR"}}
    value.update(fields)
    return value


def line_node(number, variant=True, **fields):
    value = {"id": f"gid://shopify/LineItem/{number}", "title": f"Line {number}"}
    value.update(sku=f"SKU-{number}", quantity=2)
    value["variant"] = {"id": VARIANT, "product": {"id": PRODUCT}} if variant else None
    value.update(fields)
    return value


def order_data(lines=(), more=False, cursor=None, **fields):
    value = order_node(4004, **fields)
    value["lineItems"] = connection(lines, more, cursor)
    return {"order": value}


def level_node(number, quantities=None, **fields):
    if quantities is None:
        quantities = {"available": 5, "on_hand": 7, "committed": 2}
    value = {"id": f"gid://shopify/InventoryLevel/{number}?inventory_item_id=8008"}
    value["location"] = {
        "id": f"gid://shopify/Location/{number}",
        "name": f"Warehouse {number}",
    }
    value["quantities"] = [{"name": name, "quantity": count} for name, count in quantities.items()]
    value.update(fields)
    return value


def inventory_data(levels=(), more=False, cursor=None, tracked=True, variant=VARIANT):
    item = {"id": "gid://shopify/InventoryItem/8008", "tracked": tracked}
    item["inventoryLevels"] = connection(levels, more, cursor)
    return {"productVariant": {"id": variant, "inventoryItem": item}}


def make_home(root, credential=None, raw=None, folder_mode=0o700, file_mode=0o600, shop=SHOP):
    """A disposable HOME whose credential file holds obviously fake placeholders."""
    home = Path(root) / "home"
    folder = home / ".config" / "branespace-shopify"
    folder.mkdir(parents=True)
    path = folder / (shop + ".json")
    if raw is None:
        raw = (json.dumps(CLIENT_CREDENTIAL if credential is None else credential) + "\n").encode()
    path.write_bytes(raw)
    os.chmod(str(path), file_mode)
    os.chmod(str(folder), folder_mode)
    return home


def secret_fragments(text):
    """Every five-character piece of a fake credential value's tail that appears in the text."""
    pieces = {tail[start : start + 5] for tail in TAILS for start in range(len(tail) - 4)}
    return sorted(piece for piece in pieces if piece in text)


def mac_keys():
    """The continuation keys of the fake secrets, as hex and base64, which must never print."""
    keys = []
    for secret in (FAKE_SECRET, FAKE_SAVED_TOKEN):
        key = load_script().next_key(secret, SHOP)
        keys += [key.hex(), base64.urlsafe_b64encode(key).decode("ascii").rstrip("=")]
    return keys


def tree_state(root):
    """Every path under root with its type, size, mode and modification time."""
    paths = {}
    for folder, folders, files in os.walk(str(root)):
        for name in folders + files:
            path = os.path.join(folder, name)
            info = os.lstat(path)
            paths[path] = (stat.S_IFMT(info.st_mode), info.st_size, info.st_mode, info.st_mtime_ns)
    return paths


@contextlib.contextmanager
def working_folder(path):
    """Run with the working directory set to path, as Core runs a command in the turn's work
    folder, and restore it afterwards."""
    previous = os.getcwd()
    os.chdir(str(path))
    try:
        yield
    finally:
        os.chdir(previous)


def disk_state(*roots):
    """The state of every folder a run could write to: the temporary home, the working folder
    inside it, and the skill folder that holds both scripts."""
    return [tree_state(root) for root in roots + (SKILL_DIR,)]


def _no_network(*arguments, **keywords):
    raise AssertionError("a test tried to use the network")


def digests():
    return {
        "event": "script",
        "version": "0.2.0",
        "sha256": hashlib.sha256(SCRIPT.read_bytes()).hexdigest(),
        "model_sha256": hashlib.sha256(MODEL.read_bytes()).hexdigest(),
    }


class ScriptTestCase(unittest.TestCase):
    """Base class: no sockets, no sleep, a temporary HOME with the fake client credentials and an
    empty working folder beside it."""

    def setUp(self):
        super().setUp()
        for name in ("socket", "create_connection", "getaddrinfo"):
            patcher = mock.patch.object(socket, name, _no_network)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.shopify = load_script()
        self.model = self.shopify.MODEL
        self.temp = Path(tempfile.mkdtemp(prefix="shopify-skill-test-")).resolve()
        self.addCleanup(shutil.rmtree, str(self.temp), True)
        self.home = make_home(self.temp)
        self.work = self.temp / "work"
        self.work.mkdir()

    def execute(self, argv, *steps, opener=None, clock=None, wall=None, home=None):
        """Run one command in-process and check the output contract; return (exit code,
        envelope, opener, stdout text)."""
        opener = FakeOpener(*steps) if opener is None else opener
        out, err, before = io.StringIO(), io.StringIO(), disk_state(self.temp)
        sleep = mock.patch.object(self.shopify.time, "sleep", side_effect=AssertionError("sleep"))
        with contextlib.redirect_stderr(err), sleep, working_folder(self.work):
            code = self.shopify.run(
                list(argv),
                out=out,
                opener=opener,
                clock=FakeClock() if clock is None else clock,
                wall=(lambda: WALL) if wall is None else wall,
                home=str(self.home if home is None else home),
            )
        self.assertEqual(disk_state(self.temp), before, "the script writes nothing anywhere")
        text = out.getvalue()
        return code, self.check_output(code, text, err.getvalue()), opener, text

    def check_output(self, code, text, err, event=True):
        """The output contract of every run; return the parsed result envelope."""
        self.assertEqual(err, "", "nothing on stderr")
        self.assertTrue(text.endswith("\n"))
        lines = text[:-1].split("\n")
        self.assertEqual(len(lines), 2 if event else 1, "the script line, then one result")
        self.assertTrue(all(32 <= ord(c) <= 126 for c in "".join(lines)), "printable ASCII")
        self.assertLess(len(text), 65536, "stdout stays under 64 KiB")
        self.assertEqual(secret_fragments(text), [], "no piece of a secret is printed")
        for key in mac_keys():
            self.assertNotIn(key, text)
        if event:
            self.assertEqual(json.loads(lines[0]), digests())
        envelope = json.loads(lines[-1])
        self.assertEqual(envelope["schema"], "branespace.skill.shopify.result.v1")
        self.assertEqual(envelope["exit"], code)
        if envelope["status"] == "ok":
            self.assertEqual((code, sorted(envelope)), (0, OK_KEYS))
        else:
            self.assertEqual(code, self.shopify.ERRORS[envelope["error"]["code"]][0])
            self.assertEqual(sorted(set(envelope) - {"data"}), ERROR_KEYS)
            self.assertFalse(envelope["untrusted"])
            self.check_error(envelope["error"])
        return envelope

    def check_error(self, error):
        """One fixed message per code, only the documented extras, and no URL, path or text."""
        code = error["code"]
        self.assertEqual(error["message"], self.shopify.ERRORS[code][1], error)
        extras = set(error) - {"code", "message"}
        self.assertLessEqual(extras, ERROR_EXTRAS.get(code, set()), error)
        for name in extras:
            value = error[name]
            if isinstance(value, list):
                self.assertTrue(all(_PLAIN.fullmatch(item) for item in value), error)
            elif isinstance(value, dict):
                self.assertTrue(all(type(item) in (int, float) for item in value.values()))
            else:
                plain = value is None or type(value) is int or _PLAIN.fullmatch(value)
                self.assertTrue(plain, error)

    def assertError(self, result, code, exit_code):
        self.assertEqual(result[1]["status"], "error", result[3])
        self.assertEqual(result[1]["error"]["code"], code, result[3])
        self.assertEqual(result[0], exit_code)
        if result[1]["command"] != "check":
            self.assertNotIn("data", result[1], "an error keeps no Shopify data")
