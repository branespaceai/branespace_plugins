"""Exercise image capability selection through Ollama's real HTTP child process."""

import base64
import hashlib
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from tests.provider.support import (
    FakeModelInferRequest,
    FakeOllamaContext,
    load_ollama_provider_module,
    model_request_payload,
    show_model,
    tag_model,
)


class OllamaTableFollowUpTests(unittest.TestCase):
    def test_gemma_uses_the_installed_vision_fact_and_only_retries_a_modality_refusal(self):
        model = "gemma4:latest"
        digest = "a" * 64
        image = b"synthetic image"
        request = model_request_payload(("Put the data in a table.",), model_id=model)
        request["input"].append(
            {
                "type": "artifact",
                "artifact_id": "11111111-1111-4111-8111-111111111111",
                "artifact_version_id": "22222222-2222-4222-8222-222222222222",
                "content_object_id": hashlib.sha256(image).hexdigest(),
                "display_name": "forecast.png",
                "media_type": "image/png",
                "size_bytes": len(image),
                "encoding": "base64",
                "data": base64.b64encode(image).decode(),
            }
        )
        cases = (
            (True, None, [True]),
            (False, None, [False]),
            (True, "this model does not support images", [True, False]),
            (True, "invalid image data", [True]),
        )
        for vision, error, attempts in cases:
            bodies = []

            class Handler(BaseHTTPRequestHandler):
                def send_json(self, status, value):
                    data = json.dumps(value).encode()
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)

                def do_GET(self):
                    if self.path == "/api/tags":
                        self.send_json(200, {"models": [tag_model(model, digest)]})
                    else:
                        self.send_error(404)

                def do_POST(self, vision=vision, bodies=bodies, error=error):
                    body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    if self.path == "/api/show":
                        self.send_json(
                            200,
                            show_model(
                                capabilities=["completion", "vision"] if vision else ["completion"]
                            ),
                        )
                    elif self.path == "/api/generate":
                        bodies.append(body)
                        if error and body.get("images"):
                            self.send_json(400, {"error": error})
                        else:
                            self.send_json(
                                200,
                                {
                                    "model": model,
                                    "response": "table",
                                    "done": True,
                                    "done_reason": "stop",
                                },
                            )
                    else:
                        self.send_error(404)

                def log_message(self, *args):
                    pass

            with (
                self.subTest(vision=vision, error=error),
                ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
            ):
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    context = FakeOllamaContext(
                        settings={"base_url": f"http://127.0.0.1:{server.server_port}/api"}
                    )
                    provider = load_ollama_provider_module(use_process_transport=True)
                    result = provider.handle_model_infer(FakeModelInferRequest(request), context)
                    if error == "invalid image data":
                        self.assertEqual(
                            result,
                            CapabilityProviderFailure(
                                CapabilityProviderFailureCode.PROVIDER_FAILED
                            ),
                        )
                    else:
                        self.assertNotIsInstance(result, CapabilityProviderFailure)
                        self.assertEqual(result["output"][0]["text"], "table")
                    self.assertEqual([bool(body.get("images")) for body in bodies], attempts)
                    for body in bodies:
                        self.assertEqual(body["model"], model)
                        self.assertIn("Put the data in a table.", body["prompt"])
                        if body.get("images"):
                            self.assertEqual(body["images"], [request["input"][-1]["data"]])
                finally:
                    server.shutdown()
                    thread.join(5)
