from __future__ import annotations

import base64
import contextlib
import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from typing import Any

CRM_SUPABASE_API_SCHEMA = "branespace_crm_api"
CRM_SUPABASE_MAX_REQUEST_BYTES = 128 * 1_024
CRM_SUPABASE_MAX_RESPONSE_BYTES = 4 * 1_024 * 1_024
CRM_SUPABASE_TIMEOUT_SECONDS = 30
CRM_SUPABASE_USER_AGENT = "branespace-crm-simple/0.4"
CRM_SUPABASE_MAX_EDGE_REQUEST_BYTES = 1_024 * 1_024

_RPC_FUNCTIONS = frozenset(
    (
        "authority_status",
        "query_records",
        "read_record",
        "apply_record_command",
        "inspect_action",
        "semantic_snapshot",
    )
)
_EDGE_FUNCTIONS = frozenset(("crm-semantic-query", "crm-semantic-readiness"))
_LEGACY_JWT_PATTERN = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")
_SECRET_KEY_PATTERN = re.compile(r"^sb_secret_[A-Za-z0-9_-]+$")
_DNS_NAME_PATTERN = re.compile(
    r"^(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$"
)


class SupabaseTransportError(RuntimeError):
    """Secret-free base error for the CRM Supabase boundary."""


class SupabaseTransportRejected(SupabaseTransportError, ValueError):
    pass


class SupabaseTransportUnavailable(SupabaseTransportError):
    pass


class SupabaseAuthenticationRejected(SupabaseTransportUnavailable):
    pass


class SupabaseSchemaUnavailable(SupabaseTransportUnavailable):
    pass


class SupabaseRateLimited(SupabaseTransportUnavailable):
    pass


class SupabaseMutationOutcomeUnknown(SupabaseTransportUnavailable):
    pass


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


class SupabaseRpcTransport:
    def __init__(
        self,
        *,
        project_url: str,
        secret_key: str,
        timeout_seconds: int = CRM_SUPABASE_TIMEOUT_SECONDS,
        opener: Any | None = None,
    ) -> None:
        self._project_origin = _validated_project_origin(project_url)
        self._headers = _credential_headers(secret_key)
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 120:
            raise SupabaseTransportRejected("Supabase timeout is invalid.")
        self._timeout_seconds = timeout_seconds
        self._opener = opener or urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            _RejectRedirects(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()),
            urllib.request.HTTPHandler(),
        )

    def post_rpc(
        self,
        function_name: str,
        payload: Mapping[str, Any],
        *,
        mutation: bool,
    ) -> Mapping[str, Any]:
        if function_name not in _RPC_FUNCTIONS:
            raise SupabaseTransportRejected("Supabase RPC function is not admitted.")
        return self._post_json(
            path="/rest/v1/rpc/" + function_name,
            payload=payload,
            mutation=mutation,
            maximum_request_bytes=CRM_SUPABASE_MAX_REQUEST_BYTES,
            content_profile=CRM_SUPABASE_API_SCHEMA,
        )

    def post_edge_function(
        self,
        function_name: str,
        payload: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        if function_name not in _EDGE_FUNCTIONS:
            raise SupabaseTransportRejected("Supabase Edge Function is not admitted.")
        return self._post_json(
            path="/functions/v1/" + function_name,
            payload=payload,
            mutation=False,
            maximum_request_bytes=CRM_SUPABASE_MAX_EDGE_REQUEST_BYTES,
            content_profile=None,
        )

    def _post_json(
        self,
        *,
        path: str,
        payload: Mapping[str, Any],
        mutation: bool,
        maximum_request_bytes: int,
        content_profile: str | None,
    ) -> Mapping[str, Any]:
        body = _canonical_request_bytes(payload, maximum_bytes=maximum_request_bytes)
        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "identity",
            "Content-Type": "application/json",
            "User-Agent": CRM_SUPABASE_USER_AGENT,
            **self._headers,
        }
        if content_profile is not None:
            headers["Content-Profile"] = content_profile
        request = urllib.request.Request(
            self._project_origin + path,
            data=body,
            headers=headers,
            method="POST",
        )
        try:
            response = self._opener.open(request, timeout=self._timeout_seconds)
            with response:
                status = int(response.status)
                try:
                    raw = _read_bounded(response, CRM_SUPABASE_MAX_RESPONSE_BYTES)
                except SupabaseTransportUnavailable:
                    if mutation:
                        raise SupabaseMutationOutcomeUnknown(
                            "The remote mutation outcome is unknown."
                        ) from None
                    raise
        except urllib.error.HTTPError as exc:
            with contextlib.suppress(Exception):
                _read_bounded(exc, 64 * 1_024)
            if mutation and (exc.code == 408 or exc.code >= 500 or 300 <= exc.code < 400):
                raise SupabaseMutationOutcomeUnknown(
                    "The remote mutation outcome is unknown."
                ) from None
            raise _http_failure(exc.code) from None
        except TimeoutError, urllib.error.URLError, OSError:
            if mutation:
                raise SupabaseMutationOutcomeUnknown(
                    "The remote mutation outcome is unknown."
                ) from None
            raise SupabaseTransportUnavailable(
                "The remote record authority is unavailable."
            ) from None
        except SupabaseTransportUnavailable:
            raise
        except Exception:
            if mutation:
                raise SupabaseMutationOutcomeUnknown(
                    "The remote mutation outcome is unknown."
                ) from None
            raise SupabaseTransportUnavailable(
                "The remote record authority is unavailable."
            ) from None

        if not 200 <= status < 300:
            if mutation and status >= 500:
                raise SupabaseMutationOutcomeUnknown("The remote mutation outcome is unknown.")
            raise _http_failure(status)
        try:
            decoded = json.loads(
                raw.decode("utf-8", errors="strict"),
                object_pairs_hook=_reject_duplicate_pairs,
                parse_constant=_reject_non_finite_number,
            )
        except UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError:
            if mutation:
                raise SupabaseMutationOutcomeUnknown(
                    "The remote mutation outcome is unknown."
                ) from None
            raise SupabaseTransportUnavailable(
                "The remote record authority returned an invalid response."
            ) from None
        if not isinstance(decoded, Mapping):
            if mutation:
                raise SupabaseMutationOutcomeUnknown("The remote mutation outcome is unknown.")
            raise SupabaseTransportUnavailable(
                "The remote record authority returned an invalid response."
            )
        return decoded


def _validated_project_origin(value: str) -> str:
    if type(value) is not str or not value or value != value.strip() or len(value) > 2_048:
        raise SupabaseTransportRejected("Supabase project URL is invalid.")
    if _contains_forbidden_text(value):
        raise SupabaseTransportRejected("Supabase project URL is invalid.")
    try:
        parsed = urllib.parse.urlsplit(value)
        port = parsed.port
    except ValueError:
        raise SupabaseTransportRejected("Supabase project URL is invalid.") from None
    if (
        parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
        or not parsed.hostname
    ):
        raise SupabaseTransportRejected("Supabase project URL is invalid.")
    loopback = parsed.hostname.casefold() in {"127.0.0.1", "localhost", "::1"}
    if parsed.scheme != "https" and not (parsed.scheme == "http" and loopback):
        raise SupabaseTransportRejected("Supabase project URL must use HTTPS or loopback HTTP.")
    if port is not None and not 1 <= port <= 65_535:
        raise SupabaseTransportRejected("Supabase project URL is invalid.")
    host = parsed.hostname.casefold()
    try:
        host.encode("ascii", errors="strict")
    except UnicodeEncodeError:
        raise SupabaseTransportRejected("Supabase project URL is invalid.") from None
    if ":" not in host and _DNS_NAME_PATTERN.fullmatch(host) is None:
        raise SupabaseTransportRejected("Supabase project URL is invalid.")
    if ":" in host:
        host = f"[{host}]"
    authority = host if port is None else f"{host}:{port}"
    return urllib.parse.urlunsplit((parsed.scheme, authority, "", "", ""))


def _credential_headers(secret_key: str) -> dict[str, str]:
    if (
        type(secret_key) is not str
        or not secret_key
        or secret_key != secret_key.strip()
        or len(secret_key) > 8_192
        or _contains_forbidden_text(secret_key)
    ):
        raise SupabaseTransportRejected("Supabase secret key is invalid.")
    if _SECRET_KEY_PATTERN.fullmatch(secret_key) is not None:
        return {"apikey": secret_key}
    if _LEGACY_JWT_PATTERN.fullmatch(secret_key) is None:
        raise SupabaseTransportRejected(
            "Supabase key must be a secret key or legacy service-role JWT."
        )
    if _legacy_jwt_role(secret_key) != "service_role":
        raise SupabaseTransportRejected("Legacy Supabase JWT must carry the service_role role.")
    return {
        "apikey": secret_key,
        "Authorization": "Bearer " + secret_key,
    }


def _legacy_jwt_role(value: str) -> object:
    try:
        segment = value.split(".", 2)[1]
        padding = "=" * (-len(segment) % 4)
        raw = base64.urlsafe_b64decode(segment + padding)
        payload = json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=_reject_duplicate_pairs,
            parse_constant=_reject_non_finite_number,
        )
    except Exception:
        return None
    if not isinstance(payload, Mapping):
        return None
    return payload.get("role")


def _canonical_request_bytes(
    payload: Mapping[str, Any],
    *,
    maximum_bytes: int = CRM_SUPABASE_MAX_REQUEST_BYTES,
) -> bytes:
    if not isinstance(payload, Mapping):
        raise SupabaseTransportRejected("Supabase RPC payload must be an object.")
    try:
        encoded = json.dumps(
            payload,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8", errors="strict")
    except TypeError, ValueError, UnicodeEncodeError, RecursionError:
        raise SupabaseTransportRejected("Supabase RPC payload is invalid.") from None
    if type(maximum_bytes) is not int or maximum_bytes < 1 or len(encoded) > maximum_bytes:
        raise SupabaseTransportRejected("Supabase RPC payload exceeds its byte limit.")
    return encoded


def _read_bounded(response: Any, maximum_bytes: int) -> bytes:
    try:
        content_length = response.headers.get("Content-Length")
        if content_length is not None and int(content_length) > maximum_bytes:
            raise SupabaseTransportUnavailable("The remote response exceeds its byte limit.")
    except AttributeError, TypeError, ValueError:
        pass
    raw = response.read(maximum_bytes + 1)
    if len(raw) > maximum_bytes:
        raise SupabaseTransportUnavailable("The remote response exceeds its byte limit.")
    return raw


def _http_failure(status: int) -> SupabaseTransportUnavailable:
    if status in {401, 403}:
        return SupabaseAuthenticationRejected("Supabase authentication or access was rejected.")
    if status in {404, 406}:
        return SupabaseSchemaUnavailable("The exact CRM remote schema is unavailable.")
    if status == 429:
        return SupabaseRateLimited("The remote record authority is rate limited.")
    return SupabaseTransportUnavailable("The remote record authority is unavailable.")


def _reject_duplicate_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def _reject_non_finite_number(value: str) -> None:
    raise ValueError(f"non-finite JSON number: {value}")


def _contains_forbidden_text(value: str) -> bool:
    return any(
        ord(character) < 0x20 or ord(character) == 0x7F or 0xD800 <= ord(character) <= 0xDFFF
        for character in value
    )


__all__ = (
    "CRM_SUPABASE_API_SCHEMA",
    "CRM_SUPABASE_MAX_REQUEST_BYTES",
    "CRM_SUPABASE_MAX_EDGE_REQUEST_BYTES",
    "CRM_SUPABASE_MAX_RESPONSE_BYTES",
    "CRM_SUPABASE_TIMEOUT_SECONDS",
    "SupabaseAuthenticationRejected",
    "SupabaseMutationOutcomeUnknown",
    "SupabaseRateLimited",
    "SupabaseRpcTransport",
    "SupabaseSchemaUnavailable",
    "SupabaseTransportError",
    "SupabaseTransportRejected",
    "SupabaseTransportUnavailable",
)
