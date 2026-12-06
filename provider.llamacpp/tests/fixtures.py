"""Synthetic fixtures shaped like llama-server's documented responses; no real server."""

import base64
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

from llamacpp_provider.transport import LlamaCppHttpResponse

MODEL = "synthetic-model"
EMBEDDING_MODEL = "synthetic-embedding"
PRIVATE = "synthetic-private-marker"


def request(model=MODEL):
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "before"}, {"type": "text", "text": "after"}],
        "model": {"requested_model_id": model},
        "generation": {"max_output_tokens": 73},
    }


def response(text="answer", reason="stop", model=MODEL):
    return {
        "id": "chatcmpl-synthetic",
        "object": "chat.completion",
        "created": 1735142223,
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": reason,
            }
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16},
        "timings": {"cache_n": 0, "prompt_n": 12, "predicted_n": 4},
    }


def artifact(media_type="image/png"):
    # Fixed valid one-pixel PNG. Contract validation proves the content hash;
    # the model provider receives the exact admitted bytes without local reads.
    content = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGt8AAAAASUVORK5CYII="
    )
    return {
        "type": "artifact",
        "artifact_id": "11111111-1111-4111-8111-111111111111",
        "artifact_version_id": "22222222-2222-4222-8222-222222222222",
        "content_object_id": hashlib.sha256(content).hexdigest(),
        "display_name": "private-local-name.png",
        "media_type": media_type,
        "size_bytes": len(content),
        "encoding": "base64",
        "data": base64.b64encode(content).decode(),
    }


def reply(value, *, end_proven=True):
    """What the transport returns for a 200: JSON for a value, or exact bytes."""
    body = value if type(value) is bytes else json.dumps(value).encode()
    return LlamaCppHttpResponse(body=body, end_proven=end_proven)


def card(model=MODEL, *, inputs=("text", "image"), outputs=("text",), trained=32768):
    """One `GET /v1/models` row of a single-model server, as the README shows it."""
    return {
        "id": model,
        "object": "model",
        "architecture": {"input_modalities": list(inputs), "output_modalities": list(outputs)},
        "created": 1735142223,
        "owned_by": "llamacpp",
        "meta": {
            "vocab_type": 2,
            "n_vocab": 128256,
            "n_ctx_train": trained,
            "n_embd": 4096,
            "n_params": 8030261312,
            "size": 4912898304,
        },
    }


def models(*rows):
    return {"object": "list", "data": list(rows) if rows else [card()]}


def props(n_ctx=8192, vision=True):
    """`GET /props` of a single-model server, trimmed to documented fields."""
    return {
        "default_generation_settings": {
            "id": 0,
            "id_task": -1,
            "n_ctx": n_ctx,
            "speculative": False,
            "is_processing": False,
            "params": {"n_predict": -1, "max_tokens": -1, "stream": True},
        },
        "total_slots": 1,
        "model_path": "/private/models/synthetic.gguf",
        "chat_template": "{{ messages }}",
        "chat_template_caps": {},
        "modalities": {"vision": vision},
        "build_info": "b1-synthetic",
        "is_sleeping": False,
    }


def text_server():
    """A server whose model has no image input."""
    return {"v1/models": models(card(inputs=("text",))), "props": props(vision=False)}


def server(**changes):
    return {"v1/models": models(), "props": props()} | changes


def reads(state):
    """A `request_json` stand-in that answers metadata reads from a mutable state."""
    return lambda *, path, **_: state[path]


def connection(**settings):
    return SimpleNamespace(settings=settings, require_secret=Mock())


def invocation(**settings):
    return SimpleNamespace(
        require_default_connection=Mock(return_value=SimpleNamespace(settings=settings)),
        record_native_stats=Mock(),
    )
