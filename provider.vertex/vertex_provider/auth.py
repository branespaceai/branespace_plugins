"""Explicit service-account credentials; no ambient files, metadata server or ADC."""

import base64
import json
import re
import time
import urllib.parse
import urllib.request

from vertex_provider.api import VertexProviderError, invalid_constant, unique_object
from vertex_provider.transport import VertexHttpTransportError, run_vertex_http_transport_process

TOKEN_URL = "https://oauth2.googleapis.com/token"


def encoded(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=")


def access_token(connection, *, timeout=30):
    deadline = time.monotonic() + timeout
    # Libraries are loaded only in the admitted provider invocation. The server
    # distribution already includes cryptography; no SDK or ambient auth chain.
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    try:
        raw = connection.require_secret("service_account_json").reveal()
        if type(raw) is not str or len(raw.encode()) > 16384:
            raise VertexProviderError()
        data = json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
        if type(data) is not dict or data.get("type") != "service_account":
            raise VertexProviderError()
        email = data.get("client_email")
        if type(email) is not str or not re.fullmatch(
            r"[a-z0-9._-]+@[a-z0-9.-]+\.iam\.gserviceaccount\.com", email
        ):
            raise VertexProviderError()
        if data.get("token_uri", TOKEN_URL) != TOKEN_URL:
            raise VertexProviderError()
        key = serialization.load_pem_private_key(data["private_key"].encode(), password=None)
        if not isinstance(key, rsa.RSAPrivateKey) or key.key_size < 2048:
            raise VertexProviderError()
        now = int(time.time())
        claims = {
            "iss": email,
            "scope": "https://www.googleapis.com/auth/cloud-platform",
            "aud": TOKEN_URL,
            "iat": now,
            "exp": now + 3600,
        }
        unsigned = (
            encoded(b'{"alg":"RS256","typ":"JWT"}')
            + b"."
            + encoded(json.dumps(claims, separators=(",", ":")).encode())
        )
        assertion = (
            unsigned + b"." + encoded(key.sign(unsigned, padding.PKCS1v15(), hashes.SHA256()))
        )
        body = urllib.parse.urlencode(
            {
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion.decode("ascii"),
            }
        ).encode()
        left = deadline - time.monotonic()
        if left <= 0:
            raise VertexHttpTransportError("timeout")
        response = run_vertex_http_transport_process(
            urllib.request.Request(
                TOKEN_URL,
                data=body,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            ),
            timeout=left,
            max_response_bytes=65536,
        )
        token = json.loads(
            response.decode(), object_pairs_hook=unique_object, parse_constant=invalid_constant
        )
        if type(token) is not dict:
            raise VertexProviderError()
        value = token.get("access_token")
        if (
            token.get("token_type") not in ("Bearer", "bearer")
            or type(token.get("expires_in")) is not int
            or not 1 <= token["expires_in"] <= 86400
            or type(value) is not str
            or not 1 <= len(value) <= 8192
            or any(ord(c) < 33 or ord(c) > 126 for c in value)
        ):
            raise VertexProviderError()
        return value
    except ValueError, TypeError, KeyError, UnicodeError, RecursionError:
        raise VertexProviderError() from None
