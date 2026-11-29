"""Fixed OpenRouter destinations, scoped credentials and strict bounded JSON."""

import json
import re
import urllib.request
from collections.abc import Mapping

from openrouter_provider.transport import (
    MODEL_PATH_PATTERN,
    OpenRouterHttpTransportError,
    failure_code_for_status,
    run_openrouter_http_transport_process,
)

PLUGIN_ID = "ai.branespace.provider.openrouter"
PROVIDER_ID = PLUGIN_ID + ".default"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
API_BASE = "https://openrouter.ai/api/v1"
CHAT_URL = API_BASE + "/chat/completions"
CATALOG_URL = API_BASE + "/models/user?limit=256"
MODEL_URL_PREFIX = API_BASE + "/model/"
MAX_INTEGER = 2**53 - 1
REASONING_EFFORTS = frozenset(
    ("default", "none", "minimal", "low", "medium", "high", "xhigh", "max")
)
SETTINGS_DEFAULTS = {
    "data_collection": "deny",
    "zero_data_retention": True,
    "reasoning_effort": "default",
    "image_token_estimate": 4096,
    "image_token_estimates": "{}",
}
_MODEL_ID = re.compile(MODEL_PATH_PATTERN)
# Never routed: OpenRouter's own namespace (routers, and cloaked models whose
# upstream provider is not disclosed) and Perplexity, whose models OpenRouter
# documents as having search built into their API, so ordinary inference
# searches the Web. No card field marks a model that always searches: a
# card's web_search_options or web_search price describes an optional,
# separately priced search, which this plugin never requests.
REFUSED_AUTHORS = frozenset(("openrouter", "perplexity"))


class OpenRouterProviderError(ValueError):
    def __init__(self):
        super().__init__("OpenRouter response or configuration was invalid")


def routable_model_id(value):
    """Exact author/slug ids only.

    Presets (@preset), rolling aliases (~), the :online web-search suffix,
    asynchronous :batch entries, unknown suffixes and the refused authors
    would change the destination or add an effect behind the selected id,
    so they are never sent.
    """
    return (
        type(value) is str
        and len(value) <= 255
        and _MODEL_ID.fullmatch(value) is not None
        and value.split("/", 1)[0].lower() not in REFUSED_AUTHORS
    )


def base_model_id(value):
    return value.partition(":")[0]


def model_url(model):
    if not routable_model_id(model):
        raise OpenRouterProviderError()
    return MODEL_URL_PREFIX + model


def require_settings(value):
    if not isinstance(value, Mapping) or set(value) - set(SETTINGS_DEFAULTS):
        raise OpenRouterProviderError()
    settings = SETTINGS_DEFAULTS | dict(value)
    if (
        type(settings["data_collection"]) is not str
        or settings["data_collection"] not in ("deny", "allow")
        or type(settings["zero_data_retention"]) is not bool
        or type(settings["reasoning_effort"]) is not str
        or settings["reasoning_effort"] not in REASONING_EFFORTS
        or type(settings["image_token_estimate"]) is not int
        or not 1 <= settings["image_token_estimate"] <= MAX_INTEGER
        or type(settings["image_token_estimates"]) is not str
        or len(settings["image_token_estimates"]) > 65536
    ):
        raise OpenRouterProviderError()
    return settings


def provider_preferences(settings):
    """Per-request routing limits. They can only narrow account-level settings."""
    preferences = {}
    if settings["data_collection"] == "deny":
        preferences["data_collection"] = "deny"
    if settings["zero_data_retention"]:
        preferences["zdr"] = True
    return preferences


def auth_headers(connection):
    # A missing, revoked or inaccessible credential fails closed; there is no
    # anonymous fallback even where OpenRouter documents optional authentication.
    # No app-attribution header (HTTP-Referer, X-OpenRouter-Title) is ever sent.
    value = connection.require_secret("api_key").reveal()
    if (
        type(value) is not str
        or not 1 <= len(value) <= 8192
        or any(ord(c) < 33 or ord(c) > 126 for c in value)
    ):
        raise OpenRouterProviderError()
    return {"Authorization": "Bearer " + value, "Accept": "application/json"}


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise OpenRouterProviderError()
        result[name] = value
    return result


def invalid_constant(_):
    raise OpenRouterProviderError()


def parse_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise OpenRouterProviderError() from None


def raise_body_error(value):
    """OpenRouter can report an error inside an HTTP 200 body.

    Only the documented numeric code is classified; message and metadata are
    never read, kept or returned.
    """
    error = value.get("error") if isinstance(value, Mapping) else None
    code = error.get("code") if isinstance(error, Mapping) else None
    raise OpenRouterHttpTransportError(failure_code_for_status(code))


def request_json(*, connection, url, payload=None, timeout, max_response_bytes=4 * 1024 * 1024):
    require_settings(connection.settings)
    headers = auth_headers(connection)
    body = None
    if payload is not None:
        body = json.dumps(
            payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
        ).encode()
        headers["Content-Type"] = "application/json"
    raw = run_openrouter_http_transport_process(
        urllib.request.Request(
            url, data=body, headers=headers, method="GET" if body is None else "POST"
        ),
        timeout=timeout,
        max_response_bytes=max_response_bytes,
    )
    value = parse_json(raw)
    if type(value) is not dict:
        raise OpenRouterProviderError()
    if value.get("error") is not None:
        raise_body_error(value)
    return value
