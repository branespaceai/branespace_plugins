from __future__ import annotations

import base64


def image_request(
    *,
    display_name: str = "portrait.webp",
    model_id: str = "gpt-5.6-terra",
    prompt: str = "Create a quiet retro-computing portrait.",
) -> dict[str, object]:
    return {
        "schema_version": 2,
        "prompt": prompt,
        "display_name": display_name,
        "model": {"requested_model_id": model_id},
        "generation": {},
        "metadata": {},
    }


def web_request(
    *,
    model_id: str = "gpt-5.6-terra",
    query: str = "When did the Eiffel Tower open to the public?",
    max_sources: int = 3,
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "query": query,
        "model": {"requested_model_id": model_id},
        "search": {"max_sources": max_sources},
        "metadata": {},
    }


def webp_content() -> bytes:
    return b"RIFF\x04\x00\x00\x00WEBP"


def webp_content_of_size(size_bytes: int) -> bytes:
    if size_bytes < 12:
        raise ValueError("WebP fixture size must be at least 12 bytes")
    return b"RIFF\x00\x00\x00\x00WEBP" + b"x" * (size_bytes - 12)


def image_provider_response(content: bytes | None = None) -> dict[str, object]:
    if content is None:
        content = webp_content()
    return {
        "status": "completed",
        "output": [
            {
                "type": "image_generation_call",
                "status": "completed",
                "result": base64.b64encode(content).decode("ascii"),
            }
        ],
    }


def web_provider_response() -> dict[str, object]:
    return {
        "status": "completed",
        "output": [
            {
                "type": "web_search_call",
                "status": "completed",
                "action": {
                    "type": "search",
                    "query": "Eiffel Tower opening",
                    "sources": [
                        {
                            "type": "url",
                            "url": "https://example.org/history",
                            "title": "History source",
                        },
                        {
                            "type": "url",
                            "url": "https://second.example/news",
                            "title": "Second source",
                        },
                    ],
                },
            },
            {
                "type": "message",
                "status": "completed",
                "role": "assistant",
                "content": [
                    {
                        "type": "output_text",
                        "text": "It opened to the public in 1889.",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://EXAMPLE.org/history",
                                "title": "Eiffel Tower history",
                                "start_index": 0,
                                "end_index": 33,
                            }
                        ],
                    }
                ],
            },
        ],
    }
