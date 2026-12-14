from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from branespace_searxng_http_transport import SearxngHttpResponse

DEFAULT_SETTINGS = {"base_url": "http://127.0.0.1:8888"}


def web_search_request(
    *,
    query: str = "synthetic metasearch query",
    max_sources: int = 3,
    model_id: str = "searxng-search-v1",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "query": query,
        "model": {"requested_model_id": model_id},
        "search": {"max_sources": max_sources},
        "metadata": {},
    }


def searxng_response(*results: object, **fields: object) -> dict[str, object]:
    """Top-level keys of SearXNG's JSON output (searx/webutils.py get_json_response)."""

    return {
        "query": "synthetic metasearch query",
        "results": list(results),
        "answers": [],
        "corrections": [],
        "infoboxes": [],
        "suggestions": [],
        "unresponsive_engines": [],
        **fields,
    }


def searxng_result(url: object, title: object, content: object) -> dict[str, object]:
    """One `results` item shaped like SearXNG's MainResult.as_dict() output."""

    return {
        "url": url,
        "engine": "synthetic",
        "parsed_url": ["https", "example.test", "/", "", "", ""],
        "template": "default.html",
        "title": title,
        "content": content,
        "img_src": "",
        "iframe_src": "",
        "audio_src": "",
        "thumbnail": "",
        "publishedDate": None,
        "pubdate": "",
        "length": None,
        "views": "",
        "author": "",
        "metadata": "",
        "priority": "",
        "engines": ["synthetic"],
        "open_group": False,
        "close_group": False,
        "positions": [1],
        "score": 1.0,
        "category": "general",
    }


class ProviderOperationContext:
    def __init__(self, *, settings: object = None) -> None:
        self.default_connection_requests: list[str] = []
        self.secret_requests: list[str] = []
        self._settings = dict(DEFAULT_SETTINGS) if settings is None else settings

    def require_default_connection(self, connection_type_id: str):
        self.default_connection_requests.append(connection_type_id)

        def require_secret(name: str):
            self.secret_requests.append(name)
            raise AssertionError("a SearXNG connection has no secret")

        return SimpleNamespace(settings=self._settings, require_secret=require_secret)


class RecordingRegistrationContext:
    def __init__(self) -> None:
        self.capabilities: list[dict[str, Any]] = []
        self.contracts: list[dict[str, Any]] = []
        self.authorities: list[dict[str, Any]] = []
        self.options: list[dict[str, Any]] = []

    def provide_capability(self, **kwargs) -> None:
        self.capabilities.append(dict(kwargs))

    def declare_provider_contract(self, **kwargs) -> None:
        self.contracts.append(dict(kwargs))

    def declare_agent_tool_authority(self, **kwargs) -> None:
        self.authorities.append(dict(kwargs))

    def declare_agent_tool_provider_options(self, **kwargs) -> None:
        self.options.append(dict(kwargs))


def transport_answer(body: bytes, *, end_proven: bool = True) -> SearxngHttpResponse:
    """What the transport hands the provider: a 2xx body, and how it ended."""

    return SearxngHttpResponse(body=body, end_proven=end_proven)
