from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from branespace_linkup_http_transport import LinkupHttpResponse

NON_SECRET_TEST_KEY = "linkup-test-key-do-not-log"


def web_search_request(
    *,
    query: str = "current Branespace news",
    max_sources: int = 3,
    model_id: str = "linkup-search-fast-v1",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "query": query,
        "model": {"requested_model_id": model_id},
        "search": {"max_sources": max_sources},
        "metadata": {},
    }


def linkup_response(*results: dict[str, object]) -> dict[str, object]:
    """A synthetic body shaped like Linkup's documented `searchResults` response."""

    return {"results": list(results)}


def search_result(
    url: str,
    name: str,
    content: str,
    *,
    result_type: str = "text",
    favicon: str = "",
    published_at: str | None = None,
) -> dict[str, object]:
    result: dict[str, object] = {
        "type": result_type,
        "name": name,
        "url": url,
        "content": content,
        "favicon": favicon,
    }
    if published_at is not None:
        result["publishedAt"] = published_at
    return result


def image_result(url: str, name: str) -> dict[str, object]:
    return {"type": "image", "name": name, "url": url}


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


def transport_answer(body: bytes, *, end_proven: bool = True) -> LinkupHttpResponse:
    """What the transport hands the provider: a 2xx body, and how it ended."""

    return LinkupHttpResponse(body=body, end_proven=end_proven)
