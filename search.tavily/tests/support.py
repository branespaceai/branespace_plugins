from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from branespace_tavily_http_transport import TavilyHttpResponse

NON_SECRET_TEST_KEY = "tvly-test-key-do-not-log"


def web_search_request(
    *,
    query: str = "current Branespace news",
    max_sources: int = 3,
    model_id: str = "tavily-search-basic-v1",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "query": query,
        "model": {"requested_model_id": model_id},
        "search": {"max_sources": max_sources},
        "metadata": {},
    }


def tavily_response(*results: dict[str, object]) -> dict[str, object]:
    """A synthetic body shaped like Tavily's documented POST /search response."""

    return {
        "query": "synthetic query",
        "answer": None,
        "images": [],
        "results": list(results),
        "response_time": 0.42,
        "request_id": "synthetic-request-id",
    }


def search_result(
    url: str,
    title: str,
    content: str,
    *,
    score: float = 0.5,
) -> dict[str, object]:
    return {
        "title": title,
        "url": url,
        "content": content,
        "score": score,
        "raw_content": None,
    }


class ProviderOperationContext:
    def __init__(self, *, api_key: object = NON_SECRET_TEST_KEY) -> None:
        self.default_connection_requests: list[str] = []
        self.secret_requests: list[str] = []
        self._api_key = api_key

    def require_default_connection(self, connection_type_id: str):
        self.default_connection_requests.append(connection_type_id)

        def require_secret(name: str):
            self.secret_requests.append(name)
            return SimpleNamespace(reveal=lambda: self._api_key)

        return SimpleNamespace(settings={}, require_secret=require_secret)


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


class FakeHttpResponse:
    def __init__(self, payload: object, *, status: int = 200) -> None:
        self.status = status
        self.body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        return None

    def read(self, maximum: int) -> bytes:
        return self.body[:maximum]


def transport_answer(body: bytes, *, end_proven: bool = True) -> TavilyHttpResponse:
    """What the transport hands the provider: a 2xx body, and how it ended."""

    return TavilyHttpResponse(body=body, end_proven=end_proven)
