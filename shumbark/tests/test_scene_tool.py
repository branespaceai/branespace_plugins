from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from tests.support import ROOT, manifest

sys.path.insert(0, str(ROOT))

from agent_tools import contract, scene  # noqa: E402
from agent_tools.vocabulary import VOCABULARY  # noqa: E402

# The scenes ui/tests/changes/sceneCard.test.ts builds with the Studio's own operations, so a scene this tool
# accepts is one the card can show.
EXAMPLES = json.loads((ROOT / "tests" / "scene_tool_examples.json").read_text(encoding="utf-8"))
CORE = Path(os.environ.get("BRANESPACE_CORE_ROOT", ROOT.parents[1] / "branespace"))
CORE_PYTHON = CORE / ".venv" / "bin" / "python"
# Core's own declaration checks over what register() declares, through a context that only records.
REGISTER = """
import json, sys
sys.path.insert(0, sys.argv[1])
import agent_tools
from agent_tools import contract
from branespace.kernel.domain.capabilities.contract_declarations import parse_capability_contract_packages
from branespace.kernel.domain.capabilities.contract_manifests import capability_contract_digest
from branespace.kernel.domain.tools.agent.declarations.policy import AgentToolProviderPolicy
recorded = {}
class Context:
    def declare_agent_tool_contract(self, *, family): recorded["family"] = family
    def provide_capability(self, **values): recorded["capability"] = values
    def declare_provider_contract(self, **values): recorded["provider_contract"] = values
    def declare_agent_tool_policy(self, *, declaration): recorded["policy"] = declaration
    def declare_agent_tool_projection(self, *, declaration): recorded["projection"] = declaration
agent_tools.register(Context())
(package,) = parse_capability_contract_packages([contract.package()])
digest = capability_contract_digest(steward_plugin_id=contract.PLUGIN_ID, package=package)
zero = "sha256:" + "0" * 64
extra = {"activated_manifest_digest": zero, "runtime_artifact_revision": zero}
policy = AgentToolProviderPolicy(dict(recorded["policy"]) | extra)
print(json.dumps({
    "digest": digest,
    "family": recorded["family"].policy.payload["contract_digest"],
    "provider": recorded["provider_contract"]["contract_digest"],
    "effect": policy.payload["effect_floor"],
    "egress": policy.payload["data_egress_floor"],
    "operation_approval": policy.payload["operation_approval_class"],
    "risk": recorded["capability"]["risk_class"],
    "name": recorded["projection"]["public_name"],
}))
"""


class Request:
    def __init__(self, scene_json: str) -> None:
        self.payload = {"schema_version": 1, "scene_json": scene_json}


class Context:
    def __init__(self) -> None:
        self.completed: list[dict] = []

    def complete(self, value: dict) -> None:
        self.completed.append(value)


class SceneToolTests(unittest.TestCase):
    def test_every_example_scene_shows_with_its_counts_and_notes(self) -> None:
        for example in EXAMPLES["accepted"]:
            with self.subTest(example["name"]):
                summary, card = scene.show(json.dumps(example["scene"]))
                self.assertEqual(summary["status"], "prepared")
                self.assertIn("read-only", summary["card"])
                self.assertEqual(
                    {key: summary[key] for key in example["counts"]}, example["counts"]
                )
                self.assertEqual(summary.get("notes", []), example.get("notes", []))
                value = json.loads(card)
                self.assertEqual(value["format"], scene.CARD_FORMAT)
                self.assertEqual(value["changes"], example["scene"])
                self.assertLessEqual(len(card.encode("utf-8")), scene.MAX_CARD_BYTES)

    def test_every_refused_scene_names_each_of_its_problems(self) -> None:
        for example in EXAMPLES["rejected"]:
            with self.subTest(example["name"]):
                with self.assertRaises(scene.SceneRejected) as raised:
                    scene.show(json.dumps(example["scene"]))
                for expected in example["problems"]:
                    self.assertTrue(
                        any(expected in problem for problem in raised.exception.problems),
                        (expected, raised.exception.problems),
                    )

    def test_the_handler_settles_without_effect_and_leaves_a_refusal_off_the_card(self) -> None:
        context = Context()
        response = scene.handle(Request(json.dumps(EXAMPLES["accepted"][0]["scene"])), context)
        self.assertEqual(set(response), {"schema_version", "result_json", "presentation_json"})
        self.assertEqual(json.loads(response["result_json"])["status"], "prepared")
        self.assertTrue(response["presentation_json"])
        refused = scene.handle(Request("not json"), context)
        self.assertEqual(
            json.loads(refused["result_json"]), scene.rejected(["scene_json is not valid JSON."])
        )
        self.assertEqual(refused["presentation_json"], "")
        for completed in context.completed:
            self.assertEqual(
                (completed["settlement"], completed["effect_certainty"]), ("succeeded", "no_effect")
            )

    def test_answers_stay_within_their_contract_bounds(self) -> None:
        many = {
            "format": "shumbark.changes",
            "version": 1,
            "title": "Many",
            "groups": [
                {"title": "g", "ops": [{"op": "create", "node": f"thing{n}"} for n in range(300)]}
            ],
        }
        response = scene.handle(Request(json.dumps(many)), Context())
        problems = json.loads(response["result_json"])["problems"]
        self.assertEqual(len(problems), scene.MAX_LISTED + 1)
        self.assertEqual(problems[-1], f"{300 - scene.MAX_LISTED} more problems not listed.")
        self.assertLessEqual(len(response["result_json"].encode("utf-8")), contract.MAX_RESULT_JSON)
        big = {
            "format": "shumbark.changes",
            "version": 1,
            "title": "Big",
            "groups": [
                {
                    "title": "g",
                    "ops": [
                        {"op": "create", "node": "box", "name": "x" * 120}
                        for _ in range(scene.MAX_OPERATIONS)
                    ],
                }
            ],
        }
        with self.assertRaises(scene.SceneRejected) as raised:
            scene.show(json.dumps(big))
        self.assertIn("too large for a card", raised.exception.problems[0])

    def test_rejects_json_constants_and_reads_a_fenced_change_set(self) -> None:
        with self.assertRaises(scene.SceneRejected):
            scene.show(
                '{"format":"shumbark.changes","version":1,"title":"x","groups":[{"title":"g","ops":[{"op":"create","node":"box","position":[NaN,0,0]}]}]}'
            )
        fenced = "Here it is:\n```json\n" + json.dumps(EXAMPLES["accepted"][0]["scene"]) + "\n```"
        self.assertEqual(scene.show(fenced)[0]["status"], "prepared")

    def test_the_vocabulary_and_the_manifest_speak_of_this_release_and_contract(self) -> None:
        value = manifest()
        self.assertEqual(VOCABULARY["release"], value["version"])
        self.assertEqual(value["entrypoints"], {"python": "agent_tools:register"})
        (provided,) = value["capabilities"]["provides"]
        self.assertEqual(provided["name"], contract.CAPABILITY)
        (reference,) = provided["contract_references"]
        self.assertEqual(reference["contract_digest"], contract.CONTRACT_DIGEST)
        card = next(view for view in value["view_types"] if view.get("bridge_version") == 4)
        access = card["tool_result_access"]
        self.assertEqual(
            (access["provider_id"], access["response_field"]),
            (contract.PROVIDER_ID, "presentation_json"),
        )
        self.assertEqual(access["contract_reference"]["contract_digest"], contract.CONTRACT_DIGEST)
        self.assertIn(contract.package(), value["capabilities"]["contracts"])

    @unittest.skipUnless(
        CORE_PYTHON.is_file(), "no Core checkout with a .venv beside this repository"
    )
    def test_core_accepts_what_the_tool_declares(self) -> None:
        completed = subprocess.run(
            (str(CORE_PYTHON), "-I", "-B", "-c", REGISTER, str(ROOT)),
            env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": os.environ.get("PATH", "")},
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr[-4000:])
        value = json.loads(completed.stdout)
        self.assertEqual(value["operation_approval"], "per_operation")
        self.assertEqual(value["egress"], "none")
        self.assertEqual(
            {value["digest"], value["family"], value["provider"]}, {contract.CONTRACT_DIGEST}
        )
        self.assertEqual(
            (value["effect"], value["risk"], value["name"]),
            ("read_only", "low", contract.PUBLIC_NAME),
        )


if __name__ == "__main__":
    unittest.main()
