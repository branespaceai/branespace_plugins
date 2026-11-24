"""Saved module settings reach the provider as Core hands them over: frozen, through its compaction operation."""

import json
import unittest
from collections.abc import Sequence
from hashlib import sha256
from types import MappingProxyType, SimpleNamespace

from compaction_runtime.provider import handle
from compaction_runtime.settings import DEFAULT_SETTINGS, budget_policy

from branespace.kernel.domain.model_context.compaction import (
    ContextSourceSpan,
    ContextUnit,
)
from branespace.kernel.domain.model_context.preparation import ModelRequestMeasurement
from branespace.kernel.services.capabilities.context_compaction import (
    CompactionOperation,
)
from branespace.plugin_api.model_context import ModelContextFacts, ModelContextTarget

TARGET = ModelContextTarget("provider", "connection", "model", "r1")
OVERRIDE = {
    "provider_id": "provider",
    "model_id": "model",
    "context_window_tokens": 65536,
}


def revision_of(plain):
    """The settings revision as 0.1.0 computed it for plain settings, which frozen ones must keep."""
    text = json.dumps(
        DEFAULT_SETTINGS | dict(plain),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return sha256(text.encode()).hexdigest()


def compact_with(settings):
    """Runs the provider's handler inside Core's operation, which freezes the saved settings."""
    configured = []
    unit = ContextUnit(
        "current",
        "sample",
        "user",
        (ContextSourceSpan("source", "r1", 0, 6),),
        False,
        False,
    )
    operation = CompactionOperation(
        operation_id="settings",
        units=(unit,),
        budget=None,
        summary_output_limit=None,
        measure=lambda units: ModelRequestMeasurement(
            sha256(b"sample").hexdigest(), 10, "estimated", "fixture"
        ),
        summary_fits=lambda *args: True,
        summarize=lambda *args: "summary",
        require_current=lambda: True,
        progress=lambda _: None,
        publish=lambda *args: None,
        target=TARGET,
        facts=ModelContextFacts("r1"),
        plugin_settings=settings,
        policy_configured=lambda policy, budget: configured.append((policy, budget)),
    )
    frozen = operation.plugin_settings

    def provider(request, context):
        return handle(
            SimpleNamespace(payload=request), SimpleNamespace(compaction=context)
        )

    result = operation.run(provider)
    return result, configured, frozen


class SavedSettingsTests(unittest.TestCase):
    def assert_frozen(self, settings):
        self.assertIs(type(settings), MappingProxyType)
        overrides = settings["model_overrides"]
        self.assertIsInstance(overrides, Sequence)
        self.assertNotIsInstance(overrides, list | tuple)

    def test_saved_defaults_compact_with_the_fallback_window(self):
        result, configured, frozen = compact_with(dict(DEFAULT_SETTINGS))
        self.assert_frozen(frozen)
        self.assertEqual([unit.handle for unit in result], ["current"])
        policy, budget = configured[0]
        self.assertEqual(policy.revision, revision_of(DEFAULT_SETTINGS))
        self.assertEqual(budget.source, "module_fallback")
        self.assertEqual(budget.input_token_limit, 32000 - 4096)

    def test_a_saved_model_override_sets_the_window(self):
        saved = DEFAULT_SETTINGS | {"model_overrides": [OVERRIDE]}
        result, configured, frozen = compact_with(saved)
        self.assert_frozen(frozen)
        self.assertIs(type(frozen["model_overrides"][0]), MappingProxyType)
        self.assertEqual([unit.handle for unit in result], ["current"])
        policy, budget = configured[0]
        self.assertEqual(policy.revision, revision_of(saved))
        self.assertEqual(budget_policy(saved).revision, revision_of(saved))
        self.assertNotEqual(policy.revision, revision_of(DEFAULT_SETTINGS))
        self.assertEqual(budget.source, "model_override")
        self.assertEqual(budget.input_token_limit, 65536 - 4096)

    def test_malformed_saved_settings_fail_with_their_reason(self):
        cases = (
            (
                {"model_overrides": "provider/model=65536"},
                "Model overrides must be a list.",
            ),
            ({"model_overrides": OVERRIDE}, "Model overrides must be a list."),
            (
                {"model_overrides": [["provider", "model", 65536]]},
                "Model override fields are invalid.",
            ),
            (
                {"model_overrides": [{"provider_id": "provider", "model_id": "model"}]},
                "Model override fields are invalid.",
            ),
            (
                {"model_overrides": [OVERRIDE | {"window": 65536}]},
                "Model override fields are invalid.",
            ),
            ({"context_window_tokens": 65536}, "Compaction settings are invalid."),
        )
        for settings, reason in cases:
            with self.subTest(settings=settings):
                with self.assertRaises(ValueError) as raised:
                    compact_with(settings)
                self.assertEqual(str(raised.exception), reason)


if __name__ == "__main__":
    unittest.main()
