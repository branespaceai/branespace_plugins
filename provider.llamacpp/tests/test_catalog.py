"""Single-model discovery from synthetic `GET /v1/models` and `GET /props` responses."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import (
    MODEL,
    card,
    connection,
    encoded,
    models,
    props,
    reads,
    server,
    text_server,
)

from llamacpp_provider import api
from llamacpp_provider import catalog as discovery
from llamacpp_provider.transport import LlamaCppHttpTransportError


def served(state=None):
    with patch.object(discovery, "request_json", side_effect=reads(state or server())) as send:
        result = discovery.served_model(connection())
    return result, [call.kwargs["path"] for call in send.call_args_list]


def options(state=None, requested=None, include=False, **settings):
    query = SimpleNamespace(
        requested_model_id=requested, max_options=256, include_input_support=include
    )
    context = SimpleNamespace(require_bound_connection_settings=lambda: settings)
    with patch.object(discovery, "request_json", side_effect=reads(state or server())):
        return discovery.resolve_model_options(query, context)


class CatalogTests(unittest.TestCase):
    def test_single_model_server_reports_its_documented_facts(self):
        result, paths = served()
        self.assertEqual(paths, ["v1/models", "props"])
        self.assertEqual(
            result,
            {
                "id": MODEL,
                "chat": True,
                "vision": True,
                "context_length": 8192,
                "max_context_length": 32768,
            },
        )
        facts = discovery.context_facts(result)
        self.assertEqual(facts["context_window_tokens"], 32768)
        self.assertEqual(facts["runtime_context_tokens"], 8192)
        self.assertTrue(facts["requires_runtime_allocation"])
        self.assertIsNone(facts["model_revision"])

    def test_router_mode_and_empty_lists_offer_nothing_and_read_no_props(self):
        routed = card() | {"status": {"value": "loaded", "args": ["llama-server"]}}
        for rows in ([routed], [], [card(), card("second-model")]):
            with self.subTest(rows=rows):
                result, paths = served(
                    server(
                        **{"v1/models": models(*rows) if rows else {"object": "list", "data": []}}
                    )
                )
                self.assertIsNone(result)
                self.assertEqual(paths, ["v1/models"])
                with self.assertRaises(LlamaCppHttpTransportError) as caught:
                    discovery.require_model(result, MODEL)
                self.assertEqual(caught.exception.failure_code, "resource_unavailable")

    def test_image_support_needs_every_present_report_to_agree(self):
        for model_inputs, vision_flag, expected in (
            (("text", "image"), True, True),
            (("text",), True, False),
            (("text", "image"), False, False),
            (("text", "audio"), True, False),
        ):
            state = server(
                **{
                    "v1/models": models(card(inputs=model_inputs)),
                    "props": props(vision=vision_flag),
                }
            )
            with self.subTest(inputs=model_inputs, vision=vision_flag):
                self.assertIs(served(state)[0]["vision"], expected)
        older = card()
        del older["architecture"]
        state = server(**{"v1/models": models(older)})
        self.assertTrue(served(state)[0]["vision"])
        without_flag = props()
        del without_flag["modalities"]
        self.assertFalse(
            served(server(**{"v1/models": models(older), "props": without_flag}))[0]["vision"]
        )
        self.assertTrue(served(server(props=without_flag))[0]["vision"])

    def test_decision_and_speech_only_models_are_not_chat_models(self):
        for outputs in (("decisions",), ("text", "decisions"), ("audio",)):
            state = server(**{"v1/models": models(card(outputs=outputs))})
            with self.subTest(outputs=outputs):
                result = served(state)[0]
                self.assertFalse(result["chat"])
                with self.assertRaises(LlamaCppHttpTransportError):
                    discovery.require_model(result, MODEL)
        speaking = served(server(**{"v1/models": models(card(outputs=("text", "audio")))}))[0]
        self.assertEqual(discovery.require_model(speaking, MODEL)["id"], MODEL)

    def test_loading_model_without_meta_has_no_window_but_keeps_the_allocation(self):
        loading = card() | {"meta": None}
        result = served(server(**{"v1/models": models(loading)}))[0]
        self.assertIsNone(result["max_context_length"])
        self.assertEqual(discovery.context_facts(result)["runtime_context_tokens"], 8192)

    def test_another_served_model_is_resource_unavailable(self):
        result = served()[0]
        self.assertEqual(discovery.require_model(result, MODEL), result)
        for model in ("other-model", "synthetic-model ", ""):
            with (
                self.subTest(model=model),
                self.assertRaises(LlamaCppHttpTransportError) as caught,
            ):
                discovery.require_model(result, model)
            self.assertEqual(caught.exception.failure_code, "resource_unavailable")
        self.assertEqual(discovery.response_model_ids(result, MODEL), frozenset({MODEL}))

    def test_malformed_metadata_fails_closed(self):
        broken_settings = props()
        broken_settings["default_generation_settings"]["n_ctx"] = 0
        no_settings = props()
        del no_settings["default_generation_settings"]
        for state in (
            server(**{"v1/models": {"object": "list", "data": {}}}),
            server(**{"v1/models": {"object": "other", "data": [card()]}}),
            server(**{"v1/models": models(card() | {"id": " padded"})}),
            server(**{"v1/models": models(card() | {"id": "x" * 256})}),
            server(**{"v1/models": {"object": "list", "data": ["private"]}}),
            server(**{"v1/models": models(card(trained=0))}),
            server(**{"v1/models": models(card(trained=True))}),
            server(**{"v1/models": models(card() | {"meta": []})}),
            server(**{"v1/models": models(card() | {"architecture": []})}),
            server(**{"v1/models": models(card(inputs=("text", 7)))}),
            server(props=broken_settings),
            server(props=no_settings),
            server(props=props() | {"modalities": {"vision": "yes"}}),
            server(props=props() | {"modalities": []}),
        ):
            with self.subTest(state=state), self.assertRaises(api.LlamaCppProviderError):
                served(state)

    def test_closed_or_silent_server_is_a_definite_provider_unavailable(self):
        for failure in ("timeout", "transport_failed"):
            for failing_path in ("v1/models", "props"):
                state = server()

                def answer(*, path, failing=failing_path, code=failure, answers=state, **_):
                    if path == failing:
                        raise LlamaCppHttpTransportError(code)
                    return answers[path]

                with (
                    self.subTest(failure=failure, path=failing_path),
                    patch.object(discovery, "request_json", side_effect=answer),
                    self.assertRaises(LlamaCppHttpTransportError) as caught,
                ):
                    discovery.served_model(connection())
                self.assertEqual(caught.exception.failure_code, "provider_unavailable")
        with (
            patch.object(
                discovery,
                "request_json",
                side_effect=LlamaCppHttpTransportError("authentication_failed"),
            ),
            self.assertRaises(LlamaCppHttpTransportError) as caught,
        ):
            discovery.served_model(connection())
        self.assertEqual(caught.exception.failure_code, "authentication_failed")

    def test_secretless_options_offer_the_served_chat_model_and_image_support(self):
        result = options()
        self.assertEqual([row["model_id"] for row in result["options"]], [MODEL])
        self.assertTrue(all("supports_image_input" not in row for row in result["options"]))
        detailed = options(include=True)
        self.assertTrue(detailed["options"][0]["supports_image_input"])
        self.assertFalse(options(text_server(), include=True)["options"][0]["supports_image_input"])
        self.assertEqual(detailed["options"][0]["resolved_target"]["runtime_context_tokens"], 8192)
        routed = server(**{"v1/models": models(card() | {"status": {"value": "loaded"}})})
        self.assertEqual(options(routed)["options"], ())

    def test_requested_model_that_is_not_served_is_unavailable(self):
        for state, requested in (
            (server(), "other-model"),
            (server(**{"v1/models": models(card(outputs=("decisions",)))}), MODEL),
        ):
            with self.subTest(requested=requested):
                self.assertEqual(
                    options(state, requested=requested, include=True)["options"],
                    (
                        {
                            "model_id": requested,
                            "availability": "unavailable",
                            "resolved_target": None,
                        },
                    ),
                )

    def test_keyed_secretless_options_do_not_enumerate_or_access_secrets(self):
        context = SimpleNamespace(
            require_bound_connection_settings=lambda: {"authentication_required": True}
        )
        with patch.object(discovery, "request_json") as send:
            result = discovery.resolve_model_options(
                SimpleNamespace(requested_model_id=None, max_options=256), context
            )
            explicit = discovery.resolve_model_options(
                SimpleNamespace(requested_model_id=MODEL, max_options=256), context
            )
        self.assertEqual(result["options"], ())
        # Accepted unchecked; the pre-dispatch reads are what refuse it.
        self.assertEqual(explicit["options"][0]["availability"], "available")
        self.assertEqual(explicit["options"][0]["resolved_target"], None)
        send.assert_not_called()

    def test_account_catalog_uses_the_scoped_key_and_lists_only_the_served_model(self):
        conn = connection(authentication_required=True)
        conn.require_secret.return_value.reveal.return_value = "synthetic-token"
        state = server()
        with patch.object(
            api,
            "run_llamacpp_http_transport_process",
            side_effect=lambda sent, **_: encoded(state[sent.full_url.split("/", 3)[3]]),
        ) as send:
            result = discovery.resolve_account_catalog(
                SimpleNamespace(
                    schema_id="model.provider_account_catalog.query.v1", max_models=256
                ),
                SimpleNamespace(require_bound_connection=Mock(return_value=conn)),
            )
        self.assertEqual([row["model_id"] for row in result["models"]], [MODEL])
        self.assertEqual(result["models"][0]["classification"], "account_available")
        self.assertEqual(result["models"][0]["context_facts"]["runtime_context_tokens"], 8192)
        self.assertEqual(
            [(call.args[0].get_method(), call.args[0].full_url) for call in send.call_args_list],
            [
                ("GET", "http://127.0.0.1:9931/v1/models"),
                ("GET", "http://127.0.0.1:9931/props"),
            ],
        )
        self.assertTrue(
            all(
                call.args[0].get_header("Authorization") == "Bearer synthetic-token"
                for call in send.call_args_list
            )
        )
        self.assertTrue(
            all(call.args == ("api_key",) for call in conn.require_secret.call_args_list)
        )

    def test_embedding_server_identity_comes_from_its_own_list(self):
        state = {"v1/models": models(card("synthetic-embedding"))}
        with patch.object(discovery, "request_json", side_effect=reads(state)) as send:
            self.assertEqual(discovery.embedding_model_id(connection()), "synthetic-embedding")
        self.assertEqual(send.call_args.kwargs["server"], "embedding")
        self.assertEqual(send.call_args.kwargs["path"], "v1/models")
        routed = {"v1/models": models(card() | {"status": {"value": "unloaded"}})}
        with patch.object(discovery, "request_json", side_effect=reads(routed)):
            self.assertIsNone(discovery.embedding_model_id(connection()))

    def test_invalid_queries_are_rejected_before_any_request(self):
        with patch.object(discovery, "request_json") as send:
            for limit in (0, 257, True, None):
                with self.subTest(limit=limit), self.assertRaises(api.LlamaCppProviderError):
                    discovery.resolve_model_options(
                        SimpleNamespace(requested_model_id=None, max_options=limit),
                        SimpleNamespace(require_bound_connection_settings=lambda: {}),
                    )
            with self.assertRaises(api.LlamaCppProviderError):
                discovery.resolve_account_catalog(
                    SimpleNamespace(schema_id="other", max_models=10), SimpleNamespace()
                )
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
