from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

NON_SECRET_TEST_KEY = "test-key-do-not-log"


def web_search_request(
    *,
    query: str = "current Branespace news",
    max_sources: int = 3,
    model_id: str = "brave-llm-context-v1",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "query": query,
        "model": {"requested_model_id": model_id},
        "search": {"max_sources": max_sources},
        "metadata": {},
    }


def brave_response(*items: dict[str, object]) -> dict[str, object]:
    return {
        "grounding": {"generic": list(items), "map": []},
        "sources": {
            item["url"]: {"title": item["title"], "hostname": "example.test", "age": []}
            for item in items
        },
    }


def grounding_item(
    url: str,
    title: str,
    *snippets: str,
) -> dict[str, object]:
    return {"url": url, "title": title, "snippets": list(snippets)}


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
