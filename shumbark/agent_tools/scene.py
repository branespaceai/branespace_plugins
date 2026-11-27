"""Checks a new scene the Agent writes as a Shumbark change set, and makes its card and the Agent's summary.

The card's frame builds the scene with the Studio's own operations (ui/src/changes/operations.ts) on an empty scene.
This refuses what those operations would refuse, with the same tables (vocabulary.py, written from the Studio's),
so the Agent hears every problem at once instead of seeing a card that cannot show its scene. Numbers outside a
parameter's range are brought into it, as the Studio does, and said so in the notes.
"""

from __future__ import annotations

import json
import math
import re

from .vocabulary import VOCABULARY

FORMAT = "shumbark.changes"
CARD_FORMAT = "shumbark.scene_card.v1"
MAX_GROUPS = 16
MAX_OPERATIONS = 400
MAX_TARGETS = 1000
MAX_LISTED = 12
# The card's snapshot stays under the response field's 32 KiB, with room for its envelope.
MAX_CARD_BYTES = 30_000
HEX = re.compile(r"#[0-9a-fA-F]{6}")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
LINE_CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f]")
NUMERIC = ("length", "integer", "angle", "number")
OPERATIONS = {
    "create": ("as", "node", "name", "position", "rotation", "scale", "aim", "params", "colour"),
    "material.new": ("as", "preset", "name", "params"),
    "material.assign": ("targets", "material"),
    "modifier.add": ("target", "kind", "params", "as"),
    "environment": ("background", "ambient", "sky", "fog"),
}
OBJECTS, LIGHTS, MODIFIERS = VOCABULARY["objects"], VOCABULARY["lights"], VOCABULARY["modifiers"]
CREATABLE = (*OBJECTS, *LIGHTS, "camera")
LIMITS, ENVIRONMENT, MATERIAL = (
    VOCABULARY["limits"],
    VOCABULARY["environment"],
    VOCABULARY["material"],
)


class SceneRejected(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__(" ".join(problems))
        self.problems = problems


def encode(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def listed(items: list[str], limit: int = 40) -> str:
    return ", ".join(items[:limit]) + (
        f" and {len(items) - limit} more" if len(items) > limit else ""
    )


def _number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _no_constant(name: str) -> None:
    raise ValueError(name)


class _Check:
    """What checking holds while it reads the change set in order, as the Studio carries it out."""

    def __init__(self) -> None:
        self.problems: list[str] = []
        self.notes: list[str] = []
        self.objects: dict[str, str] = {}
        self.materials: set[str] = set()
        self.modifiers: set[str] = set()
        self.counts = {"objects": 0, "lights": 0, "cameras": 0, "materials": 0, "modifiers": 0}

    def problem(self, text: str) -> None:
        self.problems.append(text)

    def text(self, value: object, what: str, maximum: int = 200, lines: bool = False) -> bool:
        pattern = LINE_CONTROL if lines else CONTROL
        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > maximum
            or pattern.search(value)
        ):
            self.problem(f"{what} must be 1 to {maximum} printable characters.")
            return False
        return True

    def symbol(self, value: object, table: set[str] | dict[str, str], what: str) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not value or len(value) > LIMITS["symbol"]:
            self.problem(f'{what}\'s "as" name must be 1 to {LIMITS["symbol"]} characters.')
            return None
        if value in table:
            self.problem(f"The scene uses the name {value} twice.")
            return None
        return value

    def vector(
        self, value: object, what: str, limit: float | None = None, scale: bool = False
    ) -> None:
        if (
            not isinstance(value, list)
            or len(value) != 3
            or not all(_number(part) for part in value)
        ):
            self.problem(f"{what} must be three numbers.")
        elif limit is not None and any(abs(part) > limit for part in value):
            self.problem(f"{what} is out of range (at most {limit:g} either way).")
        elif scale and any(
            not LIMITS["scale"]["min"] <= abs(part) <= LIMITS["scale"]["max"] for part in value
        ):
            self.problem(
                f"{what} is out of range ({LIMITS['scale']['min']:g} to {LIMITS['scale']['max']:g})."
            )

    def params(self, owner: str, specs: list[dict], given: object) -> None:
        if not isinstance(given, dict):
            self.problem(f"The parameters of {owner} must be an object.")
            return
        known = {spec["key"]: spec for spec in specs}
        stray = [key for key in given if key not in known]
        if stray:
            plural = "s" if len(stray) > 1 else ""
            self.problem(
                f"{owner} has no parameter{plural} {listed(stray)}; its parameters are {listed(list(known))}."
            )
        for key, value in given.items():
            if key in known:
                self.value(owner, known[key], value)

    def value(self, owner: str, spec: dict, value: object) -> None:
        what, kind = f"{owner}: {spec['key']}", spec["type"]
        if kind == "boolean":
            if type(value) is not bool:
                self.problem(f"{what} must be true or false.")
        elif kind == "choice":
            if value not in spec.get("options", []):
                self.problem(f"{what} must be one of {listed(spec.get('options', []))}.")
        elif kind == "color":
            if not isinstance(value, str) or not HEX.fullmatch(value):
                self.problem(f"{what} must be written #rrggbb.")
        elif kind == "string":
            maximum = int(spec.get("max", 1000))
            if not isinstance(value, str) or len(value) > maximum or LINE_CONTROL.search(value):
                self.problem(f"{what} must be text of at most {maximum} characters.")
        elif not _number(value):
            self.problem(f"{what} must be a number.")
        else:
            fitted = round(value) if kind == "integer" else value
            fitted = min(spec.get("max", math.inf), max(spec.get("min", -math.inf), fitted))
            if fitted != value:
                self.notes.append(f"{what} is {fitted:g}; the scene asked for {value:g}.")

    def fields(self, op: dict, known: tuple[str, ...]) -> None:
        stray = [key for key in op if key != "op" and key not in known]
        if stray:
            self.problem(
                f"The {op['op']} operation has fields this release does not know: {listed(stray)}; "
                f"its fields are {', '.join(known)}."
            )


def _create(check: _Check, op: dict) -> None:
    node = op.get("node")
    if node not in CREATABLE:
        check.problem(
            f"A scene cannot create {str(node)[:40]}; it can create {', '.join(CREATABLE)}."
        )
        return
    name = op.get("name")
    if name is not None:
        check.text(name, "An object's name", LIMITS["name"])
    owner = name if isinstance(name, str) and name.strip() else f"The new {node}"
    if "position" in op:
        check.vector(op["position"], f"{owner}'s position", LIMITS["coordinate"])
    if "rotation" in op:
        check.vector(op["rotation"], f"{owner}'s rotation", LIMITS["rotation"])
    if "scale" in op:
        check.vector(op["scale"], f"{owner}'s scale", scale=True)
    if "aim" in op:
        if node in VOCABULARY["aimable"]:
            check.vector(op["aim"], f"{owner}'s aim", LIMITS["coordinate"])
        else:
            check.problem(f"A {node} cannot be aimed; only {', '.join(VOCABULARY['aimable'])} can.")
    if "colour" in op and (not isinstance(op["colour"], str) or not HEX.fullmatch(op["colour"])):
        check.problem(f"{owner}'s colour must be written #rrggbb.")
    family = "objects" if node in OBJECTS else "lights" if node in LIGHTS else "cameras"
    specs = (OBJECTS.get(node) or LIGHTS.get(node) or VOCABULARY["camera"])["params"]
    if "params" in op:
        check.params(owner, specs, op["params"])
    alias = check.symbol(op.get("as"), check.objects, owner)
    if alias is not None:
        check.objects[alias] = family
    check.counts[family] += 1


def _material_new(check: _Check, op: dict, fresh: set[str]) -> None:
    preset = op.get("preset")
    if preset is not None and not any(
        isinstance(preset, str) and preset.lower() == known.lower() for known in MATERIAL["presets"]
    ):
        check.problem(
            f"There is no material preset {str(preset)[:40]}; the presets are {listed(MATERIAL['presets'])}."
        )
    name = op.get("name")
    if name is not None:
        check.text(name, "A material's name", LIMITS["name"])
    owner = name if isinstance(name, str) and name.strip() else "A new material"
    if "params" in op:
        check.params(owner, MATERIAL["params"], op["params"])
    if op.get("as") is None:
        check.problem('A new material needs an "as" name, for objects to wear it by.')
        return
    alias = check.symbol(op["as"], check.materials, owner)
    if alias is not None:
        check.materials.add(alias)
        fresh.add(alias)
        check.counts["materials"] += 1


def _material_assign(check: _Check, op: dict, worn: set[str]) -> None:
    targets, material = op.get("targets"), op.get("material")
    if not isinstance(targets, list) or not targets or len(targets) > MAX_TARGETS:
        check.problem(
            'The material.assign operation needs a list of targets: the "as" names of objects.'
        )
        targets = []
    for target in targets:
        family = check.objects.get(target) if isinstance(target, str) else None
        if family is None:
            check.problem(
                f'There is no object {str(target)[:64]} yet: create it earlier, with "as": "{str(target)[:64]}".'
            )
        elif family != "objects":
            check.problem(f"{target} is not an object with geometry, so it cannot wear a material.")
    if not isinstance(material, str) or material not in check.materials:
        check.problem(
            f'There is no material {str(material)[:64]} yet: make it earlier with material.new and "as".'
        )
    else:
        worn.add(material)


def _modifier_add(check: _Check, op: dict) -> None:
    target, kind = op.get("target"), op.get("kind")
    if not isinstance(target, str) or check.objects.get(target) != "objects":
        check.problem(
            f'A modifier needs the "as" name of an object with geometry made earlier; {str(target)[:64]} is not one.'
        )
    if kind not in MODIFIERS:
        check.problem(
            f"There is no modifier {str(kind)[:40]} for a primitive; the modifiers are {listed(list(MODIFIERS))}."
        )
    elif "params" in op:
        check.params(
            f"{MODIFIERS[kind]['label']} on {str(target)[:64]}",
            MODIFIERS[kind]["params"],
            op["params"],
        )
    alias = check.symbol(op.get("as"), check.modifiers, "A modifier")
    if alias is not None:
        check.modifiers.add(alias)
    check.counts["modifiers"] += 1


def _environment(check: _Check, op: dict) -> None:
    for key in ("background", "ambient"):
        if key in op and (not isinstance(op[key], str) or not HEX.fullmatch(op[key])):
            check.problem(f"The environment's {key} must be written #rrggbb.")
    sky = op.get("sky")
    if isinstance(sky, dict):
        for key, value in sky.items():
            if key not in ENVIRONMENT["sky"]:
                check.problem(
                    f"The sky has no setting {str(key)[:40]}; its settings are {', '.join(ENVIRONMENT['sky'])}."
                )
            elif key == "light":
                limit = ENVIRONMENT["sky_light"]
                if not _number(value) or not limit["min"] <= value <= limit["max"]:
                    check.problem(
                        f"The sky's light must be a number from {limit['min']} to {limit['max']}."
                    )
            elif not isinstance(value, str) or not HEX.fullmatch(value):
                check.problem(f"The sky's {key} must be written #rrggbb.")
    elif sky is not None:
        check.problem("The sky must be an object, or null to take it away.")
    fog = op.get("fog")
    if isinstance(fog, dict):
        merged = ENVIRONMENT["fog_defaults"] | fog
        for key in fog:
            if key not in ENVIRONMENT["fog"]:
                check.problem(
                    f"The fog has no setting {str(key)[:40]}; its settings are {', '.join(ENVIRONMENT['fog'])}."
                )
        if merged["type"] not in ENVIRONMENT["fog_types"]:
            check.problem(f"The fog's type must be one of {', '.join(ENVIRONMENT['fog_types'])}.")
        if not isinstance(merged["color"], str) or not HEX.fullmatch(merged["color"]):
            check.problem("The fog's color must be written #rrggbb.")
        limit = ENVIRONMENT["fog_range"]
        if not all(
            _number(merged[key]) and limit["min"] <= merged[key] <= limit["max"]
            for key in ("near", "far")
        ):
            check.problem(
                f"The fog's near and far must be numbers from {limit['min']:g} to {limit['max']:g}."
            )
        elif merged["far"] <= merged["near"]:
            check.problem("The fog's far must be beyond its near.")
    elif fog is not None:
        check.problem("The fog must be an object, or null to take it away.")


def _read(scene_json: str) -> dict:
    text = scene_json.strip()
    if not text.startswith("{"):
        # Accept the change set inside a fenced block, as an answer in a chat shows one.
        for block in re.findall(r"```[^\n]*\n([\s\S]*?)```", text):
            if FORMAT in block:
                text = block.strip()
                break
    try:
        value = json.loads(text, parse_constant=_no_constant)
    except ValueError, RecursionError:
        raise SceneRejected(["scene_json is not valid JSON."]) from None
    if not isinstance(value, dict) or value.get("format") != FORMAT or value.get("version") != 1:
        raise SceneRejected(
            [
                f'scene_json must be a change set: {{"format":"{FORMAT}","version":1,"title":...,"groups":[...]}}.'
            ]
        )
    return value


def check(scene_json: str) -> tuple[dict, _Check]:
    """The change set and what checking found, or a SceneRejected with every problem found together."""
    changes, check = _read(scene_json), _Check()
    stray = [key for key in changes if key not in ("format", "version", "title", "by", "groups")]
    if stray:
        check.problem(
            f"The change set has fields this tool does not take: {listed(stray)}; "
            "it starts on an empty scene, so it needs no basis."
        )
    check.text(changes.get("title"), "The change set's title")
    if "by" in changes:
        check.text(changes["by"], "The change set's author")
    groups = changes.get("groups")
    if not isinstance(groups, list) or not 1 <= len(groups) <= MAX_GROUPS:
        raise SceneRejected([*check.problems, f"A change set holds 1 to {MAX_GROUPS} groups."])
    if (
        sum(
            len(group.get("ops", []))
            for group in groups
            if isinstance(group, dict) and isinstance(group.get("ops"), list)
        )
        > MAX_OPERATIONS
    ):
        raise SceneRejected(
            [*check.problems, f"A scene for a card holds at most {MAX_OPERATIONS} operations."]
        )
    for position, group in enumerate(groups, 1):
        if (
            not isinstance(group, dict)
            or not isinstance(group.get("ops"), list)
            or not group["ops"]
        ):
            check.problem(f"Group {position} must be an object with a title and a list of ops.")
            continue
        check.fields({"op": f"group {position}", **group}, ("title", "why", "note", "ops"))
        check.text(group.get("title"), f"Group {position}'s title")
        if "why" in group:
            check.text(group["why"], f"Group {position}'s reason", 2000, lines=True)
        if "note" in group:
            check.text(group["note"], f"Group {position}'s note", 64)
        fresh: set[str] = set()
        worn: set[str] = set()
        for op in group["ops"]:
            if not isinstance(op, dict) or op.get("op") not in OPERATIONS:
                name = op.get("op") if isinstance(op, dict) else op
                check.problem(
                    f"This tool cannot do {str(name)[:40]}; on an empty scene it does {', '.join(OPERATIONS)}."
                )
                continue
            check.fields(op, OPERATIONS[op["op"]])
            if op["op"] == "create":
                _create(check, op)
            elif op["op"] == "material.new":
                _material_new(check, op, fresh)
            elif op["op"] == "material.assign":
                _material_assign(check, op, worn)
            elif op["op"] == "modifier.add":
                _modifier_add(check, op)
            else:
                _environment(check, op)
        for material in sorted(fresh - worn):
            check.problem(
                f"The material {material} is made in group {position} and no object wears it there."
            )
    if check.counts["objects"] == 0 and not check.problems:
        check.problem(
            f"The scene has no objects to show: create at least one {', '.join(OBJECTS)}."
        )
    if check.problems:
        raise SceneRejected(check.problems)
    return changes, check


def show(scene_json: str) -> tuple[dict, str]:
    """The Agent's summary and the card's snapshot of a scene that passes, or a SceneRejected."""
    changes, found = check(scene_json)
    card = encode(
        {
            "schema_version": 1,
            "format": CARD_FORMAT,
            "release": VOCABULARY["release"],
            "title": changes["title"],
            "changes": changes,
        }
    )
    size = len(card.encode("utf-8"))
    if size > MAX_CARD_BYTES:
        raise SceneRejected(
            [
                f"The scene is too large for a card ({size} bytes; at most {MAX_CARD_BYTES}): use fewer objects."
            ]
        )
    summary = {
        "status": "prepared",
        "title": changes["title"],
        **found.counts,
        "card": (
            "Prepared a read-only scene for the conversation card. "
            "Saving a .shumbark file is a separate action in Shumbark Studio."
        ),
    }
    if found.notes:
        summary["notes"] = found.notes[:MAX_LISTED]
    return summary, card


def rejected(problems: list[str]) -> dict:
    listed_problems = problems[:MAX_LISTED]
    if len(problems) > MAX_LISTED:
        listed_problems.append(f"{len(problems) - MAX_LISTED} more problems not listed.")
    return {
        "status": "rejected",
        "problems": listed_problems,
        "hint": (
            "Fix every problem and call again. The scene starts empty: "
            'give objects and materials "as" names to refer to them.'
        ),
    }


def handle(request, context):
    try:
        summary, presentation = show(request.payload["scene_json"])
    except SceneRejected as rejection:
        summary, presentation = rejected(rejection.problems), ""
    context.complete(
        {
            "settlement": "succeeded",
            "effect_certainty": "no_effect",
            "failure_kind": None,
            "recovery": "engine_may_replan",
            "diagnostic_code": None,
        }
    )
    return {"schema_version": 1, "result_json": encode(summary), "presentation_json": presentation}
