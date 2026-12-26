"""Offline cases for DeepL's hosted MCP server on an MCP with OAuth connection.

DeepL publishes its endpoint, tool names, titles and request limits at
https://developers.deepl.com/docs/mcp, and the endpoint and limits again at
https://github.com/DeepL/deepl-mcp (both read 2026-12-26). Neither gives the tools'
input schemas or replies, so every schema and reply here is assumed. "The local
server" is DeepL's open-source server, a different one that may not match:
https://github.com/DeepL/deepl-mcp-server at c030186.

The cases run MCP Gateway against a loopback server with a fictional token. They
show what the gateway does with these shapes. Still unknown: whether this connection
can sign in, whether DeepL's server accepts MCP 2026-07-28, the only version the
gateway sends, which tools and shapes it offers, how it translates and whether it
reports usage.
"""

from __future__ import annotations

import json
import re
import unittest

import branespace_mcp_gateway as gateway
import branespace_mcp_http as http
from transport_fixture import DIGEST, TOKEN, Context, fault_server, reply

from branespace.plugin_api.contracts.agent_tools_v1 import (
    AgentToolArgumentsSchema,
    AgentToolRemoteEndpointProjection,
)
from branespace.plugin_api.contracts.mcp_catalog_read_v1 import McpCatalogReadRequest
from branespace.plugin_api.contracts.mcp_tool_invoke_v1 import (
    validate_mcp_tool_invoke_response_for_request,
)

ENDPOINT = "https://mcp.deepl.com/v1/mcp"
STRING = {"type": "string"}
SOURCES = {"de": "German", "en": "English", "pt": "Portuguese", "zh": "Chinese"}
TARGETS = {
    "de": "German",
    "en-GB": "English (British)",
    "en-US": "English (American)",
    "pt-BR": "Portuguese (Brazilian)",
    "pt-PT": "Portuguese (European)",
    "zh-Hans": "Chinese (simplified)",
    "zh-Hant": "Chinese (traditional)",
}


def assumed_tool(name, title, properties=None, required=()):
    schema = {"type": "object", "properties": properties or {}, "required": list(required)}
    return {"name": name, "title": title, "inputSchema": schema}


SOURCE_LANGUAGES = assumed_tool("get-source-languages", "List Source Languages")
TARGET_LANGUAGES = assumed_tool("get-target-languages", "List Target Languages")


def translate_text(**changed):
    properties = {
        # DeepL's published limits: 50 texts and 10 target languages per request.
        "text": {"type": "array", "items": STRING, "minItems": 1, "maxItems": 50},
        "targetLangCodes": {"type": "array", "items": STRING, "minItems": 1, "maxItems": 10},
        "sourceLangCode": STRING,
        "formality": STRING | {"enum": ["less", "more", "default", "prefer_less", "prefer_more"]},
    }
    return assumed_tool(
        "translate-text", "Translate Text", properties | changed, ("text", "targetLangCodes")
    )


def text(*items):
    return {"content": [{"type": "text", "text": item} for item in items]}


def text_and_json(value):
    return text(json.dumps(value, ensure_ascii=False)) | {"structuredContent": value}


def canonical_json(arguments):
    """Write arguments as Core seals them: sorted, compact, and with \\u000a for a line break."""
    escapes = {"b": "0008", "t": "0009", "n": "000a", "f": "000c", "r": "000d"}
    encoded = json.dumps(arguments, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return re.sub(
        r"\\(.)", lambda pair: f"\\u{escapes[pair[1]]}" if pair[1] in escapes else pair[0], encoded
    )


def answer(result):
    return lambda body, _headers: reply(body, result)


class DeepLCases(unittest.TestCase):
    def context(self, commitment):
        context = Context("oauth_bearer", commitment)
        context.endpoint_projection = AgentToolRemoteEndpointProjection(
            {**context.endpoint_projection.payload, "endpoint": ENDPOINT}
        )
        return context

    def assert_one_request(self, method):
        [(path, headers, body)] = self.seen
        self.assertEqual((path, headers["Host"]), ("/v1/mcp", "mcp.deepl.com"))
        self.assertEqual(headers["Authorization"], f"Bearer {TOKEN}")
        self.assertEqual(body["method"], method)
        self.assertNotIn(TOKEN, repr(body))
        return body["params"]

    def read_catalog(self, *tools):
        sent = {"schema_version": 1}
        with fault_server(http, answer({"tools": list(tools)})) as self.seen:
            result = gateway.read_catalog(sent, self.context(McpCatalogReadRequest(sent).digest))
        self.assertEqual(result["status"], "succeeded")
        self.assert_one_request("tools/list")
        return result, json.loads(result["catalog_canonical_json"])

    def call(self, tool, arguments, behavior):
        """Load one assumed tool from a catalog, then call it."""
        catalog, [definition] = self.read_catalog(tool)
        sent = {
            key: definition[key]
            for key in (
                "remote_tool_id",
                "definition_digest",
                "arguments_schema_digest",
                "arguments_schema_canonical_json",
            )
        } | {
            "schema_version": 1,
            "observed_catalog_digest": catalog["observed_catalog_digest"],
            "arguments_canonical_json": canonical_json(arguments),
            "request_commitment_digest": DIGEST,
        }
        self.sent_context = self.context(DIGEST)
        self.sent_context.schema = AgentToolArgumentsSchema.from_canonical_json(
            sent["arguments_schema_canonical_json"]
        )
        with fault_server(http, behavior) as self.seen:
            result = gateway.invoke(sent, self.sent_context)
        validate_mcp_tool_invoke_response_for_request(result, sent)
        params = self.assert_one_request("tools/call")
        self.assertEqual((params["name"], params["arguments"]), (tool["name"], arguments))
        self.assertNotIn(TOKEN, repr(result))
        return result

    def translate(self, texts, targets, result, **optional):
        arguments = {"text": texts, "targetLangCodes": targets} | optional
        return self.call(translate_text(), arguments, answer(result))

    def assert_not_sent(self, arguments):
        with self.assertRaisesRegex(RuntimeError, "^mcp_request_unavailable$"):
            self.call(translate_text(), arguments, answer(text("unused")))
        self.assertEqual((self.seen, self.sent_context.calls), ([], []))

    def assert_reply_lost(self, tool, arguments, result):
        with self.assertRaisesRegex(RuntimeError, "^mcp_outcome_unknown$"):
            self.call(tool, arguments, answer(result))
        self.assertEqual(self.assert_one_request("tools/call")["arguments"], arguments)
        # A dropped reply also yields an unknown outcome. Require the complete fixture reply.
        self.assertEqual(len(self.sent_context.responses), 1)
        raw = self.sent_context.responses[0]
        self.assertTrue(raw.startswith(b"HTTP/1.1 200 "))
        self.assertEqual(
            json.loads(raw.partition(b"\r\n\r\n")[2]),
            {"jsonrpc": "2.0", "id": self.seen[0][2]["id"], "result": result},
        )

    # Catalog

    def test_language_and_translation_tools_load_together(self):
        _, definitions = self.read_catalog(SOURCE_LANGUAGES, TARGET_LANGUAGES, translate_text())
        self.assertEqual(
            {item["remote_tool_id"]: item["public_name"] for item in definitions},
            {
                "get-source-languages": "List Source Languages",
                "get-target-languages": "List Target Languages",
                "translate-text": "Translate Text",
            },
        )

    def test_an_input_the_gateway_cannot_express_hides_translation_without_an_error(self):
        # The local server takes `text` as a string or a list, so the hosted one may too.
        # The catalog still succeeds, so look for translate-text in the signed-in one.
        texts = {"type": "array", "items": STRING}
        for name, changed in {
            "string or list": {"text": {"anyOf": [STRING, texts]}},
            "more than 32 codes": {
                "sourceLangCode": STRING | {"enum": [f"x{n}" for n in range(33)]}
            },
            "code pattern": {"sourceLangCode": STRING | {"pattern": "^[a-z]{2}"}},
            "unique targets": {"targetLangCodes": texts | {"uniqueItems": True}},
        }.items():
            with self.subTest(input=name):
                _, definitions = self.read_catalog(
                    SOURCE_LANGUAGES, TARGET_LANGUAGES, translate_text(**changed)
                )
                self.assertEqual(
                    [item["remote_tool_id"] for item in definitions],
                    ["get-source-languages", "get-target-languages"],
                )

    # Language discovery

    def test_source_and_target_languages_keep_their_own_codes(self):
        for tool, languages in ((SOURCE_LANGUAGES, SOURCES), (TARGET_LANGUAGES, TARGETS)):
            listed = [{"name": name, "code": code} for code, name in languages.items()]
            with self.subTest(tool=tool["name"]):
                # The local server sends one JSON text per language, with lower-case codes.
                result = self.call(tool, {}, answer(text(*map(json.dumps, listed))))
                received = [json.loads(line) for line in result["result_text"].splitlines()]
                self.assertEqual(received, listed)
                result = self.call(tool, {}, answer(text_and_json({"languages": listed})))
                self.assertEqual(json.loads(result["result_canonical_json"])["languages"], listed)

    def test_a_full_language_list_fits_unless_fully_detailed_and_sent_twice(self):
        # Synthetic 120-entry list for checking response size and item counts.
        names = [{"code": f"xx-{n:03}", "name": f"Language {n}"} for n in range(120)]
        result = self.call(TARGET_LANGUAGES, {}, answer(text(*map(json.dumps, names))))
        received = [json.loads(line) for line in result["result_text"].splitlines()]
        self.assertEqual(received, names)
        result = self.call(TARGET_LANGUAGES, {}, answer(text_and_json({"languages": names})))
        self.assertEqual(json.loads(result["result_canonical_json"])["languages"], names)

        # The largest case: the fields of DeepL's API list, with all five features on each.
        features = ("auto_detection", "formality", "glossary", "style_rules", "tag_handling")
        detail = {
            "usable_as_source": True,
            "usable_as_target": True,
            "status": "stable",
            "features": {name: {"status": "stable"} for name in features},
        }
        detailed = [language | detail for language in names]
        result = self.call(TARGET_LANGUAGES, {}, answer(text(json.dumps(detailed))))
        self.assertEqual(json.loads(result["result_text"]), detailed)
        self.assert_reply_lost(TARGET_LANGUAGES, {}, text_and_json({"languages": detailed}))

    # Translation

    def test_text_options_and_translations_arrive_exactly(self):
        texts = [
            "  two  spaces\tand a tab ",
            "Hello {name},\r\n\r\norder %s is <b>ready</b>.",
            "👋🏽",
        ]
        translated = ["  مرحبا\t你好 ", "Bonjour {name}\u202f!\r\n\r\n<b>%s</b>", "👋🏽"]
        targets = ["fr", "zh-Hans"]
        translations = [
            {"text": item, "detectedSourceLangCode": "en", "targetLangCode": code}
            for item in translated
            for code in targets
        ]
        # This server offers formality only on seat-based plans.
        optional = {"sourceLangCode": "en", "formality": "prefer_more"}
        result = self.translate(
            texts, targets, text_and_json({"translations": translations}), **optional
        )
        received = json.loads(result["result_canonical_json"])["translations"]
        self.assertEqual(received, translations)

        # The local server adds two sentences after the translation.
        items = (*translated, "Detected source language: en", "Target language used: fr")
        result = self.translate(texts, ["fr"], text(*items), **optional)
        self.assertEqual(result["result_text"], "\n".join(items))

    def test_text_only_replies_lose_where_one_translation_ends(self):
        # Without JSON, only one text in one language, with nothing after it, is unambiguous.
        first = self.translate(["a\nb", "c"], ["de"], text("Zeile 1\nZeile 2", "Ende"))
        second = self.translate(["a", "b\nc"], ["de"], text("Zeile 1", "Zeile 2\nEnde"))
        self.assertEqual(first["result_text"], "Zeile 1\nZeile 2\nEnde")
        self.assertEqual(second["result_text"], first["result_text"])

    def test_5000_characters_into_one_language_fit(self):
        # DeepL Free's limit, at four bytes a character, returned as text and JSON.
        translated = "👋" * 5_000
        reply_value = {"translations": [{"text": translated}]}
        result = self.translate([translated], ["de"], text_and_json(reply_value))
        self.assertEqual(json.loads(result["result_canonical_json"]), reply_value)

    def test_requests_within_deepls_limits_can_lose_their_translation(self):
        # DeepL may already have translated the text and counted its characters. Each reply
        # is sent as text and JSON, which share the gateway's 65,536 bytes.
        ten = ["de", "fr", "it", "es", "nl", "pl", "ja", "ko", "sv", "da"]
        for name, texts, targets in (
            ("260 translations in one list", ["Hello"] * 26, ten),
            ("5,000 characters in 10 languages, as text and JSON", ["x" * 5_000], ten),
            ("33,000 characters on a seat-based plan, as text and JSON", ["x" * 33_000], ["de"]),
        ):
            with self.subTest(request=name):
                translations = [
                    {"text": item, "targetLangCode": code} for item in texts for code in targets
                ]
                self.assert_reply_lost(
                    translate_text(),
                    {"text": texts, "targetLangCodes": targets},
                    text_and_json({"translations": translations}),
                )

    def test_requests_outside_the_declared_schema_are_never_sent(self):
        # Counts and codes are checked only as far as the signed-in schema declares them.
        self.translate(["Hello"], ["de"], text("Hallo"))
        for changed in (
            {"text": ["x"] * 51},
            {"targetLangCodes": ["de"] * 11},
            {"targetLangCodes": []},
            {"formality": "polite"},
            {"authKey": "fictional"},
        ):
            with self.subTest(changed=changed):
                self.assert_not_sent({"text": ["Hello"], "targetLangCodes": ["de"]} | changed)

    def test_text_over_the_gateways_own_limit_is_never_sent(self):
        # DeepL's seat-based plans allow 128,000 characters; the gateway takes 65,536 bytes.
        self.assert_not_sent({"text": ["x" * 65_536], "targetLangCodes": ["de"]})

    # Usage

    def test_billed_characters_survive_only_in_text_or_json(self):
        # DeepL says usage checks are only on deepl.com, not in AI assistants:
        # https://support.deepl.com/hc/en-us/articles/28876387688604
        value = {"translations": [{"text": "Hallo"}], "billedCharacters": 5}
        result = self.translate(["Hello"], ["de"], text_and_json(value))
        self.assertEqual(json.loads(result["result_canonical_json"]), value)
        metadata = text("Hallo") | {"_meta": {"billedCharacters": 5}}
        result = self.translate(["Hello"], ["de"], metadata)
        self.assertEqual(result["result_text"], "Hallo")
        self.assertNotIn("billed", repr(result))
