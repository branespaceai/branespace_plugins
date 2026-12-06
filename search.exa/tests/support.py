from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from branespace_exa_http_transport import ExaHttpResponse

NON_SECRET_TEST_KEY = "exa-test-key-do-not-log"
SYNTHETIC_REQUEST_ID = "0c3a6f1e2b9d4c8a9e7f6d5c4b3a2918"


def web_search_request(
    *,
    query: str = "current Branespace news",
    max_sources: int = 3,
    model_id: str = "exa-search-auto-v1",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "query": query,
        "model": {"requested_model_id": model_id},
        "search": {"max_sources": max_sources},
        "metadata": {},
    }


def exa_response(*results: dict[str, object]) -> dict[str, object]:
    """A synthetic body shaped like Exa's documented `POST /search` response."""

    return {
        "requestId": SYNTHETIC_REQUEST_ID,
        "results": list(results),
        "searchTime": 412.5,
        "costDollars": {"total": 0.007},
    }


def search_result(
    url: str,
    title: str,
    highlights: list[str] | tuple[str, ...],
    *,
    published_date: str | None = None,
    text: str | None = None,
    summary: str | None = None,
) -> dict[str, object]:
    result: dict[str, object] = {
        "id": url,
        "url": url,
        "title": title,
        "highlights": list(highlights),
    }
    if published_date is not None:
        result["publishedDate"] = published_date
    if text is not None:
        result["text"] = text
    if summary is not None:
        result["summary"] = summary
    return result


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


def transport_answer(body: bytes, *, end_proven: bool = True) -> ExaHttpResponse:
    """What the transport hands the provider: a 2xx body, and how it ended."""

    return ExaHttpResponse(body=body, end_proven=end_proven)
