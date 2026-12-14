from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from branespace_parallel_http_transport import ParallelHttpResponse

NON_SECRET_TEST_KEY = "parallel-test-key-do-not-log"
SYNTHETIC_SEARCH_ID = "search_0c3a6f1e2b9d4c8a9e7f6d5c4b3a2918"
SYNTHETIC_SESSION_ID = "session_7d6c5b4a39281706f5e4d3c2b1a09f8e"


def web_search_request(
    *,
    query: str = "current Branespace news",
    max_sources: int = 3,
    model_id: str = "parallel-search-fast-v1",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "query": query,
        "model": {"requested_model_id": model_id},
        "search": {"max_sources": max_sources},
        "metadata": {},
    }


def parallel_response(*results: dict[str, object]) -> dict[str, object]:
    """A synthetic body shaped like Parallel's documented `POST /v1/search` response."""

    return {
        "search_id": SYNTHETIC_SEARCH_ID,
        "results": list(results),
        "warnings": None,
        "usage": [{"name": "sku_search", "count": 1}],
        "session_id": SYNTHETIC_SESSION_ID,
    }


def search_result(
    url: str,
    title: str | None,
    excerpts: list[str] | tuple[str, ...],
    *,
    publish_date: str | None = None,
) -> dict[str, object]:
    return {
        "url": url,
        "title": title,
        "publish_date": publish_date,
        "excerpts": list(excerpts),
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


def transport_answer(body: bytes, *, end_proven: bool = True) -> ParallelHttpResponse:
    """What the transport hands the provider: a 2xx body, and how it ended."""

    return ParallelHttpResponse(body=body, end_proven=end_proven)
