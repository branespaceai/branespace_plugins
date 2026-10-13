"""The user's own OAuth sign-in of the Branespace asana skill, run only in their own terminal.

asana_rest.py loads this module by its explicit path, only for sign-in, after it has checked that
stdin and stdout are terminals and that the credential folder is private. This module asks for
the client ID and secret of the user's own Asana app and for the code Asana shows, builds the
authorize address with PKCE and the out-of-band redirect, and creates token.json once, mode
0600, never replacing a file or following a link. It sends nothing itself: asana_rest.py makes
the code exchange and the scope check. Standard library only, Python 3.9 or later.
"""

import base64
import hashlib
import json
import os
import urllib.parse

AUTHORIZE_URL = "https://app.asana.com/-/oauth_authorize"
REDIRECT_URI = "urn:ietf:wg:oauth:2.0:oob"
TOKEN_FILE, MAX_CLIENT_ID, MAX_VALUE = "token.json", 256, 16384


class Refused(Exception):
    """A refusal with a fixed code; it never carries a typed value."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def present(folder):
    """Whether token.json exists in the folder, as anything, link or not."""
    try:
        os.stat(TOKEN_FILE, dir_fd=folder, follow_symlinks=False)
    except FileNotFoundError:
        return False
    except OSError:
        raise Refused("credential_unsafe") from None
    return True


def authorize_address(client_id, scopes, challenge, state):
    """The authorize address for the read scopes only, with PKCE S256 and the oob redirect."""
    query = (("client_id", client_id), ("redirect_uri", REDIRECT_URI), ("response_type", "code"))
    query += (("state", state), ("code_challenge_method", "S256"), ("code_challenge", challenge))
    query += (("scope", " ".join(scopes)),)
    return AUTHORIZE_URL + "?" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote)


def _typed(value, valid, maximum):
    value = value.strip() if isinstance(value, str) else None
    if not valid(value, maximum):
        raise Refused("input_invalid")
    return value


def save(folder, content):
    """Create token.json once, mode 0600, never replacing a file or following a link."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    try:
        handle = os.open(TOKEN_FILE, flags, 0o600, dir_fd=folder)
    except FileExistsError:
        raise Refused("credential_exists") from None
    try:
        while content:
            content = content[os.write(handle, content) :]
    finally:
        os.close(handle)


def sign_in(ask, valid, exchange, folder, scopes):
    """Ask for the app's client ID and secret and the code, exchange the code, then save.

    ask(prompt) reads one value without echo; valid(value, maximum) is the script's token rule;
    exchange(form) sends the code exchange and the scope check and returns (refresh token,
    granted scopes). Returns the granted scopes."""
    if present(folder):
        raise Refused("credential_exists")
    client_id = _typed(ask("Client ID of your Asana app (not shown): "), valid, MAX_CLIENT_ID)
    secret = _typed(ask("Client secret of your Asana app (not shown): "), valid, MAX_VALUE)
    verifier, state = _b64(os.urandom(32)), _b64(os.urandom(16))
    challenge = _b64(hashlib.sha256(verifier.encode("ascii")).digest())
    address = authorize_address(client_id, scopes, challenge, state)
    prompt = "Open this address in your browser and allow access:\n" + address + "\n"
    code = _typed(ask(prompt + "Then paste the code Asana shows (not shown): "), valid, MAX_VALUE)
    form = (("grant_type", "authorization_code"), ("client_id", client_id))
    form += (("client_secret", secret), ("redirect_uri", REDIRECT_URI), ("code", code))
    refresh, granted = exchange(form + (("code_verifier", verifier),))
    saved = {"client_id": client_id, "client_secret": secret, "refresh_token": refresh}
    save(folder, (json.dumps(saved, separators=(",", ":")) + "\n").encode("ascii"))
    return granted
