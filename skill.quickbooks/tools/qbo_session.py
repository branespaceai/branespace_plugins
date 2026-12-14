"""Keep the QuickBooks Online connections of the Branespace QuickBooks skill.

Run this program only yourself, in your own terminal: the Branespace Agent never
runs, reads or changes it, and it refuses to run without a terminal. It keeps
your Intuit app's client ID and secret and each company's refresh token in the
keyring (macOS: /usr/bin/security; Linux: /usr/bin/secret-tool) and writes
~/.config/brane-quickbooks/ENV-REALM.curl, mode 600, with one header line that
holds a one-hour access token for the skill's curl commands. Secrets reach the
keyring tools on standard input and Intuit inside HTTPS requests that Python
sends itself, never a command line, and this program never prints them.
Standard library only, Python 3.9 or newer. Not yet run against Intuit.
"""

import base64
import contextlib
import fcntl
import getpass
import json
import os
import re
import secrets
import socket
import ssl
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = "0.2.0"
SERVICE = "brane-quickbooks"
ENVIRONMENTS = ("sandbox", "production")
KEY_SETS = {"sandbox": "Development", "production": "Production"}
TOKEN_URL = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"
REVOKE_URL = "https://developer.api.intuit.com/v2/oauth2/tokens/revoke"
AUTHORIZE_URL = "https://appcenter.intuit.com/connect/oauth2"
SCOPE = "com.intuit.quickbooks.accounting"
REDIRECT_URI = "http://localhost:8765/callback"
SECURITY = "/usr/bin/security"
SECRET_TOOL = "/usr/bin/secret-tool"
USER_AGENT = "brane-quickbooks-helper/" + VERSION
TIMEOUT = 60
KEYRING_TIMEOUT = 300
MAX_REPLY = 65536
PLATFORM = sys.platform
TLS_VARIABLES = {"SSL_CERT_FILE", "SSL_CERT_DIR", "SSLKEYLOGFILE"}  # other CAs or a TLS key log

# Intuit documents at most 4,096 characters for an access token and 512 for a refresh token and
# an authorization code; the characters are inferred from its examples. A first character that
# is a letter or digit keeps a value from reading as an option on the keyring tool's line.
ACCESS = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{15,4095}")
REFRESH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{15,511}")
CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{7,511}")
CLIENT = re.compile(r"[A-Za-z0-9]{8,128}")
REALM = re.compile(r"[1-9][0-9]{0,19}")
ERROR_CODE = re.compile(r"[a-z_]{1,40}")
TID = re.compile(r"[A-Za-z0-9-]{1,64}")
KEYRING_VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]*")
SHAPES = {"credentials": 2, "connect": 2, "authorize": 2, "refresh": 3, "status": 3,
          "disconnect": 3}

USAGE = """Use, in your own terminal only:
  python3 qbo_session.py credentials ENV       save your app's client ID and secret
  python3 qbo_session.py connect ENV           paste a refresh token from the Playground
  python3 qbo_session.py authorize sandbox     sign in through a localhost redirect
  python3 qbo_session.py refresh ENV REALM     before each session and after HTTP 401
  python3 qbo_session.py status ENV REALM      show what is saved, offline
  python3 qbo_session.py disconnect ENV REALM  revoke and delete the local copies
ENV is sandbox or production; REALM is the company's realm ID."""

MESSAGES = {
    "usage": USAGE,
    "terminal": "Run this only yourself, in your own terminal. Nothing was done.",
    "platform": "This helper runs on macOS and Linux only.",
    "folder": "~/.config/brane-quickbooks must be your own folder, not a link. Nothing was saved.",
    "realm": "A realm ID is 1 to 20 digits, not starting with 0. Nothing was saved.",
    "authorize": "authorize is for sandbox companies only; connect a production company with "
                 "connect.",
    "busy": "Another run of this helper holds the lock; wait for it to end. Nothing was sent.",
    "client": "A client ID and a client secret are 8 to 128 letters and digits. Nothing was "
              "saved.",
    "no_client": "The keyring gave no client ID and secret of your app's {keys} keys: allow its "
                 "dialog, or run: credentials {env}. Nothing was sent.",
    "tokens": "That is not a refresh token from Intuit. Nothing was saved.",
    "no_connection": "The keyring gave no refresh token for this company: allow its dialog, "
                     "or run connect or authorize. Nothing was sent.",
    "refresh_failed": "The last refresh failed or was cut off, and this helper never repeats one. "
                      "Connect the company again with new tokens. Nothing was sent.",
    "keyring_again": "The keyring did not keep what you entered: allow its dialog, never Always "
                     "Allow, and run {command} again. Nothing was sent.",
    "mark": "Could not write in ~/.config/brane-quickbooks, so nothing was sent.",
    "keyring_write": "The keyring did not keep the refresh token, so the connection may be lost "
                     "and is marked as failed. Connect the company again.",
    "not_sent": "Intuit could not be reached (no name resolution or no connection); nothing "
                "was sent. Try again later.",
    "certificate": "Python could not check Intuit's certificate, so nothing was sent: with "
                   "Python from python.org on macOS, run its Install Certificates command once.",
    "variables": "SSL_CERT_FILE, SSL_CERT_DIR or SSLKEYLOGFILE is set: run this without them. "
                 "Nothing was sent.",
    "address": "That is not the address Intuit sent your browser to. Nothing was sent; run "
               "authorize again.",
    "state": "That address belongs to another sign-in. Nothing was sent; run authorize again.",
    "denied": "Intuit reports that the sign-in was not completed. Nothing was sent.",
}


class Refused(Exception):
    """A refusal before anything that matters was sent; it never carries a secret."""

    def __init__(self, code, **values):
        super().__init__(code)
        self.code, self.values = code, values

    def message(self):
        return MESSAGES[self.code].format(**self.values)


class Failed(Exception):
    """A request that reached, or may have reached, Intuit and brought no usable tokens."""

    def __init__(self, code, status=None, error="", tid=""):
        super().__init__(code)
        self.code, self.status, self.error, self.tid = code, status, error, tid
        self.stage = "refresh"

    def message(self):
        facts = [f"HTTP {self.status}"] if self.status is not None else []
        facts += ["error " + self.error] if self.error else []
        facts += ["intuit_tid " + self.tid] if self.tid else []
        if self.code == "network":
            facts.append("the connection broke after the request may have arrived")
        if self.code == "reply":
            facts.append("the reply did not hold the expected tokens")
        text = "Intuit did not return new tokens (" + "; ".join(facts) + ")."
        if self.stage == "authorize":
            return text + " The code is used up; run authorize again."
        return (text + " This helper never repeats a refresh: Intuit asks for refreshes one at "
                "a time and may end the connection after a repeated one. The connection is "
                "marked as failed; connect the company again with new tokens.")


def _say(text, error=False):
    print(text, file=sys.stderr if error else sys.stdout)


def _interactive():
    return sys.stdin.isatty() and sys.stdout.isatty()


def _ask(prompt):
    return getpass.getpass(prompt)


def _now():
    return time.time()


def _run(command, stdin):
    return subprocess.run(command, input=stdin, capture_output=True, text=True,
                          timeout=KEYRING_TIMEOUT, check=False)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse every redirect: it then answers as an HTTP error."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _opener():
    # No proxy from the environment, as for the skill's curl commands; certificates are checked.
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()))


OPENER = _opener()


def parse_args(argv):
    """Return (command, ENV, REALM or None) for one documented shape, or refuse."""
    argv = list(argv)
    if not argv or argv[0] not in SHAPES or len(argv) != SHAPES[argv[0]]:
        raise Refused("usage")
    command, env = argv[0], argv[1]
    if env not in ENVIRONMENTS:
        raise Refused("usage")
    if command == "authorize" and env != "sandbox":
        raise Refused("authorize")
    realm = argv[2] if len(argv) == 3 else None
    if realm is not None and not REALM.fullmatch(realm):
        raise Refused("realm")
    return command, env, realm


def folder_path():
    return os.path.join(os.path.expanduser("~"), ".config", SERVICE)


def private_folder():
    """The folder, created with mode 700 when missing; never a link or someone else's."""
    path = folder_path()
    os.makedirs(path, mode=0o700, exist_ok=True)
    info = os.lstat(path)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
        raise Refused("folder")
    os.chmod(path, 0o700)
    return path


def write_private(folder, name, text):
    """Replace folder/name with text in one step, mode 600, never following a link."""
    target = os.path.join(folder, name)
    temporary = os.path.join(folder, f".{name}.{secrets.token_hex(8)}.tmp")
    handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(handle, 0o600)
        data = text.encode("ascii")
        while data:
            data = data[os.write(handle, data):]
        os.fsync(handle)
    finally:
        os.close(handle)
    try:
        os.replace(temporary, target)
    except BaseException:
        remove(folder, os.path.basename(temporary))
        raise
    directory = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def remove(folder, name):
    with contextlib.suppress(FileNotFoundError):
        os.unlink(os.path.join(folder, name))


class Lock:
    """An exclusive lock per company or per key set; a second run refuses at once."""

    def __init__(self, folder, name):
        self.path, self.handle = os.path.join(folder, name + ".lock"), None

    def __enter__(self):
        handle = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(handle)
            raise Refused("busy") from None
        self.handle = handle
        return self

    def __exit__(self, kind, value, trace):
        fcntl.flock(self.handle, fcntl.LOCK_UN)
        os.close(self.handle)
        return False


def mark_failed(folder, account, code):
    """Mark the company before a new refresh token is saved; save() clears it (best effort)."""
    try:
        write_private(folder, account + ".failed", code + "\n")
    except OSError:
        _say("Could not write the mark that guards the new tokens: if this run ends in an error "
             "or is cut off, connect the company again before any refresh.", error=True)


def _keyring_command(action, account):
    if PLATFORM == "darwin":
        if action == "read":
            return [SECURITY, "find-generic-password", "-s", SERVICE, "-a", account, "-w"]
        if action == "delete":
            return [SECURITY, "delete-generic-password", "-s", SERVICE, "-a", account]
        return [SECURITY, "-i"]
    if PLATFORM.startswith("linux"):
        if action == "read":
            return [SECRET_TOOL, "lookup", "service", SERVICE, "account", account]
        if action == "delete":
            return [SECRET_TOOL, "clear", "service", SERVICE, "account", account]
        return [SECRET_TOOL, "store", "--label=" + SERVICE + " " + account, "service", SERVICE,
                "account", account]
    raise Refused("platform")


def keyring_read(account):
    """The saved value, or "" when there is none or the keyring refused."""
    result = _run(_keyring_command("read", account), "")
    return result.stdout.strip() if result.returncode == 0 else ""


def keyring_delete(account):
    _run(_keyring_command("delete", account), "")


def keyring_write(account, value, replace, again=None):
    """Save value on the tool's standard input, then read it back; refuse naming what to rerun."""
    refusal = Refused("keyring_again", command=again) if again else Refused("keyring_write")
    if not KEYRING_VALUE.fullmatch(value):
        raise refusal
    if replace:
        keyring_delete(account)
    # security's interactive mode reads the command on standard input, so the value is in no
    # command line; -T "" lets no program read the item without asking (not verified).
    darwin = f'add-generic-password -U -s {SERVICE} -a {account} -T "" -w {value}\n'
    _run(_keyring_command("write", account), darwin if PLATFORM == "darwin" else value)
    if keyring_read(account) != value:
        raise refusal


def read_client(env):
    client_id, _, secret = keyring_read(env + "-client").partition(":")
    if not (CLIENT.fullmatch(client_id) and CLIENT.fullmatch(secret)):
        raise Refused("no_client", env=env, keys=KEY_SETS[env])
    return client_id, secret


def post(url, headers, body):
    """POST body once; return (status, headers, at most MAX_REPLY + 1 bytes)."""
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        reply = OPENER.open(request, timeout=TIMEOUT)
    except urllib.error.HTTPError as error:
        try:
            return error.code, error.headers, error.read(MAX_REPLY + 1)
        finally:
            error.close()
    try:
        return reply.status, reply.headers, reply.read(MAX_REPLY + 1)
    finally:
        reply.close()


def _not_sent(error):
    """The refusal for a request that ended before it was sent, or None when it may not have."""
    reason = getattr(error, "reason", None)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return "certificate"
    return "not_sent" if isinstance(reason, (socket.gaierror, ConnectionRefusedError)) else None


def _basic(client_id, secret):
    pair = (client_id + ":" + secret).encode("ascii")
    return "Basic " + base64.b64encode(pair).decode("ascii")


def _json_object(data):
    if not data or len(data) > MAX_REPLY:
        return None
    try:
        value = json.loads(data.decode("utf-8"))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _tid(headers):
    value = headers.get("intuit_tid") if headers is not None else None
    return value if isinstance(value, str) and TID.fullmatch(value) else ""


def _lifetime(value):
    return value if type(value) is int and 0 <= value <= 10 ** 10 else None


def parse_tokens(answer, tid=""):
    """The tokens and lifetimes of a token reply, or Failed when anything is off."""
    if not isinstance(answer, dict):
        raise Failed("reply", 200, "", tid)
    access, refresh = answer.get("access_token"), answer.get("refresh_token")
    kind, expires = answer.get("token_type"), answer.get("expires_in")
    if not (isinstance(access, str) and ACCESS.fullmatch(access)
            and isinstance(refresh, str) and REFRESH.fullmatch(refresh)
            and isinstance(kind, str) and kind.lower() == "bearer"
            and type(expires) is int and 60 <= expires <= 86400):
        raise Failed("reply", 200, "", tid)
    return {"access": access, "refresh": refresh, "expires_in": expires,
            "refresh_expires_in": _lifetime(answer.get("x_refresh_token_expires_in")),
            "hard_expires_in": _lifetime(answer.get("x_refresh_token_hard_expires_in"))}


def token_request(client_id, secret, form):
    """One POST to the token endpoint with HTTP Basic client authentication and a form body."""
    headers = {"Authorization": _basic(client_id, secret), "Accept": "application/json",
               "Content-Type": "application/x-www-form-urlencoded",
               "x-include-refresh-token-hard-expires-in": "true", "User-Agent": USER_AGENT}
    body = urllib.parse.urlencode(form).encode("ascii")
    try:
        status, reply_headers, data = post(TOKEN_URL, headers, body)
    except urllib.error.URLError as error:
        if _not_sent(error):
            raise Refused(_not_sent(error)) from None
        raise Failed("network") from None
    except Exception:
        raise Failed("network") from None
    tid, answer = _tid(reply_headers), _json_object(data)
    if status != 200:
        error = answer.get("error") if answer else None
        error = error if isinstance(error, str) and ERROR_CODE.fullmatch(error) else ""
        raise Failed("http", status, error, tid)
    return parse_tokens(answer, tid)


def revoke(client_id, secret, token):
    """Ask Intuit once to revoke the token, which also disconnects the app; True on HTTP 200."""
    headers = {"Authorization": _basic(client_id, secret), "Accept": "application/json",
               "Content-Type": "application/json", "User-Agent": USER_AGENT}
    try:
        status, _, _ = post(REVOKE_URL, headers, json.dumps({"token": token}).encode("ascii"))
    except Exception:
        return False
    return status == 200


def authorize_address(client_id, state):
    query = (("client_id", client_id), ("response_type", "code"), ("scope", SCOPE),
             ("redirect_uri", REDIRECT_URI), ("state", state))
    return AUTHORIZE_URL + "?" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote)


def parse_redirect(pasted, state):
    """The code and realm ID of the address Intuit redirected to, checked against state."""
    parts, expected = urllib.parse.urlsplit(pasted), urllib.parse.urlsplit(REDIRECT_URI)
    if (parts.scheme, parts.netloc, parts.path, parts.fragment) != (
            expected.scheme, expected.netloc, expected.path, ""):
        raise Refused("address")
    try:
        pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=True,
                                       strict_parsing=True, max_num_fields=20)
    except ValueError:
        raise Refused("address") from None
    values = dict(pairs)
    if len(values) != len(pairs):
        raise Refused("address")
    if "error" in values:
        raise Refused("denied")
    if not secrets.compare_digest(values.get("state", "").encode("utf-8"),
                                  state.encode("utf-8")):
        raise Refused("state")
    code, realm = values.get("code", ""), values.get("realmId", "")
    if not (CODE.fullmatch(code) and REALM.fullmatch(realm)):
        raise Refused("address")
    return code, realm


def curl_line(access):
    return f'header = "Authorization: Bearer {access}"\n'


def save(folder, env, realm, tokens, replace):
    """Keep the (possibly new) refresh token before anything else and only then clear any
    failed mark, then replace the curl file and the lifetimes."""
    account = env + "-" + realm
    keyring_write(account, tokens["refresh"], replace)
    remove(folder, account + ".failed")
    write_private(folder, account + ".curl", curl_line(tokens["access"]))
    state = {"saved_at": int(_now()), "expires_in": tokens.get("expires_in"),
             "refresh_expires_in": tokens.get("refresh_expires_in"),
             "hard_expires_in": tokens.get("hard_expires_in")}
    write_private(folder, account + ".json", json.dumps(state, sort_keys=True) + "\n")
    path = os.path.join(folder, account + ".curl")
    if tokens.get("expires_in") is None:
        _say(f"Wrote {path} (mode 600). Its access token works until at most 60 minutes after "
             "Intuit issued it; run refresh when the skill reports HTTP 401.")
    else:
        _say(f"Wrote {path} (mode 600). Its access token works for about "
             f"{tokens['expires_in'] // 60} minutes.")
    if tokens.get("refresh_expires_in") is not None:
        _say(f"The saved refresh token lasts {tokens['refresh_expires_in'] // 86400} more days "
             "unless it is used.")
    if tokens.get("hard_expires_in") is not None:
        _say(f"The connection ends at the latest in {tokens['hard_expires_in'] // 86400} days; "
             "then connect again.")


def credentials(env):
    keys = KEY_SETS[env]
    client_id = _ask(f"Client ID of your app's {keys} keys (not shown): ").strip()
    secret = _ask(f"Client secret of your app's {keys} keys (not shown): ").strip()
    if not (CLIENT.fullmatch(client_id) and CLIENT.fullmatch(secret)) or client_id == secret:
        raise Refused("client")
    folder = private_folder()
    with Lock(folder, env + "-client"):
        keyring_write(env + "-client", client_id + ":" + secret, True, "credentials")
    _say(f"Saved the client ID and secret of your app's {keys} keys in the keyring.")


def connect(env):
    """Save a refresh token from the Playground, then refresh once: an access token may have
    4,096 characters, and a macOS terminal line holds 1,023, so none is ever pasted."""
    client_id, secret = read_client(env)
    realm = _ask("Realm ID of the company (not shown): ").strip()
    if not REALM.fullmatch(realm):
        raise Refused("realm")
    refresh_token = _ask("Refresh token from the OAuth 2.0 Playground (not shown): ").strip()
    if not REFRESH.fullmatch(refresh_token):
        raise Refused("tokens")
    folder, account = private_folder(), env + "-" + realm
    with Lock(folder, account):
        keyring_write(account, refresh_token, True, "connect")
        remove(folder, account + ".failed")
        _say("Saved the refresh token. Never press the Playground's Refresh Access Token for "
             "this company again: from now on only this helper refreshes it.")
        exchange(folder, env, realm, client_id, secret, refresh_token)


def authorize(env):
    client_id, secret = read_client(env)
    state = secrets.token_urlsafe(24)
    _say("Open this address in your browser, sign in to Intuit, choose the sandbox company and "
         "allow access:")
    _say(authorize_address(client_id, state))
    _say(f"Your browser then fails to open {REDIRECT_URI}; copy the whole address from its "
         "address bar.")
    code, realm = parse_redirect(_ask("Paste that address here (not shown): ").strip(), state)
    folder = private_folder()
    with Lock(folder, env + "-" + realm):
        form = {"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT_URI}
        try:
            tokens = token_request(client_id, secret, form)
        except Failed as failure:
            failure.stage = "authorize"
            raise
        mark_failed(folder, env + "-" + realm, "save")  # save clears it once the token is kept
        save(folder, env, realm, tokens, replace=True)
    _say(f"Connected company {realm}.")


def exchange(folder, env, realm, client_id, secret, token):
    """Refresh once; its failed mark comes first, so not even a killed run sends a token twice."""
    mark = env + "-" + realm + ".failed"
    try:
        write_private(folder, mark, "pending\n")
    except OSError:
        raise Refused("mark") from None
    try:
        form = {"grant_type": "refresh_token", "refresh_token": token}
        tokens = token_request(client_id, secret, form)
    except Refused as refusal:
        if refusal.code in ("not_sent", "certificate"):
            remove(folder, mark)
        raise
    save(folder, env, realm, tokens, replace=False)


def refresh(env, realm):
    folder, account = private_folder(), env + "-" + realm
    with Lock(folder, account):
        if os.path.lexists(os.path.join(folder, account + ".failed")):
            raise Refused("refresh_failed")
        client_id, secret = read_client(env)
        stored = keyring_read(account)
        if not REFRESH.fullmatch(stored):
            raise Refused("no_connection")
        exchange(folder, env, realm, client_id, secret, stored)


def status(env, realm):
    folder, account, now = folder_path(), env + "-" + realm, _now()
    path = os.path.join(folder, account + ".curl")
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        _say(f"No config file {path}; run connect or authorize.")
    else:
        mode = stat.S_IMODE(info.st_mode)
        kind = "a file" if stat.S_ISREG(info.st_mode) else "not a regular file"
        note = "" if mode == 0o600 else " (expected 600)"
        age = max(0, int(now - info.st_mtime) // 60)
        _say(f"Config file {path}: {kind}, mode {mode:03o}{note}, written {age} minutes ago; "
             "its access token lasts about 60 minutes.")
    try:
        with open(os.path.join(folder, account + ".json"), encoding="ascii") as handle:
            saved = json.load(handle)
    except (OSError, ValueError):
        saved = None
    if isinstance(saved, dict) and type(saved.get("saved_at")) is int:
        for key, text in (("refresh_expires_in", "The refresh token lasts about {} more days."),
                          ("hard_expires_in", "The connection ends at the latest in {} days.")):
            if type(saved.get(key)) is int:
                _say(text.format(max(0, (saved["saved_at"] + saved[key] - int(now)) // 86400)))
    if os.path.lexists(os.path.join(folder, account + ".failed")):
        _say("The last refresh failed or was cut off: connect the company again first.")
    _say("status reads no keyring item and contacts no one.")


def disconnect(env, realm):
    folder = private_folder()
    account = env + "-" + realm
    revoked = False
    with Lock(folder, account):
        stored = keyring_read(account)
        if REFRESH.fullmatch(stored):
            try:
                client_id, secret = read_client(env)
            except Refused:
                client_id = secret = ""
            revoked = bool(client_id) and revoke(client_id, secret, stored)
        keyring_delete(account)
        for suffix in (".curl", ".json", ".failed"):
            remove(folder, account + suffix)
    if revoked:
        _say("Intuit revoked the connection, which also disconnects your app from the company.")
    else:
        _say("Intuit did not confirm a revocation: disconnect the app in QuickBooks yourself.")
    _say(f"Deleted the saved refresh token and the config file of company {realm}.")


COMMANDS = {"credentials": credentials, "connect": connect, "authorize": authorize}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        if not _interactive():
            raise Refused("terminal")
        if PLATFORM != "darwin" and not PLATFORM.startswith("linux"):
            raise Refused("platform")
        command, env, realm = parse_args(argv)
        if command not in ("credentials", "status") and TLS_VARIABLES & set(os.environ):
            raise Refused("variables")
        if command in COMMANDS:
            COMMANDS[command](env)
        else:
            {"refresh": refresh, "status": status, "disconnect": disconnect}[command](env, realm)
        return 0
    except Refused as refusal:
        _say(refusal.message(), error=True)
        return 2
    except Failed as failure:
        _say(failure.message(), error=True)
        return 1
    except KeyboardInterrupt:
        _say("Stopped. A refresh that was under way counts as failed: connect the company "
             "again before the next refresh.", error=True)
        return 130
    except Exception as error:
        _say(f"Unexpected error ({type(error).__name__}); nothing secret was printed.",
             error=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
