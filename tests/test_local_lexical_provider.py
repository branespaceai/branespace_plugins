from __future__ import annotations

import copy
import importlib.util
import unittest
import uuid
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_PATH = PLUGIN_ROOT / "local_lexical_provider.py"


def _load_runtime():
    spec = importlib.util.spec_from_file_location("local_lexical_provider", RUNTIME_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("runtime module unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runtime = _load_runtime()


class _Request:
    def __init__(self, payload: object) -> None:
        self.payload = payload


def _item(
    message_number: int,
    session_number: int,
    text: str,
) -> dict[str, object]:
    return {
        "message_id": _uuid(message_number),
        "session_id": _uuid(session_number),
        "text": text,
    }


def _uuid(number: int) -> str:
    return str(uuid.UUID(int=number))


def _record_uuid(number: int) -> str:
    return f"00000000-0000-4000-8000-{number:012x}"


def _payload(
    *,
    focus_items: list[dict[str, object]],
    candidate_items: list[dict[str, object]],
    max_neighbors: int = 24,
) -> dict[str, object]:
    return {
        "schema_id": "spatial.semantic_neighborhood.rank.request.v1",
        "schema_version": 1,
        "focus_session_id": _uuid(900),
        "max_neighbors": max_neighbors,
        "focus_items": focus_items,
        "candidate_items": candidate_items,
    }


def _record_payload(
    *,
    focus_text: str,
    record_text: str,
) -> dict[str, object]:
    return {
        "schema_id": "spatial.semantic_record_neighborhood.rank.request.v1",
        "schema_version": 1,
        "focus_session_id": _uuid(900),
        "max_neighbors": 12,
        "focus_items": [
            {"source_message_id": _uuid(1), "text": focus_text},
        ],
        "record_items": [
            {
                "record_type_id": "example.neutral_record.v1",
                "record_id": _record_uuid(101),
                "revision": 7,
                "text": record_text,
            }
        ],
    }


class LocalLexicalProviderTests(unittest.TestCase):
    def test_ranks_exact_revisioned_domain_record_identity(self) -> None:
        response = runtime.handle_semantic_record_neighborhood_rank(
            _Request(
                _record_payload(
                    focus_text="renewable energy research",
                    record_text="Energy research programme",
                )
            )
        )

        self.assertEqual(
            response,
            {
                "schema_id": "spatial.semantic_record_neighborhood.rank.response.v1",
                "schema_version": 1,
                "neighbors": [
                    {
                        "source_message_id": _uuid(1),
                        "target_record_type_id": "example.neutral_record.v1",
                        "target_record_id": _record_uuid(101),
                        "target_revision": 7,
                        "score_micros": 666_667,
                    }
                ],
            },
        )

    def test_semantic_record_validation_is_closed_and_content_free(self) -> None:
        sensitive = "private-record-content"
        payload = _record_payload(focus_text="topic", record_text=sensitive)
        invalid = (
            {**payload, "focus_turn_id": None},
            {
                **payload,
                "record_items": [
                    {**payload["record_items"][0], "revision": 0},
                ],
            },
            {
                **payload,
                "record_items": [
                    {
                        **payload["record_items"][0],
                        "record_type_id": "not-versioned",
                    },
                ],
            },
        )
        for value in invalid:
            with self.subTest(value=value):
                with self.assertRaises(runtime.LocalLexicalProviderError) as caught:
                    runtime.handle_semantic_record_neighborhood_rank(_Request(value))
                self.assertEqual(
                    str(caught.exception),
                    "invalid local lexical semantic-record request",
                )
                self.assertNotIn(sensitive, str(caught.exception))

    def test_ranks_normalized_token_overlap_and_omits_zero_overlap(self) -> None:
        payload = _payload(
            focus_items=[
                _item(
                    1,
                    900,
                    "Who was John von Neumann?",
                )
            ],
            candidate_items=[
                _item(
                    12,
                    902,
                    "John von Neumann was a mathematician.",
                ),
                _item(
                    11,
                    901,
                    "JOHN von Neumann",
                ),
                _item(
                    13,
                    903,
                    "A recipe for apricot cake.",
                ),
            ],
        )

        response = runtime.handle_semantic_neighborhood_rank(_Request(payload))

        self.assertEqual(response["schema_version"], 1)
        self.assertEqual(
            response["schema_id"],
            "spatial.semantic_neighborhood.rank.response.v1",
        )
        self.assertEqual(
            [neighbor["target_message_id"] for neighbor in response["neighbors"]],
            [_uuid(11), _uuid(12)],
        )
        self.assertEqual(
            [neighbor["target_session_id"] for neighbor in response["neighbors"]],
            [_uuid(901), _uuid(902)],
        )
        self.assertTrue(
            all(
                type(neighbor["score_micros"]) is int and 0 < neighbor["score_micros"] <= 1_000_000
                for neighbor in response["neighbors"]
            )
        )

    def test_global_limit_and_ties_are_stable_across_candidate_input_order(self) -> None:
        focus = [
            _item(1, 900, "shared topic"),
            _item(2, 900, "shared topic"),
        ]
        candidates = [
            _item(12, 902, "shared topic"),
            _item(11, 901, "shared topic"),
        ]
        expected = [
            (_uuid(1), _uuid(11)),
            (_uuid(2), _uuid(11)),
            (_uuid(1), _uuid(12)),
        ]

        first = runtime.handle_semantic_neighborhood_rank(
            _Request(
                _payload(
                    focus_items=focus,
                    candidate_items=candidates,
                    max_neighbors=3,
                )
                | {"focus_turn_id": _uuid(800)}
            )
        )
        second = runtime.handle_semantic_neighborhood_rank(
            _Request(
                _payload(
                    focus_items=list(reversed(focus)),
                    candidate_items=list(reversed(candidates)),
                    max_neighbors=3,
                )
                | {"focus_turn_id": _uuid(800)}
            )
        )

        self.assertEqual(
            [
                (neighbor["source_message_id"], neighbor["target_message_id"])
                for neighbor in first["neighbors"]
            ],
            expected,
        )
        self.assertEqual(second, first)

    def test_conversation_focus_aggregates_topics_instead_of_promoting_short_outliers(
        self,
    ) -> None:
        focus = [
            _item(1, 900, "Borland C++ computer image with an abstract topology book"),
            _item(2, 900, "Created the photorealistic C++ abstract topology image"),
            _item(3, 900, "Thanks"),
            _item(4, 900, "You're welcome"),
        ]
        message_response = runtime.handle_semantic_neighborhood_rank(
            _Request(
                _payload(
                    focus_items=focus,
                    candidate_items=[
                        _item(11, 901, "Thanks"),
                        _item(
                            12,
                            902,
                            "Borland C++ computer image with an abstract topology book",
                        ),
                    ],
                    max_neighbors=2,
                )
            )
        )

        record_payload = _record_payload(
            focus_text="placeholder",
            record_text="placeholder",
        )
        record_payload["focus_items"] = [
            {"source_message_id": item["message_id"], "text": item["text"]} for item in focus
        ]
        record_payload["max_neighbors"] = 2
        record_payload["record_items"] = [
            {
                "record_type_id": "example.neutral_record.v1",
                "record_id": _record_uuid(101),
                "revision": 1,
                "text": "Thanks",
            },
            {
                "record_type_id": "example.neutral_record.v1",
                "record_id": _record_uuid(102),
                "revision": 1,
                "text": "Borland C++ computer image with an abstract topology book",
            },
        ]
        record_response = runtime.handle_semantic_record_neighborhood_rank(_Request(record_payload))

        self.assertEqual(
            message_response["neighbors"][0]["target_message_id"],
            _uuid(12),
        )
        self.assertEqual(
            message_response["neighbors"][0]["source_message_id"],
            _uuid(1),
        )
        self.assertEqual(len(message_response["neighbors"]), 2)
        self.assertEqual(
            len({neighbor["target_message_id"] for neighbor in message_response["neighbors"]}),
            2,
        )
        self.assertEqual(
            record_response["neighbors"][0]["target_record_id"],
            _record_uuid(102),
        )
        self.assertEqual(
            record_response["neighbors"][0]["source_message_id"],
            _uuid(1),
        )

        reversed_response = runtime.handle_semantic_neighborhood_rank(
            _Request(
                _payload(
                    focus_items=list(reversed(focus)),
                    candidate_items=[
                        _item(
                            12,
                            902,
                            "Borland C++ computer image with an abstract topology book",
                        ),
                        _item(11, 901, "Thanks"),
                    ],
                    max_neighbors=2,
                )
            )
        )
        self.assertEqual(reversed_response, message_response)

    def test_returns_fresh_values_without_mutating_request(self) -> None:
        payload = _payload(
            focus_items=[_item(1, 900, "durable session")],
            candidate_items=[_item(11, 901, "durable session")],
        )
        before = copy.deepcopy(payload)

        first = runtime.handle_semantic_neighborhood_rank(_Request(payload))
        second = runtime.handle_semantic_neighborhood_rank(_Request(payload))

        self.assertEqual(payload, before)
        self.assertEqual(first, second)
        self.assertIsNot(first, second)
        self.assertIsNot(first["neighbors"], second["neighbors"])

    def test_stopword_only_overlap_does_not_create_a_neighbor(self) -> None:
        response = runtime.handle_semantic_neighborhood_rank(
            _Request(
                _payload(
                    focus_items=[_item(1, 900, "the and or but")],
                    candidate_items=[_item(11, 901, "THE, and; OR... but!")],
                )
            )
        )

        self.assertEqual(response["neighbors"], [])

    def test_invalid_and_oversized_input_fails_with_one_content_free_error(self) -> None:
        sensitive = "private-spatial-message"
        valid = _payload(
            focus_items=[_item(1, 900, "bounded text")],
            candidate_items=[],
        )
        invalid = (
            object(),
            {**valid, "unexpected": sensitive},
            {**valid, "max_neighbors": 25},
            {
                **valid,
                "focus_items": [
                    _item(
                        1,
                        900,
                        "x" * (32 * 1024 + 1),
                    )
                ],
            },
            {
                **valid,
                "candidate_items": [
                    _item(
                        11,
                        900,
                        sensitive,
                    )
                ],
            },
            {**valid, "focus_turn_id": None},
        )

        for payload in invalid:
            with self.subTest(payload_type=type(payload).__name__):
                with self.assertRaises(runtime.LocalLexicalProviderError) as caught:
                    runtime.handle_semantic_neighborhood_rank(_Request(payload))
                self.assertEqual(
                    str(caught.exception),
                    "invalid local lexical spatial-neighborhood request",
                )
                self.assertNotIn(sensitive, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
