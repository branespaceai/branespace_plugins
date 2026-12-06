"""The user's own sign-in of the Branespace zoom skill, run only in their own terminal.

zoom_rest.py loads this module by its explicit path, only for sign-in, after it has checked the
terminal, the turn-workspace tripwire and the private credential folder and taken its lock. This
module asks for the public client ID, makes the PKCE values, binds one listener to 127.0.0.1 on
a port the system picks, prints (never opens) Zoom's authorize address and waits up to 600
seconds for one callback with the right state; it answers with a fixed page and closes the
listener at once. zoom_rest.py then exchanges the code and checks the scopes and the identity;
this module shows the identity and asks the user to type yes before zoom_rest.py saves. This is
the only code of the skill that binds a socket. Standard library only, Python 3.9 or later.
"""

import base64
import contextlib
import hashlib
import hmac
import json
import secrets
import socket
import urllib.parse

AUTHORIZE_URL, LOOPBACK, VERSION = "https://zoom.us/oauth/authorize", "127.0.0.1", "0.2.0"
WAIT_SECONDS, READ_SECONDS, MAX_REQUEST, MAX_STRAYS, MAX_CODE = 600, 10, 8192, 10, 2048
_PAGE = "HTTP/1.1 {status}\r\nContent-Type: text/plain; charset=utf-8\r\n"
_PAGE += "Content-Length: {length}\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\n"
_PAGE += "Connection: close\r\n\r\n{body}"
RECEIVED = "Sign-in received. Return to the terminal.\n"
REFUSED, NOT_FOUND = "Sign-in refused.\n", "Not found.\n"


class Refused(Exception):
    """A refusal with a fixed code; it never carries a typed or received value."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def pkce():
    """(verifier, S256 challenge, state): 64 characters from 48 random bytes, and 22 from 16."""
    verifier = _b64(secrets.token_bytes(48))
    challenge = _b64(hashlib.sha256(verifier.encode("ascii")).digest())
    return verifier, challenge, _b64(secrets.token_bytes(16))


def address(client_id, redirect, challenge, state, scopes):
    """Zoom's authorize address with PKCE S256, the loopback redirect and the app's allow-list."""
    query = (("response_type", "code"), ("client_id", client_id), ("redirect_uri", redirect))
    query += (("code_challenge", challenge), ("code_challenge_method", "S256"), ("state", state))
    query += (("scope", " ".join(scopes)),)
    return AUTHORIZE_URL + "?" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote)


class Listener:
    """One TCP listener bound to 127.0.0.1 only, never 0.0.0.0 or ::."""

    def __init__(self):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.socket.bind((LOOPBACK, 0))
            self.socket.listen(4)
            self.port = self.socket.getsockname()[1]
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


def callback(head, port):
    """The query pairs of GET /callback?... with Host: 127.0.0.1:<port>, else None."""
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
    if hosts != [LOOPBACK + ":" + str(port)] or path != "/callback" or not separator:
        return None
    return urllib.parse.parse_qsl(query, keep_blank_values=True)


def _answer(connection, state, port):
    """The code of a valid callback; None for any other request, which gets a fixed 404."""
    try:
        head = _receive(connection)
    except OSError:
        head = None
    pairs = None if head is None else callback(head, port)
    if pairs is None:
        connection.sendall(_page("404 Not Found", NOT_FOUND))
        return None
    values = dict(pairs)
    given, code = values.get("state", ""), values.get("code", "")
    good = len(values) == len(pairs) and "error" not in values and 1 <= len(code) <= MAX_CODE
    good = good and hmac.compare_digest(given.encode("utf-8"), state.encode("ascii"))
    if not good or not all(33 <= ord(character) <= 126 for character in code):
        connection.sendall(_page("400 Bad Request", REFUSED))
        raise Refused("signin_refused")
    connection.sendall(_page("200 OK", RECEIVED))
    return code


def wait(listener, state, clock):
    """Accept connections for at most 600 seconds until one callback arrives; any other
    request gets a fixed 404, at most 10 of them. Returns the authorization code."""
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
            code = _answer(connection, state, listener.port)
        finally:
            with contextlib.suppress(OSError):
                connection.close()
        if code is not None:
            return code
        strays += 1
        if strays >= MAX_STRAYS:
            raise Refused("signin_refused")


def authorize(client_id, scopes, say, listener, clock):
    """Make the PKCE values, listen, print the address and wait for the callback; return
    (code, verifier, redirect_uri). The listener is closed as soon as the callback arrives."""
    verifier, challenge, state = pkce()
    try:
        server = Listener() if listener is None else listener()
    except OSError:
        raise Refused("network_error") from None
    try:
        redirect = "http://" + LOOPBACK + ":" + str(server.port) + "/callback"
        say("Open this address in your browser, sign in to Zoom and allow access:")
        say(address(client_id, redirect, challenge, state, scopes))
        say("Waiting up to 10 minutes for Zoom to return to " + redirect)
        return wait(server, state, clock), verifier, redirect
    finally:
        server.close()


def sign_in(ctx, app, folder, kit):
    """Steps 3 to 12 of the sign-in: the client ID, the callback, the code exchange (T2), the
    scope check, the identity (A1), the user's typed yes and the save. kit holds the transport,
    token and file functions of zoom_rest.py and zoom_store.py; nothing is saved on any doubt."""
    allowed = kit.model.READ_SCOPES if app == "read" else kit.model.WRITE_SCOPES
    client_id = ctx.ask("Public client ID of your Zoom app: ")
    if not kit.printable(client_id, 256) or ":" in client_id:
        raise Refused("input_invalid")
    code, verifier, redirect = authorize(client_id, allowed, ctx.say, ctx.listener, ctx.clock)
    ctx.deadline = ctx.clock() + kit.deadline
    form = (("grant_type", "authorization_code"), ("code", code), ("client_id", client_id))
    form += (("redirect_uri", redirect), ("code_verifier", verifier))
    reply = kit.token_post(ctx, kit.routes, "T2", form)
    if reply.status != 200:
        failure = kit.reply_failure(ctx, reply, token=True)
        code = "signin_refused" if failure.code == "credentials_refused" else failure.code
        raise kit.failure(code, **failure.extra)
    value = kit.token_checks(reply.body, True)
    granted = kit.model.scope_list(value["scope"])
    problem = kit.model.scope_problem(granted, app, "user", allowed)
    if problem is not None:
        raise kit.failure(problem[0], **problem[1])
    ctx.token = value["access_token"]
    shown, private = kit.projected(kit.model.user, kit.api(ctx, "A1", {"user": "me"}), "sign_in")
    mine, pin = (private["id"], private["account_id"]), None
    if app == "write":
        pin = kit.store.optional_credential(folder, "read")
    if pin is not None and pin.route == "user" and (pin.user_id, pin.account_id) != mine:
        raise kit.failure("host_mismatch")
    ctx.say("Zoom user ID " + mine[0] + ", account ID " + mine[1])
    ctx.say("Display name " + json.dumps(shown["display_name"]))
    if ctx.ask("Save this sign-in? Type yes: ") != "yes":
        raise Refused("input_invalid")
    saved = {"account_id": mine[1], "client_id": client_id, "refresh_token": value["refresh_token"]}
    kit.store.save_credential(folder, app, dict(saved, user_id=mine[0]), signin=True)
    return granted
