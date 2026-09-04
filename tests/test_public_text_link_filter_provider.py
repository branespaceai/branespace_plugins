from __future__ import annotations

import ast
import copy
import importlib.util
import json
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_PATH = PLUGIN_ROOT / "public_text_link_filter_provider.py"
MANIFEST_PATH = PLUGIN_ROOT / "plugin.json"


def _load_runtime():
    spec = importlib.util.spec_from_file_location(
        "public_text_link_filter_provider",
        RUNTIME_PATH,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("runtime module unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runtime = _load_runtime()


class _Request:
    def __init__(self, payload: object) -> None:
        self.payload = payload


class _Registration:
    def __init__(self) -> None:
        self.capabilities: list[dict[str, object]] = []
        self.contracts: list[dict[str, object]] = []

    def provide_capability(self, **values: object) -> None:
        self.capabilities.append(values)

    def declare_provider_contract(self, **values: object) -> None:
        self.contracts.append(values)


class PublicTextLinkFilterProviderTests(unittest.TestCase):
    def test_manifest_and_registration_publish_one_exact_construction_operator(self) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        registration = _Registration()

        runtime.register(registration)

        self.assertEqual(manifest["id"], runtime.PUBLIC_TEXT_LINK_FILTER_PLUGIN_ID)
        self.assertEqual(
            manifest["name"],
            "Public Text Link Filter Construction Operator",
        )
        self.assertEqual(manifest["version"], "0.1.1")
        self.assertEqual(
            manifest["runtime_artifacts"],
            ["public_text_link_filter_provider.py"],
        )
        self.assertEqual(len(registration.capabilities), 1)
        self.assertEqual(
            registration.capabilities[0],
            {
                "provider_id": runtime.PUBLIC_TEXT_LINK_FILTER_PROVIDER_ID,
                "capability_name": runtime.PUBLIC_TEXT_LINK_FILTER_CAPABILITY_NAME,
                "risk_class": "high",
                "handler": runtime.handle_public_text_link_filter,
            },
        )
        self.assertEqual(
            registration.contracts,
            [
                {
                    "provider_id": runtime.PUBLIC_TEXT_LINK_FILTER_PROVIDER_ID,
                    "steward_plugin_id": (
                        runtime.PUBLIC_TEXT_LINK_FILTER_CONTRACT_STEWARD_PLUGIN_ID
                    ),
                    "contract_id": runtime.PUBLIC_TEXT_LINK_FILTER_CONTRACT_ID,
                    "contract_digest": runtime.PUBLIC_TEXT_LINK_FILTER_CONTRACT_DIGEST,
                }
            ],
        )
        self.assertEqual(
            manifest["capabilities"]["provides"],
            [
                {
                    "name": runtime.PUBLIC_TEXT_LINK_FILTER_CAPABILITY_NAME,
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": (
                                runtime.PUBLIC_TEXT_LINK_FILTER_CONTRACT_STEWARD_PLUGIN_ID
                            ),
                            "contract_id": runtime.PUBLIC_TEXT_LINK_FILTER_CONTRACT_ID,
                            "contract_digest": runtime.PUBLIC_TEXT_LINK_FILTER_CONTRACT_DIGEST,
                        }
                    ],
                }
            ],
        )

    def test_replaces_only_closed_http_spans_deterministically(self) -> None:
        request = _Request(
            {
                "schema_version": 1,
                "blocks": [
                    {
                        "type": "text",
                        "text": (
                            "A <https://one.example/a?b=1> B "
                            "'HTTP://TWO.example/x' C ftp://stay.example D http://"
                        ),
                    },
                    {
                        "type": "text",
                        "text": (
                            "prefixhttps://embedded.example/x and "
                            "https://maximal.example/path, after"
                        ),
                    },
                ],
            }
        )

        first = runtime.handle_public_text_link_filter(request)
        second = runtime.handle_public_text_link_filter(request)

        expected = {
            "schema_version": 1,
            "blocks": [
                {
                    "type": "text",
                    "text": (
                        "A <[link removed]> B '[link removed]' C ftp://stay.example D http://"
                    ),
                },
                {
                    "type": "text",
                    "text": "prefix[link removed] and [link removed] after",
                },
            ],
        }
        self.assertEqual(first, expected)
        self.assertEqual(second, expected)
        self.assertIsNot(first, second)
        self.assertIsNot(first["blocks"], second["blocks"])

    def test_returns_fresh_values_without_mutating_input(self) -> None:
        payload = {
            "schema_version": 1,
            "blocks": [
                {"type": "text", "text": "keep"},
                {"type": "text", "text": "replace https://example.test/path"},
            ],
        }
        before = copy.deepcopy(payload)

        response = runtime.handle_public_text_link_filter(_Request(payload))

        self.assertEqual(payload, before)
        self.assertIsNot(response, payload)
        self.assertEqual(
            response["blocks"],
            [
                {"type": "text", "text": "keep"},
                {"type": "text", "text": "replace [link removed]"},
            ],
        )

    def test_invalid_and_oversized_inputs_fail_with_one_content_free_error(self) -> None:
        sensitive = "private-candidate-token"
        invalid_requests = (
            object(),
            _Request(None),
            _Request({"schema_version": 1}),
            _Request({"schema_version": 1, "blocks": [], "extra": sensitive}),
            _Request({"schema_version": True, "blocks": []}),
            _Request({"schema_version": 1, "blocks": "not-an-array"}),
            _Request({"schema_version": 1, "blocks": [{}]}),
            _Request(
                {
                    "schema_version": 1,
                    "blocks": [{"type": "text", "text": ""}],
                }
            ),
            _Request(
                {
                    "schema_version": 1,
                    "blocks": [{"type": "text", "text": "\ud800"}],
                }
            ),
            _Request(
                {
                    "schema_version": 1,
                    "blocks": [{"type": "text", "text": "x"}] * 4_097,
                }
            ),
            _Request(
                {
                    "schema_version": 1,
                    "blocks": [{"type": "text", "text": "x" * 1_048_577}],
                }
            ),
        )

        for request in invalid_requests:
            with self.subTest(request_type=type(request).__name__):
                with self.assertRaises(runtime.PublicTextLinkFilterProviderError) as caught:
                    runtime.handle_public_text_link_filter(request)
                self.assertEqual(str(caught.exception), "invalid public text link-filter request")
                self.assertNotIn(sensitive, str(caught.exception))

    def test_runtime_imports_no_core_network_filesystem_or_process_api(self) -> None:
        tree = ast.parse(RUNTIME_PATH.read_text(encoding="utf-8"))
        imported_roots: set[str] = set()
        direct_calls: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_roots.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported_roots.add((node.module or "").split(".", 1)[0])
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                direct_calls.add(node.func.id)

        self.assertEqual(imported_roots, {"__future__", "collections", "json", "re"})
        self.assertTrue(
            direct_calls.isdisjoint(
                {
                    "breakpoint",
                    "compile",
                    "eval",
                    "exec",
                    "input",
                    "open",
                    "print",
                    "__import__",
                }
            )
        )


if __name__ == "__main__":
    unittest.main()
