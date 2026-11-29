"""Synthetic fixtures shaped like LM Studio's documented responses; no real server."""

import base64
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

MODEL = "publisher/synthetic-vision-model"
TEXT_MODEL = "publisher/synthetic-text-model"
EMBEDDING_MODEL = "publisher/synthetic-embedding"


def request():
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "before"}, {"type": "text", "text": "after"}],
        "model": {"requested_model_id": MODEL},
        "generation": {"max_output_tokens": 73},
    }


def response(text="answer", reason="stop", model=MODEL):
    return {
        "id": "chatcmpl-synthetic",
        "object": "chat.completion",
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "logprobs": None,
                "finish_reason": reason,
            }
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16},
        "system_fingerprint": "synthetic",
    }


def artifact():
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
        "media_type": "image/png",
        "size_bytes": len(content),
        "encoding": "base64",
        "data": base64.b64encode(content).decode(),
    }


def llm(key=MODEL, *, instances=None, vision=True, context_length=8192, maximum=32768):
    """One `GET /api/v1/models` LLM row; instances default to the key itself."""
    names = (key,) if instances is None else instances
    return {
        "type": "llm",
        "publisher": "publisher",
        "key": key,
        "display_name": "Synthetic model",
        "architecture": "synthetic",
        "quantization": {"name": "Q4_K_M", "bits_per_weight": 4},
        "size_bytes": 4096,
        "params_string": "7B",
        "loaded_instances": [
            {
                "id": name,
                "config": {
                    "context_length": context_length,
                    "eval_batch_size": 512,
                    "parallel": 4,
                    "flash_attention": True,
                    "offload_kv_cache_to_gpu": True,
                },
            }
            for name in names
        ],
        "max_context_length": maximum,
        "format": "gguf",
        "capabilities": {"vision": vision, "trained_for_tool_use": True},
        "description": None,
        "variants": [key + "@q4_k_m"],
        "selected_variant": key + "@q4_k_m",
    }


def embedder(key=EMBEDDING_MODEL, *, instances=None):
    names = (key,) if instances is None else instances
    return {
        "type": "embedding",
        "publisher": "publisher",
        "key": key,
        "display_name": "Synthetic embedding",
        "quantization": {"name": "F16", "bits_per_weight": 16},
        "size_bytes": 2048,
        "params_string": None,
        "loaded_instances": [{"id": name, "config": {"context_length": 2048}} for name in names],
        "max_context_length": 2048,
        "format": "gguf",
    }


def catalog(*rows):
    return {"models": list(rows) if rows else [llm(), llm(TEXT_MODEL, vision=False), embedder()]}


def catalog_bytes(*rows):
    return json.dumps(catalog(*rows)).encode()


def connection(**settings):
    return SimpleNamespace(settings=settings, require_secret=Mock())


def invocation(**settings):
    return SimpleNamespace(
        require_default_connection=Mock(return_value=SimpleNamespace(settings=settings)),
        record_native_stats=Mock(),
    )
