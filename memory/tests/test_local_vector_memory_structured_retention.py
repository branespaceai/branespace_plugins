from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from uuid import uuid4

from test_local_vector_memory_strategy import (
    _SCOPE_ID,
    _GenerationAccess,
    _ObserveContext,
    _ProviderDatabase,
    _retention_payload,
    _VectorSpace,
)

from memory_runtime import runtime
from memory_runtime.retention import _RETENTION_INSTRUCTION
from memory_runtime.strategy import LocalVectorMemoryError, resolve_active_generation


class _StructuredContext(_ObserveContext):
    def __init__(self, *args, outcome="complete", **kwargs):
        super().__init__(*args, **kwargs)
        self.outcome = outcome
        self.schemas = []

    def infer_retention(self, **kwargs):
        raise AssertionError("structured handler attempted the ordinary callback")

    def infer_retention_structured(
        self, *, text_inputs, result_schema, max_output_tokens=None
    ):
        if self.provider_database.in_transaction:
            raise AssertionError("inference ran inside a database transaction")
        self.inference_calls.append((text_inputs, max_output_tokens))
        self.schemas.append(result_schema)
        return SimpleNamespace(
            outcome=self.outcome,
            payload={"value_canonical_json": self._inference_output},
        )


class LocalVectorMemoryStructuredRetentionTests(unittest.TestCase):
    def setUp(self):
        self.database = _ProviderDatabase()
        self.vector_space = _VectorSpace()

    def tearDown(self):
        self.database.close()

    def _context(self, output, *, generation=None, **kwargs):
        return _StructuredContext(
            self.database,
            generation or _GenerationAccess(self.database, state="empty"),
            observation_id=kwargs.pop("observation_id", str(uuid4())),
            inference_output=output,
            document_vectors=kwargs.pop("document_vectors", {}),
            vector_space=self.vector_space,
            **kwargs,
        )

    def _observe(self, context, *inputs):
        return runtime.handle_observe(SimpleNamespace(text_inputs=inputs), context)

    def _assert_reserved(self, context):
        self.assertEqual(context.embedding_calls, [])
        self.assertEqual(
            self.database.connection.execute(
                "SELECT status, disposition FROM memory_observations WHERE observation_id = ?",
                (context.observation_id,),
            ).fetchone(),
            ("reserved", None),
        )
        self.assertEqual(self.database.scalar("SELECT COUNT(*) FROM memories"), 0)

    def test_registered_handler_uses_static_schema_and_preserves_all_input_blocks(self):
        inputs = ("  padded text  ", "   ", *(f"block-{i}" for i in range(62)))
        context = self._context(_retention_payload())
        result = self._observe(context, *inputs)
        self.assertEqual(result, {"schema_version": 1, "disposition": "declined"})
        self.assertEqual(
            context.inference_calls, [((_RETENTION_INSTRUCTION, *inputs), 768)]
        )
        self.assertEqual(len(context.schemas), 1)
        schema = context.schemas[0]
        self.assertEqual(
            set(schema),
            {"schema_language", "schema_canonical_json", "max_result_bytes"},
        )
        self.assertEqual(schema["schema_language"], "model.result_schema.v1")
        self.assertEqual(schema["max_result_bytes"], 524_288)
        value = json.loads(schema["schema_canonical_json"])
        self.assertEqual(
            value,
            {
                "type": "object",
                "properties": {
                    "decision": {"type": "string", "enum": ["retain", "decline"]},
                    "propositions": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1, "maxLength": 8_192},
                        "minItems": 0,
                        "maxItems": 8,
                    },
                },
                "required": ["decision", "propositions"],
                "additionalProperties": False,
            },
        )
        self.assertEqual(
            schema["schema_canonical_json"],
            json.dumps(
                value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ),
        )
        self.assertEqual(context.embedding_calls, [])
        self.assertEqual(self.database.scalar("SELECT COUNT(*) FROM memories"), 0)
        self.assertNotIn(inputs[0], "\n".join(self.database.connection.iterdump()))

    def test_complete_retention_commits_propositions_once_and_replay_keeps_vectors(
        self,
    ):
        proposition = "A stable preference with interior\x00data and emoji 🪶."
        observation_id = str(uuid4())
        context = self._context(
            _retention_payload(proposition),
            observation_id=observation_id,
            document_vectors={proposition: (1.0, 0.0, 0.0)},
        )
        self.assertEqual(
            self._observe(context, "private input")["disposition"], "retained"
        )
        self.assertEqual(len(context.inference_calls), 1)
        self.assertEqual(context.embedding_calls, [(proposition,)])
        stored = self.database.scalar("SELECT vector_data FROM memory_vectors")
        pin = self.database.with_transaction(
            lambda database: resolve_active_generation(
                SimpleNamespace(memory_scope_id=_SCOPE_ID),
                SimpleNamespace(provider_database=database),
            )
        )
        replay = self._context(
            "must not be called",
            observation_id=observation_id,
            generation=_GenerationAccess(self.database, state="active", pin_result=pin),
            document_vectors={proposition: (0.5, 0.5, 0.0)},
        )
        self.assertEqual(
            self._observe(replay, "replayed input")["disposition"], "retained"
        )
        self.assertEqual(replay.inference_calls, [])
        self.assertEqual(replay.embedding_calls, [(proposition,)])
        self.assertEqual(
            self.database.scalar("SELECT vector_data FROM memory_vectors"), stored
        )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_mutations"), 1
        )

    def test_completed_decline_replay_never_calls_a_model(self):
        observation_id = str(uuid4())
        context = self._context(_retention_payload(), observation_id=observation_id)
        self._observe(context, "first input")
        replay = self._context(
            "unusable", observation_id=observation_id, outcome="refused"
        )
        self.assertEqual(
            self._observe(replay, "replay input")["disposition"], "declined"
        )
        self.assertEqual(replay.inference_calls, [])
        self.assertEqual(replay.embedding_calls, [])

    def test_noncomplete_outcomes_fail_without_decline_embedding_or_retry(self):
        for outcome in (
            "max_output_tokens",
            "provider_stopped",
            "refused",
            "unknown",
            None,
        ):
            with self.subTest(outcome=outcome):
                context = self._context(_retention_payload(), outcome=outcome)
                with self.assertRaisesRegex(
                    LocalVectorMemoryError, "^local vector Memory operation failed$"
                ):
                    self._observe(context, "private sentinel")
                self.assertEqual(len(context.inference_calls), 1)
                self._assert_reserved(context)

    def test_structured_values_preserve_all_retention_semantic_rejections(self):
        invalid = (
            "not-json",
            f"```json\n{_retention_payload()}\n```",
            '{"decision":"decline","decision":"decline","propositions":[]}',
            '{"decision":"decline","propositions":[],"number":NaN}',
            '{"decision":"decline"}',
            '{"decision":"maybe","propositions":[]}',
            _retention_payload("not allowed on decline").replace("retain", "decline"),
            '{"decision":"retain","propositions":[]}',
            _retention_payload("duplicate", "duplicate"),
            _retention_payload(" padded "),
            _retention_payload(*(f"fact {i}" for i in range(9))),
            _retention_payload("x" * 8_193),
            _retention_payload("valid", "\ud800"),
            1,
            " " * 524_289,
        )
        for index, output in enumerate(invalid):
            with self.subTest(index=index):
                context = self._context(output)
                with self.assertRaisesRegex(
                    LocalVectorMemoryError, "^local vector Memory operation failed$"
                ):
                    self._observe(context, "private input")
                self.assertEqual(len(context.inference_calls), 1)
                self._assert_reserved(context)

    def test_host_failure_is_sanitized_without_ordinary_fallback_or_retry(self):
        context = self._context(_retention_payload())
        attempts = []

        def fail(**kwargs):
            attempts.append(None)
            raise RuntimeError("private provider failure detail")

        context.infer_retention_structured = fail
        with self.assertRaisesRegex(
            LocalVectorMemoryError, "^local vector Memory operation failed$"
        ):
            self._observe(context, "private input")
        self.assertEqual(attempts, [None])
        self._assert_reserved(context)

    def test_plain_only_context_is_not_implicitly_upgraded(self):
        context = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=str(uuid4()),
            inference_output=_retention_payload(),
            document_vectors={},
            vector_space=self.vector_space,
        )
        with self.assertRaisesRegex(
            LocalVectorMemoryError, "^local vector Memory operation failed$"
        ):
            self._observe(context, "private input")
        self.assertEqual(context.inference_calls, [])
        self._assert_reserved(context)

    def test_schema_descriptor_mutation_does_not_change_next_invocation(self):
        first = self._context(_retention_payload())
        self._observe(first, "first")
        first.schemas[0]["schema_canonical_json"] = "private mutation"
        first.schemas[0]["max_result_bytes"] = 1
        second = self._context(_retention_payload())
        self._observe(second, "second")
        self.assertEqual(second.schemas[0]["max_result_bytes"], 524_288)
        self.assertIsInstance(
            json.loads(second.schemas[0]["schema_canonical_json"]), dict
        )
