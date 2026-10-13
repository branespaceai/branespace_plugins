"""The user's own terminal dialogs of the Branespace mailopoly skill: sign-in, activate and
deactivate.

mailopoly_read.py loads this module by its explicit path, only for these three words, after it
has checked the terminals, the turn-workspace tripwire and PWD. sign-in checks Mailopoly's
metadata against the pins, binds one listener to 127.0.0.1:41735, registers one public client or
reuses client.json, prints (never opens) the authorize address, waits up to 600 seconds for one
callback, exchanges the code once, and saves the token only after the user's typed answers.
activate and deactivate change the activation store after the user types the tool's name. Every
server string reaches the terminal through ASCII escapes. This is the only code of the skill that
binds a socket. Standard library only, Python 3.9 or later.
"""

import base64
import contextlib
import hashlib
import hmac
import json
import secrets
import socket
import urllib.parse

VERSION, LOOPBACK, PORT = "0.1.0", "127.0.0.1", 41735
WAIT_SECONDS, READ_SECONDS, MAX_REQUEST, MAX_STRAYS, MAX_CODE = 600, 10, 8192, 10, 2048
CLIENT_NAME, SHOWN = "Branespace mailopoly skill (local scripts)", 8192
CALLBACK_ERRORS = ("access_denied", "invalid_request", "invalid_scope", "unauthorized_client")
CALLBACK_ERRORS += ("unsupported_response_type", "server_error", "temporarily_unavailable")
REGISTRATION_ERRORS = (
    "invalid_redirect_uri",
    "invalid_client_metadata",
    "invalid_software_statement",
)
REGISTRATION_ERRORS += ("unapproved_software_statement",)
_PAGE = (
    "HTTP/1.1 {status}\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {length}\r\n"
)
_PAGE += "Cache-Control: no-store\r\nReferrer-Policy: no-referrer\r\n"
_PAGE += "Content-Security-Policy: default-src 'none'; frame-ancestors 'none'\r\nConnection: close\r\n\r\n{body}"
RECEIVED = "Sign-in received. Return to the terminal.\n"
REFUSED_PAGE, NOT_FOUND = "Sign-in refused.\n", "Not found.\n"
CONSENT = (
    "Mailopoly's consent page will ask for Read and Write. Leave 'Send email as you' unticked."
    " Allow access only if the page names Branespace mailopoly skill (local scripts) and the"
    " redirect 127.0.0.1."
)
SEND_PROMPT = (
    "Mailopoly did not report which permissions it granted. Type 'send unticked' if 'Send email"
    " as you' was unticked on the consent page: "
)
REFLECTED = (
    "Mailopoly's reply held this sign-in's token or session ID. Revoke the connection in"
    " Mailopoly's Settings -> Security -> Connected AI assistants, then sign in again; the next"
    " command needs that new sign-in."
)
REVOKE = (
    "Nothing was saved. If 'Send email as you' may have been ticked, revoke the connection in"
    " Mailopoly's Settings -> Security -> Connected AI assistants, then sign in again."
)
NO_HINT = (
    "This tool has no annotations, so Mailopoly does not state that it only reads, and"
    " Mailopoly's own scope check would not stop it from writing."
)


class Refused(Exception):
    """A refusal with a fixed code and its extras; it never carries a typed or received value."""

    def __init__(self, code, **extra):
        super().__init__(code)
        self.code, self.extra = code, extra


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def pkce():
    """(verifier, S256 challenge, state): 64 characters from 48 random bytes, and 43 from 32."""
    verifier = _b64(secrets.token_bytes(48))
    challenge = _b64(hashlib.sha256(verifier.encode("ascii")).digest())
    return verifier, challenge, _b64(secrets.token_bytes(32))


def address(wire, client_id, challenge, state):
    """The authorize address, parameters in this fixed order, the scopes exactly read write."""
    query = (("response_type", "code"), ("client_id", client_id), ("redirect_uri", wire.REDIRECT))
    query += (("scope", wire.SCOPES), ("state", state), ("code_challenge", challenge))
    query += (("code_challenge_method", "S256"), ("resource", wire.RESOURCE))
    return wire.AUTHORIZE + "?" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote)


def _lists(value, *needed):
    return isinstance(value, list) and all(item in value for item in needed)


def discover(ctx, kit, routes):
    """4.3: the protected-resource and authorization-server metadata must equal the pins; the
    first differing item is metadata_changed with its field. Returns the remembered facts."""
    wire = kit.wire
    checks = (("D1", wire.CAP_SMALL, "prm_status"), ("D2", wire.CAP_MEDIUM, "as_status"))
    found = []
    for name, cap, field in checks:
        reply = wire.get_json(ctx, routes, name, cap)
        if 300 <= reply.status < 400 or 500 <= reply.status < 600:
            raise Refused("mailopoly_unavailable", http_status=reply.status)
        if reply.status != 200:
            raise Refused("metadata_changed", field=field)
        found.append(wire.reply_object(ctx, reply))
    prm, server = found
    rules = (
        ("prm_resource", prm.get("resource") == wire.RESOURCE),
        ("prm_authorization_servers", prm.get("authorization_servers") == [wire.ISSUER]),
        (
            "prm_scopes",
            "scopes_supported" not in prm or _lists(prm["scopes_supported"], "read", "write"),
        ),
        (
            "prm_bearer_methods",
            "bearer_methods_supported" not in prm
            or _lists(prm["bearer_methods_supported"], "header"),
        ),
        ("as_issuer", server.get("issuer") == wire.ISSUER),
        ("as_authorization_endpoint", server.get("authorization_endpoint") == wire.AUTHORIZE),
        ("as_token_endpoint", server.get("token_endpoint") == wire.TOKEN),
        ("as_registration_endpoint", server.get("registration_endpoint") == wire.REGISTER),
        ("as_response_types", _lists(server.get("response_types_supported"), "code")),
        (
            "as_grant_types",
            "grant_types_supported" not in server
            or _lists(server["grant_types_supported"], "authorization_code", "refresh_token"),
        ),
        (
            "as_code_challenge_methods",
            _lists(server.get("code_challenge_methods_supported"), "S256"),
        ),
        (
            "as_token_auth_methods",
            "token_endpoint_auth_methods_supported" not in server
            or _lists(server["token_endpoint_auth_methods_supported"], "none"),
        ),
        (
            "as_scopes",
            "scopes_supported" not in server or _lists(server["scopes_supported"], "read", "write"),
        ),
    )
    for field, good in rules:
        if not good:
            raise Refused("metadata_changed", field=field)
    supported = server.get("authorization_response_iss_parameter_supported")
    return {"iss": supported is True, "revocation": "revocation_endpoint" in server}


def register(ctx, kit, routes, folder):
    """4.4: one public client registration, never retried; the record is saved at once."""
    wire, model = kit.wire, kit.model
    metadata = {"application_type": "native", "client_name": CLIENT_NAME}
    metadata.update(
        grant_types=["authorization_code", "refresh_token"], redirect_uris=[wire.REDIRECT]
    )
    metadata.update(response_types=["code"], scope=wire.SCOPES, token_endpoint_auth_method="none")
    headers = {
        "Content-Type": wire.JSON_TYPE,
        "Accept": wire.JSON_TYPE,
        "Accept-Encoding": "identity",
    }
    headers["User-Agent"] = wire.USER_AGENT
    try:
        reply = wire.exchange(
            ctx, routes, "R1", model.canonical(metadata).encode("ascii"), headers, wire.CAP_SMALL
        )
    except wire.Fault as fault:
        if fault.sent is False:
            raise
        raise Refused("registration_interrupted") from None
    if reply.status not in (200, 201):
        error = wire.oauth_error(ctx, reply, REGISTRATION_ERRORS) if reply.status == 400 else None
        raise Refused(
            "registration_refused",
            http_status=reply.status,
            **({"oauth_error": error} if error else {}),
        )
    try:
        value = wire.reply_object(ctx, reply)
    except wire.Fault:
        raise Refused("registration_interrupted") from None
    secret, scope = value.get("client_secret"), value.get("scope")
    good = model.printable(value.get("client_id"), 256) and not secret
    good = good and value.get("token_endpoint_auth_method", "none") == "none"
    good = good and value.get("redirect_uris", [wire.REDIRECT]) == [wire.REDIRECT]
    good = good and _lists(
        value.get("grant_types", ["authorization_code", "refresh_token"]),
        "authorization_code",
        "refresh_token",
    )
    good = good and (
        scope is None
        or (isinstance(scope, str) and set(scope.split(" ")) <= set(wire.ALLOWED_SCOPES))
    )
    good = good and value.get("application_type", "native") == "native"
    if not good:
        raise Refused("registration_refused", http_status=reply.status)
    record = {"schema": "branespace.skill.mailopoly.client.v1", "issuer": wire.ISSUER}
    record.update(
        client_id=value["client_id"],
        redirect_uri=wire.REDIRECT,
        registered=model.utc_text(ctx.wall()),
    )
    kit.store.save_client(folder, record)
    return record


class Listener:
    """One TCP listener bound to 127.0.0.1:41735 only, never 0.0.0.0 or ::."""

    def __init__(self):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.socket.bind((LOOPBACK, PORT))
            self.socket.listen(4)
        except OSError:
            self.socket.close()
            raise

    def accept(self, timeout):
        self.socket.settimeout(timeout)
        connection, _ = self.socket.accept()
        connection.settimeout(min(READ_SECONDS, timeout))
        return connection

    def close(self):
        self.socket.close()


def _page(status, body):
    data = body.encode("ascii")
    return _PAGE.format(status=status, length=len(data), body=body).encode("ascii")


def _receive(connection):
    """The request line and headers, at most 8 KiB; None when longer or cut short."""
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = connection.recv(MAX_REQUEST + 1 - len(data))
        if not chunk:
            return None
        data += chunk
        if len(data) > MAX_REQUEST:
            return None
    return data.split(b"\r\n\r\n", 1)[0]


def callback(head):
    """The query pairs of GET /callback?QUERY HTTP/1.x with exactly one Host 127.0.0.1:41735."""
    try:
        lines = head.decode("ascii").split("\r\n")
    except (UnicodeError, AttributeError):
        return None
    parts = lines[0].split(" ")
    if len(parts) != 3 or parts[0] != "GET" or not parts[2].startswith("HTTP/1."):
        return None
    hosts = [
        line.split(":", 1)[1].strip() for line in lines[1:] if line.lower().startswith("host:")
    ]
    path, separator, query = parts[1].partition("?")
    if hosts != [LOOPBACK + ":" + str(PORT)] or path != "/callback" or not separator:
        return None
    return urllib.parse.parse_qsl(query, keep_blank_values=True)


def answer(pairs, state, issuer, iss_required):
    """The code of one valid callback, or Refused: every parameter at most once, iss as 4.6
    says, the state compared in constant time, error declined, code printable."""
    values = dict(pairs)
    if len(values) != len(pairs):
        raise Refused("signin_refused")
    if ("iss" in values or iss_required) and values.get("iss") != issuer:
        raise Refused("signin_refused")
    if not hmac.compare_digest(values.get("state", "").encode("utf-8"), state.encode("ascii")):
        raise Refused("signin_refused")
    if "error" in values:
        error = values["error"] if values["error"] in CALLBACK_ERRORS else None
        raise Refused("signin_refused", **({"oauth_error": error} if error else {}))
    code = values.get("code", "")
    if not 1 <= len(code) <= MAX_CODE or not all(33 <= ord(c) <= 126 for c in code):
        raise Refused("signin_refused")
    return code


def wait(listener, state, issuer, iss_required, clock):
    """Accept connections for at most 600 seconds until one callback arrives; any other request
    gets a fixed 404 and does not count, at most 10 of them."""
    deadline, strays = clock() + WAIT_SECONDS, 0
    while True:
        left = deadline - clock()
        if left <= 0:
            raise Refused("deadline_exceeded")
        try:
            connection = listener.accept(left)
        except OSError:
            raise Refused("deadline_exceeded") from None
        try:
            try:
                head = _receive(connection)
            except OSError:
                head = None
            pairs = None if head is None else callback(head)
            if pairs is None:
                connection.sendall(_page("404 Not Found", NOT_FOUND))
                strays += 1
                if strays >= MAX_STRAYS:
                    raise Refused("signin_refused")
                continue
            try:
                code = answer(pairs, state, issuer, iss_required)
            except Refused:
                connection.sendall(_page("400 Bad Request", REFUSED_PAGE))
                raise
            connection.sendall(_page("200 OK", RECEIVED))
            return code
        finally:
            with contextlib.suppress(OSError):
                connection.close()


def _client(ctx, kit, routes, folder):
    """The saved registration when it passes its checks, else a new one: (record, new or reused)."""
    try:
        return kit.store.load_client(folder, kit.wire.ISSUER, kit.wire.REDIRECT), "reused"
    except kit.store.Refused as refused:
        if refused.code == "credential_unsafe":
            raise
    return register(ctx, kit, routes, folder), "new"


def _exchange(ctx, kit, routes, client, code, verifier):
    """4.5 step 10: the code exchanged once; nothing is saved on any failure."""
    wire = kit.wire
    form = (("grant_type", "authorization_code"), ("code", code), ("redirect_uri", wire.REDIRECT))
    form += (
        ("client_id", client["client_id"]),
        ("code_verifier", verifier),
        ("resource", wire.RESOURCE),
    )
    reply = wire.token_post(ctx, routes, "T2", form)
    if 300 <= reply.status < 400 or 500 <= reply.status < 600:
        raise Refused("mailopoly_unavailable", http_status=reply.status)
    if reply.status != 200:
        error = wire.oauth_error(ctx, reply)
        if 400 <= reply.status < 500:
            raise Refused(
                "signin_refused",
                http_status=reply.status,
                **({"oauth_error": error} if error else {}),
            )
        raise Refused("bad_reply")
    return wire.token_reply(ctx, reply, True)


def verify(ctx, kit, routes, token, record, folder):
    """4.5 step 14: one verification session with the new token; it never undoes the save. A
    reflected credential writes the marker under the token.lock that sign-in holds (7.12)."""
    found = {"verification": "ok", "protocol_version": None, "tools": None, "admissible": None}
    try:
        session = kit.wire.Session(ctx, routes, token, False)
        ctx.session = session
        session.initialize()
        tools, _ = kit.catalog(ctx, session)
        requested = record["scope_source"] == "requested"
        found.update(protocol_version=session.version, tools=len(tools))
        states = [
            kit.admit.admission(t.descriptor, kit.admit.infer_category(t.descriptor), requested)[0]
            for t in tools
        ]
        found["admissible"] = sum(state == "ok" for state in states)
        name, version = (kit.clean(text, 64)[0] for text in session.server)
        ctx.say(
            "Mailopoly MCP "
            + json.dumps(session.version)
            + ", server "
            + json.dumps(name)
            + " "
            + json.dumps(version)
        )
        ctx.say("Tools: " + str(len(tools)) + ", admissible: " + str(found["admissible"]))
    except Exception as exc:
        code = getattr(exc, "code", None)
        found["verification"] = (
            code if isinstance(code, str) and code in kit.errors else "internal_error"
        )
        if code == "credential_reflected":
            with contextlib.suppress(Exception):
                kit.store.mark_reflected(folder, kit.model.utc_text(ctx.wall()))
            ctx.say(REFLECTED)
    ctx.end_session()
    return found


def sign_in(ctx, kit, options, values):
    """4.5: the user's own sign-in, steps 2 to 14."""
    store, wire, model = kit.store, kit.wire, kit.model
    routes = wire.table("D1", "D2", "R1", "T2", "M1", "M2")
    folder = store.config_folder(ctx.home)
    ctx.closers += [folder, store.lock(folder, "token.lock", "credential_unsafe")]
    try:
        listener = ctx.listener() if ctx.listener is not None else Listener()
    except OSError:
        raise Refused("port_busy") from None
    try:
        metadata = discover(ctx, kit, routes)
        ctx.say(CONSENT)
        client, registration = _client(ctx, kit, routes, folder)
        verifier, challenge, state = pkce()
        ctx.say("Open this address in your browser yourself; this script opens nothing:")
        ctx.say(address(wire, client["client_id"], challenge, state))
        ctx.say("Waiting up to 10 minutes for Mailopoly to return to " + wire.REDIRECT)
        code = wait(listener, state, wire.ISSUER, metadata["iss"], ctx.clock)
    finally:
        listener.close()
    ctx.deadline = ctx.clock() + kit.deadline
    value = _exchange(ctx, kit, routes, client, code, verifier)
    source = "granted" if value["scopes"] is not None else "requested"
    scopes = value["scopes"] if value["scopes"] is not None else list(wire.ALLOWED_SCOPES)
    ctx.say(
        "Granted scopes: "
        + json.dumps(scopes)
        + " ("
        + ("reported" if source == "granted" else "not reported")
        + ")"
    )
    ctx.say(
        "Access-token lifetime in seconds: "
        + json.dumps(value["expires_in"])
        + "; refresh token: yes"
    )
    statement = None
    if source == "requested":
        if ctx.ask(SEND_PROMPT) != "send unticked":
            ctx.say(REVOKE)
            raise Refused("input_invalid")
        statement = model.utc_text(ctx.wall())
    if ctx.ask("Save this sign-in? Type yes: ") != "yes":
        raise Refused("input_invalid")
    now = int(ctx.wall())
    lifetime = value["expires_in"]
    record = {"schema": "branespace.skill.mailopoly.token.v1", "client_id": client["client_id"]}
    record.update(refresh_token=value["refresh_token"], scopes=scopes, scope_source=source)
    record.update(access_token=value["access_token"] if lifetime is not None else None)
    record.update(
        expires_at=now + lifetime if lifetime is not None else None, send_unticked=statement
    )
    record.update(generation=secrets.token_hex(8), signed_in=model.utc_text(now))
    ctx.secrets += [
        ("access_token", value["access_token"]),
        ("refresh_token", value["refresh_token"]),
    ]
    store.save_token(folder, record, signin=True)
    data = {
        "credential": "saved",
        "scopes": scopes,
        "scope_source": source,
        "send_unticked": statement,
    }
    data.update(expires_in_seconds=lifetime, refresh_token=True, registration=registration)
    data["generation_changed"] = True
    deadline = ctx.wall() + (ctx.deadline - ctx.clock())
    if lifetime is not None and now + lifetime < deadline + 60:
        data.update(
            verification="token_too_short", protocol_version=None, tools=None, admissible=None
        )
    else:
        data.update(verify(ctx, kit, routes, value["access_token"], record, folder))
    return kit.ok(ctx, data, untrusted=False)


def _resolve(schema, node):
    """A schema with its local $ref followed; admitted schemas have no cycle (9.2)."""
    for _ in range(17):
        ref = node.get("$ref") if isinstance(node, dict) else None
        if not isinstance(ref, str) or not ref.startswith("#/"):
            break
        container, _, name = ref[2:].partition("/")
        node = (schema.get(container) or {}).get(name, {})
    return node if isinstance(node, dict) else {}


def _nested(schema, node, found, seen):
    """The names of the properties nested in a property's schema, through items, branches and
    references; each reference is expanded once."""
    for ref in (node.get("$ref"),) if isinstance(node.get("$ref"), str) else ():
        if ref in seen:
            return found
        seen.add(ref)
    node = _resolve(schema, node)
    inner = node.get("properties") if isinstance(node.get("properties"), dict) else {}
    children = list(inner.values())
    found += list(inner)
    children += [node[key] for key in ("items", "additionalProperties") if key in node]
    for key in ("anyOf", "oneOf", "allOf"):
        children += node[key] if isinstance(node.get(key), list) else []
    for child in children:
        if isinstance(child, dict):
            _nested(schema, child, found, seen)
    return found


def _shown(escape, value):
    """A server value for the terminal, ASCII-escaped, whole up to 8,192 characters; a longer one
    is marked as cut."""
    text = escape(value)
    rest = len(text) - SHOWN
    return text[:SHOWN] + (" [cut: " + str(rest) + " more characters]" if rest > 0 else "")


def _properties(schema):
    """The top-level properties: name, type, whether required, and the schema."""
    properties = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    required = schema.get("required") if isinstance(schema.get("required"), list) else []
    rows = []
    for name, inner in properties.items():
        inner = _resolve(schema, inner)
        kind = inner.get("type")
        if kind is None and isinstance(inner.get("anyOf"), list):
            kind = [
                branch.get("type", "(schema)") if isinstance(branch, dict) else "(schema)"
                for branch in inner["anyOf"]
            ]
        rows.append((name, kind if kind is not None else "(schema)", name in required, inner))
    return rows, required


def activate(ctx, kit, options, values):
    """8.6: the user activates one admissible tool as read or draft, typing its name, the keys
    the Agent may use and, for a read tool without annotations, the statement."""
    name, category, store, admit = options["tool"], options["category"], kit.store, kit.admit
    token = kit.token_step(ctx, kit.routes)
    session = kit.open_session(ctx, kit.routes, token)
    tools, _ = kit.catalog(ctx, session)
    ctx.end_session()
    found = [tool for tool in tools if tool.descriptor.name == name]
    if not found:
        raise Refused("tool_unknown")
    tool = found[0]
    requested = token.record["scope_source"] == "requested"
    state, reasons = admit.admission(tool.descriptor, category, requested)
    if state == "refused" or tool.schema is None:
        raise Refused("tool_refused", reasons=(reasons or ["schema_unsupported"])[:20])
    escape, schema = kit.dump, tool.descriptor.input_schema
    ctx.say("Tool: " + escape(name))
    for label, text in (
        ("Title", tool.descriptor.title),
        ("Description", tool.descriptor.description),
    ):
        if text is not None:
            ctx.say(label + ": " + _shown(escape, text))
    ctx.say(
        "Annotations: "
        + escape(tool.descriptor.annotations)
        + "; taskSupport: "
        + escape(tool.descriptor.task_support)
    )
    ctx.say("Hash: " + tool.descriptor.hash)
    rows, required = _properties(schema)
    for key, kind, needed, inner in rows:
        ctx.say("Property " + escape(key) + ": " + escape(kind) + (" (required)" if needed else ""))
        for label in ("title", "description", "enum", "default"):
            if label in inner:
                ctx.say("  " + label + ": " + _shown(escape, inner[label]))
        nested = _nested(schema, inner, [], set())
        if nested:
            ctx.say("  nested properties: " + _shown(escape, nested))
    ctx.say(
        "This tool will be callable by the Agent, one approved command at a time, as "
        + category
        + "."
    )
    if ctx.ask("Type the tool's name to activate it: ") != name:
        raise Refused("input_invalid")
    basis = "hint" if category == "read" else None
    if state == "needs_statement":
        ctx.say(NO_HINT)
        if ctx.ask("Type 'without hint' to activate it as a read tool anyway: ") != "without hint":
            raise Refused("input_invalid")
        basis = "typed"
    keys = sorted(set(ctx.ask("Argument keys the Agent may use, separated by spaces: ").split()))
    declared = {row[0] for row in rows}
    if any(key not in declared for key in keys) or any(key not in keys for key in required):
        raise Refused("input_invalid")
    defaults = [row[0] for row in rows if "default" in row[3] and row[0] not in keys]
    if defaults:
        ctx.say("Left out, so Mailopoly's defaults apply: " + _shown(escape, defaults))
        if ctx.ask("Type yes to activate with these defaults: ") != "yes":
            raise Refused("input_invalid")
    ctx.state = store.open_state(ctx.home, True)
    store.lock_state(ctx.state)
    entries = store.activations(ctx.state)
    entry = {
        "category": category,
        "hash": tool.descriptor.hash,
        "keys": keys,
        "read_only_basis": basis,
    }
    entries[name] = dict(entry, activated=kit.model.utc_text(ctx.wall()))
    store.put_activations(ctx.state, entries)
    return kit.ok(ctx, dict(entries[name], tool=name), untrusted=False)


def deactivate(ctx, kit, options, values):
    """Remove one activation after the user types the tool's name; no network. A draft tool's
    outstanding reviews end with it. Neither word lifts a block."""
    name, store = options["tool"], kit.store
    try:
        ctx.state = store.open_state(ctx.home, False)
    except store.Refused as refused:
        raise Refused(
            "not_activated" if refused.code == "state_missing" else refused.code
        ) from None
    store.lock_state(ctx.state)
    entries = store.activations(ctx.state)
    if name not in entries:
        raise Refused("not_activated")
    if ctx.ask("Type the tool's name to deactivate it: ") != name:
        raise Refused("input_invalid")
    category = entries.pop(name)["category"]
    store.put_activations(ctx.state, entries)
    store.drop_reviews(ctx.state, name)
    return kit.ok(ctx, {"tool": name, "category": category, "deactivated": True}, untrusted=False)


HANDLERS = {"sign-in": sign_in, "activate": activate, "deactivate": deactivate}
