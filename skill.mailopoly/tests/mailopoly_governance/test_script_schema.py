"""The schema subset of the mailopoly skill (design 9): admission by position, validation as
jsonschema 4.26 decides, canonical keys, the charged step limit, errors and output schemas; every
vector of 9.8.

Where jsonschema 4.26 is the reference, the expected result is written here by hand; jsonschema is
never imported, and the subset may refuse what jsonschema accepts, never the reverse. Every schema
and value is invented. Python 3.9 or later, standard library only.
"""

from __future__ import annotations

import copy
import json
import unittest

from mailopoly_harness import fakes_data as D, fakes_net as N
from mailopoly_harness.support import ScriptTestCase, load

READ = load("read")
SCHEMAS = READ.SCHEMAS
DIALECTS = (
    "https://json-schema.org/draft/2020-12/schema",
    "https://json-schema.org/draft/2019-09/schema",
    "http://json-schema.org/draft-07/schema#",
)
# Design 9.2's refused keywords, each with a value of the shape its own draft gives it.
REFUSED = {
    "pattern": "^[a-z]+$",
    "patternProperties": {"^x": {}},
    "propertyNames": {"maxLength": 3},
    "if": {"type": "string"},
    "then": {"minLength": 1},
    "else": {"type": "null"},
    "dependentSchemas": {"a": {"required": ["b"]}},
    "dependentRequired": {"a": ["b"]},
    "dependencies": {"a": ["b"]},
    "contains": {"type": "string"},
    "minContains": 1,
    "maxContains": 2,
    "prefixItems": [{"type": "string"}],
    "additionalItems": False,
    "unevaluatedItems": False,
    "unevaluatedProperties": False,
    "contentEncoding": "base64",
    "contentMediaType": "application/json",
    "contentSchema": {"type": "object"},
    "$id": "https://example.com/schema",
    "$anchor": "here",
    "$dynamicRef": "#meta",
    "$dynamicAnchor": "meta",
    "$recursiveRef": "#",
    "$recursiveAnchor": True,
    "$vocabulary": {"https://example.com/vocab": True},
    "discriminator": {"propertyName": "kind"},
    "nullable": True,
}
NULLABLE = {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None, "title": "Folder"}
ATTENDEE = {
    "properties": {
        "email": {"title": "Email", "type": "string"},
        "name": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None, "title": "Name"},
    },
    "required": ["email"],
    "title": "TaskAttendee",
    "type": "object",
}
# A Pydantic-shaped input schema as Glama shows them ([V] lines 140-368, 446-510), invented.
TASKS = {
    "$defs": {"TaskAttendee": ATTENDEE},
    "additionalProperties": True,
    "properties": {
        "folder": NULLABLE,
        "summarize": {"default": False, "title": "Summarize", "type": "boolean"},
        "attendees": {
            "items": {"$ref": "#/$defs/TaskAttendee"},
            "title": "Attendees",
            "type": "array",
        },
        "extra": {"items": {}, "title": "Extra", "type": "array"},
        "amount": {"title": "Amount", "type": "number"},
    },
    "title": "list_tasksArguments",
    "type": "object",
}


def obj(**properties):
    """An object schema with these properties, in this order."""
    return {"type": "object", "properties": properties}


def with_defs(schema, defs, container="$defs"):
    value = dict(schema)
    value[container] = defs
    return value


def reason(schema):
    """The admission reason of a schema, or "admitted"."""
    try:
        SCHEMAS.admit(schema)
    except SCHEMAS.Unsupported as unsupported:
        return unsupported.reason
    return "admitted"


def outcome(schema, value, check=None):
    """Return "valid", or the keyword and JSON pointer of the first failure."""
    admitted = SCHEMAS.admit(schema)
    try:
        SCHEMAS.validate(admitted, value, check)
    except SCHEMAS.Invalid as invalid:
        return invalid.keyword, invalid.at
    return "valid"


def field(schema, value):
    """One value as the property f: "valid", its failing keyword at /f, or the whole failure."""
    found = outcome(obj(f=schema), {"f": value})
    return found[0] if found != "valid" and found[1] == "/f" else found


def fanout(leaf, levels=4, width=32):
    """The critic's $defs fan-out (9.5): each level an anyOf of 32 references to the level below,
    four levels deep, so that a failing leaf is tried 32**4 times without a step limit."""
    defs, below = {"Leaf": leaf}, "Leaf"
    for level in range(levels):
        name = f"Level{level}"
        defs[name] = {"anyOf": [{"$ref": "#/$defs/" + below} for _ in range(width)]}
        below = name
    return with_defs(obj(query={"$ref": "#/$defs/" + below}), defs)


def nodes(count):
    """An object schema of exactly count schema nodes, every one an object: the root and
    properties holding anyOf lists of empty schemas."""
    properties, left = {}, count - 1
    while left:
        take = min(left, 32)
        inner = {"anyOf": [{} for _ in range(take - 1)]} if take > 1 else {}
        properties[f"p{len(properties)}"] = inner
        left -= take
    return {"type": "object", "properties": properties}


def nested(levels):
    """An object schema nested levels schema levels deep through properties."""
    node = {}
    for _ in range(levels - 1):
        node = {"properties": {"a": node}}
    return dict(node, type="object")


def chain(references):
    """An object schema whose property follows a chain of this many $ref through $defs."""
    defs = {f"D{i}": {"$ref": f"#/$defs/D{i + 1}"} for i in range(1, references)}
    defs[f"D{references}"] = {"type": "string"}
    return with_defs(obj(x={"$ref": "#/$defs/D1"}), defs)


def sized(size):
    """An object schema whose canonical JSON (sorted keys, no spaces, ASCII) is size bytes."""
    base = {"description": "", "type": "object"}
    empty = len(json.dumps(base, ensure_ascii=True, sort_keys=True, separators=(",", ":")))
    return dict(base, description="x" * (size - empty))


class PydanticShapeTest(unittest.TestCase):
    """9.8: Pydantic shapes, each admitted and validating as jsonschema 4.26 would."""

    def test_nullable_string_with_default_and_title(self):
        self.assertEqual(reason(obj(folder=NULLABLE)), "admitted")
        self.assertEqual(field(NULLABLE, "x"), "valid")
        self.assertEqual(field(NULLABLE, None), "valid")
        self.assertEqual(field(NULLABLE, 1), "anyOf")

    def test_boolean_with_default_false(self):
        shape = {"default": False, "title": "Summarize", "type": "boolean"}
        self.assertEqual([field(shape, value) for value in (True, False)], ["valid", "valid"])
        self.assertEqual([field(shape, value) for value in ("false", 0, None)], ["type"] * 3)

    def test_defs_with_items_referring_to_a_definition(self):
        self.assertEqual(reason(TASKS), "admitted")
        good = [{"email": "user@example.com"}, {"email": "user@example.com", "name": None}]
        self.assertEqual(outcome(TASKS, {"attendees": good, "amount": 1}), "valid")
        bad = [{"email": "user@example.com"}, {"name": "Someone"}]
        self.assertEqual(outcome(TASKS, {"attendees": bad}), ("required", "/attendees/1"))
        bad = [{"email": 7}]
        self.assertEqual(outcome(TASKS, {"attendees": bad}), ("type", "/attendees/0/email"))
        self.assertEqual(outcome(TASKS, {"attendees": {}}), ("type", "/attendees"))

    def test_additional_properties_true_and_empty_items(self):
        value = {"unknown": [1, "x"], "extra": [None, {"a": [1]}, "x", 2.5, True]}
        self.assertEqual(outcome(TASKS, value), "valid")
        self.assertEqual(outcome(TASKS, {"extra": "x"}), ("type", "/extra"))

    def test_number(self):
        for value in (1, 1.5, -2.5e10, 0, 10**20):
            self.assertEqual(field({"type": "number"}, value), "valid", value)
        for value in ("1", True, False, None, [1]):
            self.assertEqual(field({"type": "number"}, value), "type", value)

    def test_the_invented_catalog(self):
        """Every input and output schema of the invented catalog is admitted, but the one with a
        pattern keyword; a property merely named pattern is data."""
        found = {
            tool["name"]: reason(tool["inputSchema"])
            for tool in D.catalog()
            if tool["name"] != "search_regex"
        }
        self.assertEqual(set(found.values()), {"admitted"}, found)
        regex = D.find(D.catalog(), "search_regex")
        self.assertEqual(reason(regex["inputSchema"]), "schema_unsupported:pattern")
        for tool in (D.search_emails(), D.save_draft()):
            self.assertEqual(reason(tool["outputSchema"]), "admitted")
        draft = D.save_draft()["inputSchema"]
        to = [{"email": "user@example.com", "name": None}]
        self.assertEqual(outcome(draft, {"body": "Hello", "to": to}), "valid")
        self.assertEqual(outcome(draft, {"to": to}), ("required", ""))
        self.assertEqual(outcome(draft, {"body": "x" * 3001}), ("maxLength", "/body"))
        self.assertEqual(outcome(draft, {"body": "x", "to": [{}]}), ("required", "/to/0"))


class MultipleOfTest(unittest.TestCase):
    """9.4: multipleOf as jsonschema 4.26 decides it (P2/multipleof_js.out.txt)."""

    def test_float_divisors(self):
        for value, divisor, expected in (
            (19.99, 0.01, "multipleOf"),
            (0.3, 0.1, "multipleOf"),
            (4.35, 0.05, "multipleOf"),
            (1.5, 0.5, "valid"),
            (7, 0.5, "valid"),
            (1e308, 0.5, "valid"),
            (-1.5, 0.5, "valid"),
        ):
            schema = {"type": "number", "multipleOf": divisor}
            self.assertEqual(field(schema, value), expected, (value, divisor))

    def test_integer_divisors(self):
        for value, divisor, expected in (
            (4.0, 2, "valid"),
            (4.5, 2, "multipleOf"),
            (10, 3, "multipleOf"),
            (9, 3, "valid"),
            (0, 7, "valid"),
        ):
            schema = {"type": "number", "multipleOf": divisor}
            self.assertEqual(field(schema, value), expected, (value, divisor))

    def test_divisor_shape(self):
        for divisor in (0, -1, True, "2", None):
            schema = obj(f={"multipleOf": divisor})
            self.assertEqual(reason(schema), "schema_unsupported:multipleOf", divisor)
        self.assertEqual(field({"multipleOf": 2}, "x"), "valid")


class KickStartTest(unittest.TestCase):
    """The kick-start's vectors (KICK/tests/unit/test_schema_projection.py:7-21) and $id."""

    def test_basic(self):
        self.assertEqual(outcome({"type": "object"}, {}), "valid")

    def test_required(self):
        schema = {"type": "object", "required": ["x"]}
        self.assertEqual(outcome(schema, {}), ("required", ""))
        self.assertEqual(outcome(schema, {"x": None}), "valid")

    def test_integer_with_true(self):
        self.assertEqual(outcome(obj(x={"type": "integer"}), {"x": True}), ("type", "/x"))

    def test_additional_properties_false(self):
        schema = {"type": "object", "additionalProperties": False}
        self.assertEqual(outcome(schema, {"x": 1}), ("additionalProperties", "/x"))
        self.assertEqual(outcome(schema, {}), "valid")
        schema = dict(obj(a={}), additionalProperties=False)
        self.assertEqual(outcome(schema, {"a": 1}), "valid")
        self.assertEqual(outcome(schema, {"a": 1, "b": 2}), ("additionalProperties", "/b"))
        schema = dict(obj(a={}), additionalProperties={"type": "string"})
        self.assertEqual(outcome(schema, {"a": 1, "b": "x"}), "valid")
        self.assertEqual(outcome(schema, {"a": 1, "b": 2}), ("type", "/b"))

    def test_local_ref(self):
        schema = with_defs(obj(x={"$ref": "#/$defs/s"}), {"s": {"type": "string"}})
        self.assertEqual(outcome(schema, {"x": "x"}), "valid")
        self.assertEqual(outcome(schema, {"x": 1}), ("type", "/x"))
        schema = with_defs(obj(x={"$ref": "#/definitions/s"}), {"s": {}}, "definitions")
        self.assertEqual(reason(schema), "admitted")

    def test_remote_ref(self):
        for target in ("https://evil.example/schema", "http://x", "other.json#/$defs/s"):
            schema = with_defs(obj(x={"$ref": target}), {"s": {"type": "string"}})
            self.assertEqual(reason(schema), "schema_ref", target)

    def test_pattern_keyword(self):
        schema = obj(x={"type": "string", "pattern": "(a+)+$"})
        self.assertEqual(reason(schema), "schema_unsupported:pattern")

    def test_unknown_dialect(self):
        schema = {"$schema": "https://evil.example/schema", "type": "object"}
        self.assertEqual(reason(schema), "schema_unsupported:$schema")

    def test_id(self):
        schema = {"$id": "https://example.com/tool", "type": "object"}
        self.assertEqual(reason(schema), "schema_unsupported:$id")
        self.assertEqual(reason(obj(x={"$id": "#x"})), "schema_unsupported:$id")


class PositionTest(unittest.TestCase):
    """9.3: keywords are read by position, never by name."""

    def test_property_names_that_look_like_keywords(self):
        schema = obj(**{name: {"type": "string"} for name in ("pattern", "$ref", "if", "format")})
        schema["properties"].update({"not": {}, "items": {}, "$id": {}, "nullable": {}})
        self.assertEqual(reason(schema), "admitted")
        value = {"pattern": "^(a+)+$", "$ref": "https://evil.example/x", "if": "x", "format": "y"}
        self.assertEqual(outcome(schema, value), "valid")
        self.assertEqual(outcome(schema, dict(value, pattern=1)), ("type", "/pattern"))
        defs = {"pattern": {"type": "string"}, "if": {}}
        self.assertEqual(reason(with_defs(obj(x={"$ref": "#/$defs/pattern"}), defs)), "admitted")
        self.assertEqual(reason(with_defs(obj(), {"$id": {}}, "definitions")), "admitted")

    def test_data_positions_are_never_walked(self):
        for schema in (
            obj(a={"type": "object", "default": {"pattern": "x"}}),
            obj(a={"enum": [{"$ref": "http://x"}, "y"]}),
            obj(a={"const": {"if": {"type": "string"}, "$id": "x"}}),
            obj(a={"examples": [{"pattern": "^x"}, {"$ref": "http://x"}]}),
            obj(a={"title": "pattern", "description": "if", "$comment": "$ref"}),
            obj(a={"format": "regex", "deprecated": True, "readOnly": True, "writeOnly": False}),
        ):
            self.assertEqual(reason(schema), "admitted", schema)
        schema = obj(a={"enum": [{"$ref": "http://x"}, "y"]})
        self.assertEqual(outcome(schema, {"a": {"$ref": "http://x"}}), "valid")
        self.assertEqual(outcome(schema, {"a": {"$ref": "http://y"}}), ("enum", "/a"))

    def test_pattern_as_a_keyword_at_any_depth(self):
        bad = {"pattern": "x"}
        for schema in (
            dict(obj(), pattern="x"),
            obj(a=bad),
            obj(a={"type": "array", "items": bad}),
            obj(a={"additionalProperties": bad}),
            obj(a={"not": bad}),
            obj(a={"allOf": [{}, bad]}),
            obj(a={"anyOf": [{"type": "null"}, bad]}),
            obj(a={"oneOf": [bad]}),
            with_defs(obj(), {"Deep": {"properties": {"b": {"items": {"anyOf": [bad]}}}}}),
            with_defs(obj(), {"Deep": bad}, "definitions"),
            obj(a={"properties": {"b": {"properties": {"c": bad}}}}),
        ):
            self.assertEqual(reason(schema), "schema_unsupported:pattern", schema)


class EqualityTest(unittest.TestCase):
    """9.4: types and JSON equality through canonical keys."""

    def test_integer(self):
        for value, expected in ((1, "valid"), (1.0, "valid"), (-3, "valid"), (1.5, "type")):
            self.assertEqual(field({"type": "integer"}, value), expected, value)
        for value in (True, False, "1", None):
            self.assertEqual(field({"type": "integer"}, value), "type", value)
        self.assertEqual(field({"type": ["integer", "null"]}, None), "valid")
        self.assertEqual(field({"type": ["integer", "string"]}, True), "type")

    def test_number_and_boolean_kinds_stay_apart(self):
        self.assertEqual(field({"type": "number"}, True), "type")
        self.assertEqual(field({"type": "boolean"}, 1), "type")
        self.assertEqual(field({"type": "boolean"}, 0.0), "type")
        self.assertEqual(field({"type": "null"}, False), "type")

    def test_unique_items(self):
        unique = {"type": "array", "uniqueItems": True}
        for value in ([1, 1.0], [{"a": 1}, {"a": 1.0}], [[1], [1.0]], [-0.0, 0], ["x", "x"]):
            self.assertEqual(field(unique, value), "uniqueItems", value)
        for value in ([True, 1], [False, 0], [None, 0], ["1", 1], [[True], [1]], [{"a": 1}, {}]):
            self.assertEqual(field(unique, value), "valid", value)
        self.assertEqual(field({"uniqueItems": False}, [1, 1]), "valid")

    def test_canonical_keys(self):
        key = SCHEMAS.canonical_key
        self.assertEqual(key({"a": 1}), key({"a": 1.0}))
        self.assertEqual(key({"b": [1.0], "a": None}), key({"a": None, "b": [1]}))
        self.assertEqual(key(-0.0), key(0))
        self.assertNotEqual(key("1"), key(1))
        self.assertNotEqual(key(True), key(1))
        self.assertNotEqual(key(False), key(0))
        self.assertNotEqual(key(None), key(0))
        self.assertNotEqual(key([1, 2]), key([2, 1]))
        self.assertNotEqual(key(0.1), key(0.10000000000000002))

    def test_enum_and_const(self):
        self.assertEqual(field({"enum": [1, "a"]}, 1.0), "valid")
        self.assertEqual(field({"enum": [0]}, -0.0), "valid")
        self.assertEqual(field({"enum": [1]}, True), "enum")
        self.assertEqual(field({"enum": [True]}, 1), "enum")
        self.assertEqual(field({"enum": [1]}, "1"), "enum")
        self.assertEqual(field({"const": {"a": 1}}, {"a": 1.0}), "valid")
        self.assertEqual(field({"const": {"a": 1}}, {"a": 1, "b": 2}), "const")
        self.assertEqual(field({"const": True}, 1), "const")
        self.assertEqual(field({"const": 0}, False), "const")
        self.assertEqual(field({"const": None}, None), "valid")

    def test_one_of_any_of_all_of_and_not(self):
        one = {"oneOf": [{"type": "integer"}, {"type": "number"}]}
        self.assertEqual(field(one, 1), "oneOf")
        self.assertEqual(field(one, 1.5), "valid")
        self.assertEqual(field(one, "x"), "oneOf")
        any_ = {"anyOf": [{"type": "integer"}, {"minimum": 0}]}
        self.assertEqual([field(any_, v) for v in (-1, 0.5, "x")], ["valid", "valid", "valid"])
        self.assertEqual(field(any_, -0.5), "anyOf")
        all_ = {"allOf": [{"type": "integer"}, {"minimum": 3}]}
        self.assertEqual([field(all_, v) for v in (5, 2, "x")], ["valid", "minimum", "type"])
        self.assertEqual(field({"not": {"type": "string"}}, "x"), "not")
        self.assertEqual(field({"not": {"type": "string"}}, 1), "valid")
        self.assertEqual(field({"not": {}}, None), "not")
        self.assertEqual(field({"not": False}, None), "valid")

    def test_bounds_and_counts(self):
        number = {"minimum": 1, "maximum": 3, "exclusiveMaximum": 3.5, "exclusiveMinimum": 0}
        self.assertEqual([field(number, v) for v in (1, 3, 2.5)], ["valid"] * 3)
        self.assertEqual([field(number, v) for v in (0.5, 3.25)], ["minimum", "maximum"])
        self.assertEqual(field({"exclusiveMinimum": 0}, 0), "exclusiveMinimum")
        self.assertEqual(field({"exclusiveMaximum": 1}, 1.0), "exclusiveMaximum")
        self.assertEqual(field({"minItems": 2}, [1]), "minItems")
        self.assertEqual(field({"maxItems": 1}, [1, 2]), "maxItems")
        self.assertEqual(field({"minProperties": 1}, {}), "minProperties")
        self.assertEqual(field({"maxProperties": 1}, {"a": 1, "b": 2}), "maxProperties")
        self.assertEqual(field({"maxLength": 1, "maxItems": 0}, 5), "valid")

    def test_lengths_count_code_points(self):
        self.assertEqual(field({"maxLength": 3}, "\u00e9\u00e8\u00ea"), "valid")
        self.assertEqual(field({"maxLength": 1}, "\U0001f600"), "valid")
        self.assertEqual(field({"maxLength": 2}, "abc"), "maxLength")
        self.assertEqual(field({"minLength": 2}, "\U0001f600"), "minLength")
        self.assertEqual(field({"minLength": 2}, "\u00e9\u00e9"), "valid")
        self.assertEqual(field({"format": "email", "type": "string"}, "not an address"), "valid")


class ShapeTest(unittest.TestCase):
    """9.1 and 9.2: shape rules and limits."""

    def test_draft_07_tuple_items(self):
        schema = obj(a={"type": "array", "items": [{"type": "string"}, {"type": "integer"}]})
        self.assertEqual(reason(schema), "schema_unsupported:items")
        self.assertEqual(reason(obj(a={"items": True})), "admitted")
        self.assertEqual(field({"items": False}, [1]), ("items", "/f/0"))
        self.assertEqual(field({"items": False}, []), "valid")

    def test_boolean_exclusive_bounds(self):
        for keyword in ("exclusiveMinimum", "exclusiveMaximum", "minimum", "maximum"):
            schema = obj(a={"type": "number", keyword: True})
            self.assertEqual(reason(schema), "schema_unsupported:" + keyword)

    def test_ref_beside_a_validation_keyword(self):
        defs = {"S": {"type": "string"}}
        schema = with_defs(obj(a={"$ref": "#/$defs/S", "type": "string"}), defs)
        self.assertEqual(reason(schema), "schema_ref")
        schema = with_defs(obj(a={"$ref": "#/$defs/S", "maxLength": 3}), defs)
        self.assertEqual(reason(schema), "schema_ref")
        notes = {"$ref": "#/$defs/S", "title": "A", "description": "B", "default": None}
        self.assertEqual(reason(with_defs(obj(a=notes), defs)), "admitted")

    def test_ref_forms(self):
        defs = {"S": {"type": "string"}, "a/b": {}, "T.x-1_": {}}
        for target in ("#/$defs/Missing", "#", "#/$defs/S/type", "#/$defs/a~1b", "S", 7, None):
            schema = with_defs(obj(a={"$ref": target}), defs)
            self.assertEqual(reason(schema), "schema_ref", target)
        self.assertEqual(reason(with_defs(obj(a={"$ref": "#/$defs/T.x-1_"}), defs)), "admitted")
        schema = with_defs(obj(a={"$ref": "#/$defs/S"}), {"S": {}}, "definitions")
        self.assertEqual(reason(schema), "schema_ref")

    def test_reference_cycles(self):
        for defs in (
            {"A": {"$ref": "#/$defs/B"}, "B": {"$ref": "#/$defs/A"}},
            {"A": {"$ref": "#/$defs/A"}},
            {"A": {"type": "object", "properties": {"next": {"$ref": "#/$defs/A"}}}},
            {
                "A": {"items": {"anyOf": [{"type": "null"}, {"$ref": "#/$defs/B"}]}},
                "B": {"$ref": "#/$defs/A"},
            },
        ):
            self.assertEqual(reason(with_defs(obj(), defs)), "schema_recursive", defs)
            schema = with_defs(obj(x={"$ref": "#/$defs/A"}), defs)
            self.assertEqual(reason(schema), "schema_recursive", defs)

    def test_reference_chains(self):
        self.assertEqual(reason(chain(16)), "admitted")
        self.assertEqual(outcome(chain(16), {"x": "x"}), "valid")
        self.assertEqual(outcome(chain(16), {"x": 1}), ("type", "/x"))
        self.assertEqual(reason(chain(17)), "schema_too_deep")

    def test_nodes_depth_and_bytes(self):
        self.assertEqual(reason(nodes(2048)), "admitted")
        self.assertEqual(reason(nodes(2049)), "schema_too_large")
        self.assertEqual(reason(nested(24)), "admitted")
        self.assertEqual(reason(nested(25)), "schema_too_deep")
        self.assertEqual(reason(sized(65536)), "admitted")
        self.assertEqual(reason(sized(65537)), "schema_too_large")

    def test_member_limits(self):
        for keyword, build, most in (
            ("$defs", lambda n: with_defs(obj(), {f"d{i}": {} for i in range(n)}), 128),
            (
                "definitions",
                lambda n: with_defs(obj(), {f"d{i}": {} for i in range(n)}, "definitions"),
                128,
            ),
            ("properties", lambda n: obj(**{f"p{i}": {} for i in range(n)}), 256),
            ("enum", lambda n: obj(a={"enum": list(range(n))}), 512),
            ("required", lambda n: dict(obj(), required=[f"r{i}" for i in range(n)]), 256),
            ("allOf", lambda n: obj(a={"allOf": [{} for _ in range(n)]}), 32),
            ("anyOf", lambda n: obj(a={"anyOf": [{} for _ in range(n)]}), 32),
            ("oneOf", lambda n: obj(a={"oneOf": [{} for _ in range(n)]}), 32),
        ):
            self.assertEqual(reason(build(most)), "admitted", keyword)
            self.assertEqual(reason(build(most + 1)), "schema_too_large", keyword)
        for keyword in ("allOf", "anyOf", "oneOf"):
            self.assertEqual(reason(obj(a={keyword: []})), "schema_unsupported:" + keyword)
        self.assertEqual(reason(dict(obj(), required=["a", "a"])), "schema_unsupported:required")

    def test_type_and_count_shapes(self):
        for kind in ("object", "array", "string", "integer", "number", "boolean", "null"):
            self.assertEqual(reason(obj(a={"type": kind})), "admitted", kind)
        for kind in ("float", "any", [], ["string", "string"], ["string", 1], None):
            self.assertEqual(reason(obj(a={"type": kind})), "schema_unsupported:type", kind)
        self.assertEqual(reason(obj(a={"maxLength": 2**31 - 1})), "admitted")
        for count in (-1, 2**31, 1.0, True, "1"):
            self.assertEqual(reason(obj(a={"maxLength": count})), "schema_unsupported:maxLength")
        self.assertEqual(reason({"type": "array"}), "schema_unsupported:type")
        self.assertEqual(reason({"properties": {}}), "schema_unsupported:type")
        self.assertEqual(reason({"type": ["object"]}), "schema_unsupported:type")

    def test_dialects_only_at_the_root(self):
        for dialect in DIALECTS:
            self.assertEqual(reason({"$schema": dialect, "type": "object"}), "admitted", dialect)
            self.assertEqual(reason(obj(a={"$schema": dialect})), "schema_unsupported:$schema")
        for dialect in (
            "http://json-schema.org/draft-07/schema",
            "http://json-schema.org/draft-04/schema#",
            "https://json-schema.org/draft/2020-12/schema#",
            DIALECTS[0].upper(),
            1,
        ):
            schema = {"$schema": dialect, "type": "object"}
            self.assertEqual(reason(schema), "schema_unsupported:$schema", dialect)


class RefusedKeywordTest(unittest.TestCase):
    """9.2: every refused keyword, alone, refused with its name; nothing is stripped."""

    def test_each_refused_keyword_alone(self):
        self.assertEqual(len(REFUSED), 28)
        for keyword, value in REFUSED.items():
            expected = "schema_unsupported:" + keyword
            self.assertEqual(reason({"type": "object", keyword: value}), expected)
            self.assertEqual(reason(obj(a={keyword: value})), expected)

    def test_unknown_keywords(self):
        for keyword in ("foo", "x_nullable", "minimumLength", "$ref_", "A" * 32, "examples_"):
            expected = "schema_unsupported:" + keyword
            self.assertEqual(reason(obj(a={keyword: 1})), expected, keyword)
        for keyword in ("x-custom", "k1", "A" * 33, "", "\u00e9", "a b", "$ref/x"):
            self.assertEqual(reason(obj(a={keyword: 1})), "schema_unsupported", keyword)

    def test_nothing_is_stripped(self):
        schema = obj(a={"type": "string", "pattern": "x"})
        before = copy.deepcopy(schema)
        self.assertEqual(reason(schema), "schema_unsupported:pattern")
        self.assertEqual(schema, before)


class ErrorTest(unittest.TestCase):
    """9.6: the first failure in a depth-first, document-order walk, with its pointer."""

    def test_document_order(self):
        forward = obj(a={"type": "string"}, b={"type": "integer"})
        self.assertEqual(outcome(forward, {"b": "x", "a": 1}), ("type", "/a"))
        backward = obj(b={"type": "integer"}, a={"type": "string"})
        self.assertEqual(outcome(backward, {"a": 1, "b": "x"}), ("type", "/b"))
        self.assertEqual(field({"maxLength": 1, "type": "integer"}, "abc"), "maxLength")
        self.assertEqual(field({"type": "integer", "maxLength": 1}, "abc"), "type")
        first = {"type": "object", "required": ["z"], "properties": {"a": {"type": "string"}}}
        self.assertEqual(outcome(first, {"a": 1}), ("required", ""))
        first = {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["z"]}
        self.assertEqual(outcome(first, {"a": 1}), ("type", "/a"))

    def test_pointers(self):
        listed = obj(list={"type": "array", "items": obj(name={"type": "string"})})
        value = {"list": [{"name": "x"}, {"name": 2}]}
        self.assertEqual(outcome(listed, value), ("type", "/list/1/name"))
        for name, shown in (
            ("a b", "*"),
            ("a/b", "*"),
            ("a~b", "*"),
            ("", "*"),
            ("\u00e9", "*"),
            ("x" * 65, "*"),
            ("x" * 64, "x" * 64),
            ("Ok.name-1_", "Ok.name-1_"),
        ):
            schema = obj(**{name: {"type": "string"}})
            self.assertEqual(outcome(schema, {name: 1}), ("type", "/" + shown), name)
            loose = {"type": "object", "additionalProperties": {"type": "string"}}
            self.assertEqual(outcome(loose, {name: 1}), ("type", "/" + shown), name)

    def test_pointer_cut_at_200(self):
        name, schema, value = "n" * 64, {"type": "string"}, 1
        for _ in range(4):
            schema, value = obj(**{name: schema}), {name: value}
        keyword, at = outcome(schema, value)
        self.assertEqual((keyword, at), ("type", ("/" + name) * 3 + "/" + name[:4]))
        self.assertEqual(len(at), 200)

    def test_any_of_and_one_of_fail_at_their_own_location(self):
        branches = [obj(a={"type": "string"}), {"type": "null"}]
        for keyword in ("anyOf", "oneOf"):
            schema = obj(f={keyword: branches})
            self.assertEqual(outcome(schema, {"f": {"a": 1}}), (keyword, "/f"))
            self.assertEqual(
                outcome({"type": "object", keyword: branches}, {"a": 1}), (keyword, "")
            )
        schema = obj(f={"allOf": branches[:1]})
        self.assertEqual(outcome(schema, {"f": {"a": 1}}), ("type", "/f/a"))

    def test_false_schemas_name_their_keyword(self):
        self.assertEqual(field(obj(a=False), {"a": 1}), ("properties", "/f/a"))
        self.assertEqual(field(obj(a=False), {}), "valid")
        schema = with_defs(obj(f={"$ref": "#/$defs/No"}), {"No": False})
        self.assertEqual(outcome(schema, {"f": 1}), ("$ref", "/f"))
        self.assertEqual(field({"allOf": [True, False]}, 1), "allOf")

    def test_no_default_is_filled_in_and_nothing_corrected(self):
        value = {"folder": None, "amount": 20.0, "attendees": [{"email": "user@example.com"}]}
        before = copy.deepcopy(value)
        self.assertEqual(outcome(TASKS, value), "valid")
        self.assertEqual(value, before)
        self.assertEqual(json.dumps(value, sort_keys=True), json.dumps(before, sort_keys=True))
        self.assertNotIn("summarize", value)
        self.assertNotIn("name", value["attendees"][0])
        bad = {"amount": "20"}
        self.assertEqual(outcome(TASKS, bad), ("type", "/amount"))
        self.assertEqual(bad, {"amount": "20"})


class StepTest(unittest.TestCase):
    """9.5: every unit of work is charged; more than 200,000 steps is complexity. Exact counts:
    1 step per node check, per element visited and per property visited; 1 per key built plus 1
    per 64 bytes of it."""

    def test_array_elements_are_charged_twice(self):
        schema = obj(a={"type": "array", "items": {"type": "integer"}})
        self.assertEqual(outcome(schema, {"a": [1] * 99998}), "valid")
        self.assertEqual(outcome(schema, {"a": [1] * 99999}), ("complexity", ""))

    def test_unique_items_charges_one_key_per_element(self):
        schema = obj(a={"type": "array", "uniqueItems": True})
        self.assertEqual(outcome(schema, {"a": list(range(199997))}), "valid")
        self.assertEqual(outcome(schema, {"a": list(range(199998))}), ("complexity", ""))
        self.assertEqual(outcome(schema, {"a": [0] + list(range(199997))}), ("uniqueItems", "/a"))

    def test_keys_are_charged_per_64_bytes(self):
        unique = obj(a={"type": "array", "uniqueItems": True})
        self.assertEqual(outcome(unique, {"a": ["x" * 12799742]}), "valid")
        self.assertEqual(outcome(unique, {"a": ["x" * 12799805]}), "valid")
        self.assertEqual(outcome(unique, {"a": ["x" * 12799806]}), ("complexity", ""))
        listed = obj(a={"enum": ["a"]})
        self.assertEqual(outcome(listed, {"a": "x" * 12799742}), ("enum", "/a"))
        self.assertEqual(outcome(listed, {"a": "x" * 12799806}), ("complexity", ""))
        constant = obj(a={"const": "a"})
        self.assertEqual(outcome(constant, {"a": "x" * 12799806}), ("complexity", ""))

    def test_properties_and_additional_properties_are_charged(self):
        loose = {"type": "object", "additionalProperties": {}}
        value = {f"k{i}": 0 for i in range(100000)}
        self.assertEqual(outcome(loose, value), ("complexity", ""))
        value.pop("k0")
        self.assertEqual(outcome(loose, value), "valid")

    def test_the_fan_out_stops_at_the_step_limit(self):
        for leaf, value in (
            ({"type": "string"}, 1),
            ({"enum": list(range(512))}, 100000),
            ({"uniqueItems": True, "maxItems": 0}, [[i] * 4 for i in range(63)] + [[62] * 4]),
        ):
            self.assertEqual(outcome(fanout(leaf), {"query": value}), ("complexity", ""))
            self.assertEqual(outcome(fanout(leaf), {}), "valid")


def fanout_tool():
    tool = D.tool("search_emails", "Search emails.", {"query": {"type": "string"}})
    tool["inputSchema"] = dict(fanout({"type": "string"}), title="search_emailsArguments")
    return tool


def filtered_tool():
    properties = {"filters": {"type": "object", "additionalProperties": {"type": "string"}}}
    properties["limit"] = {"default": 20, "maximum": 50, "minimum": 1, "type": "integer"}
    return D.tool("search_emails", "Search emails.", properties)


class ReadSchemaTest(ScriptTestCase):
    """A real read: the arguments sent are exactly the ones given; a schema failure or the step
    limit stops before anything is sent."""

    def read_with(self, arguments, tools=None, called=False):
        steps = N.session_steps(tools)
        if called:
            steps.append(N.call_reply(N.tool_result(text="ok"), 3))
        steps.append(N.deleted())
        argv = ["read", "--tool=search_emails", "--args=" + arguments]
        return self.run_read(argv, *steps)

    def test_arguments_sent_exactly_as_given(self):
        self.activate("search_emails", keys=("query", "folder", "limit", "sent_after"))
        code, envelope, network, _ = self.read_with('{"query":"invoice"}', called=True)
        self.assertEqual(code, 0, envelope)
        call = network.bodies()[-1]
        self.assertEqual(call["method"], "tools/call")
        self.assertEqual(
            call["params"], {"arguments": {"query": "invoice"}, "name": "search_emails"}
        )
        code, envelope, network, _ = self.read_with(
            '{"limit":20.0,"folder":null,"query":"x"}', called=True
        )
        self.assertEqual(code, 0, envelope)
        body = network.requests[-2]["body"]
        self.assertIn(b'"arguments":{"folder":null,"limit":20.0,"query":"x"}', body)

    def test_a_schema_failure_sends_nothing(self):
        self.activate("search_emails", keys=("filters", "limit"), tools=[filtered_tool()])
        for arguments, keyword, at in (
            ('{"limit":51}', "maximum", "/limit"),
            ('{"limit":true}', "type", "/limit"),
            ('{"limit":1.5}', "type", "/limit"),
            ('{"filters":{"a b":1}}', "type", "/filters/*"),
            ('{"filters":{"ok":"x","next":2}}', "type", "/filters/next"),
        ):
            result = self.read_with(arguments, [filtered_tool()])
            self.assertError(result, "bad_arguments", 2)
            error = result[1]["error"]
            self.assertEqual(
                (error["option"], error["rule"], error["keyword"], error["at"]),
                ("args", "schema", keyword, at),
            )
            self.assertNotIn("tools/call", result[2].methods())
            self.assertEqual(result[2].paths()[-1], ("DELETE", "/mcp-server/"))

    def test_the_step_limit_through_a_read(self):
        self.activate("search_emails", keys=("query",), tools=[fanout_tool()])
        result = self.read_with('{"query":1}', [fanout_tool()])
        self.assertError(result, "bad_arguments", 2)
        error = result[1]["error"]
        self.assertEqual(
            (error["rule"], error["keyword"], error["at"]), ("schema", "complexity", "")
        )
        self.assertEqual(
            result[2].methods(), ["initialize", "notifications/initialized", "tools/list"]
        )
        code, envelope, network, _ = self.read_with('{"query":"x"}', [fanout_tool()], called=True)
        self.assertEqual(code, 0, envelope)
        self.assertEqual(network.bodies()[-1]["params"]["arguments"], {"query": "x"})


class OutputSchemaTest(unittest.TestCase):
    """9.7: an output schema passes the same admission; the flags valid, invalid, unsupported,
    none and missing, through READ.output_check."""

    def test_valid_invalid_and_missing(self):
        tool = READ.parse_tool(D.search_emails(), 0)
        self.assertEqual(tool.output, "supported")
        self.assertEqual(READ.output_check(tool, {"emails": [], "next_cursor": None}), "valid")
        self.assertEqual(READ.output_check(tool, {"emails": [{"id": 1}], "more": 1}), "valid")
        self.assertEqual(READ.output_check(tool, {"emails": "x"}), "invalid")
        self.assertEqual(READ.output_check(tool, {"next_cursor": 5}), "invalid")
        self.assertEqual(READ.output_check(tool, None), "missing")
        draft = READ.parse_tool(D.save_draft(), 0)
        self.assertEqual(READ.output_check(draft, {"draft_id": "d-1", "status": "x"}), "valid")
        self.assertEqual(READ.output_check(draft, {"status": "saved"}), "invalid")

    def test_none_and_unsupported(self):
        plain = READ.parse_tool(D.get_email(), 0)
        self.assertEqual((plain.output, READ.output_check(plain, {"a": 1})), ("none", "none"))
        self.assertEqual(READ.output_check(plain, None), "none")
        for output, expected in (
            (obj(id={"type": "string", "pattern": "^x"}), "schema_unsupported:pattern"),
            ({"type": "array"}, "schema_unsupported:type"),
            (with_defs(obj(), {"A": {"$ref": "#/$defs/A"}}), "schema_recursive"),
            (obj(id={"$ref": "https://evil.example/s"}), "schema_ref"),
            (obj(id={"type": "string", "title": ["Id"]}), "schema_unsupported:title"),
            (dict(obj(), description={"text": "x"}), "schema_unsupported:description"),
            (obj(id={"readOnly": "true"}), "schema_unsupported:readOnly"),
        ):
            tool = READ.parse_tool(D.get_email(outputSchema=output), 0)
            self.assertEqual(tool.output, expected)
            self.assertIsNotNone(tool.schema, "an unsupported output schema never blocks")
            self.assertEqual(tool.descriptor.reasons, [])
            self.assertEqual(READ.output_check(tool, {"id": "x"}), "unsupported")
            self.assertEqual(READ.output_check(tool, None), "unsupported")


TEXTS, FLAGS = (
    ("title", "description", "$comment", "format"),
    ("deprecated", "readOnly", "writeOnly"),
)


class AnnotationShapeTest(unittest.TestCase):
    """S4: annotations keep their own shapes, so that no text hides under one: strings for
    title, description, $comment and format, booleans for the three flags."""

    def test_text_annotations_must_be_strings(self):
        for keyword in TEXTS:
            for value in ([], ["x"], {}, {"text": "x"}, 1, 1.5, None, True):
                expected = "schema_unsupported:" + keyword
                self.assertEqual(reason(obj(a={keyword: value})), expected, (keyword, value))
                self.assertEqual(reason({"type": "object", keyword: value}), expected)
            self.assertEqual(reason(obj(a={keyword: "x", "type": "string"})), "admitted")
            self.assertEqual(reason(dict(obj(), **{keyword: ""})), "admitted")

    def test_flag_annotations_must_be_booleans(self):
        for keyword in FLAGS:
            for value in ("true", "", 1, 0, None, [], {}):
                expected = "schema_unsupported:" + keyword
                self.assertEqual(reason(obj(a={keyword: value})), expected, (keyword, value))
            for value in (True, False):
                self.assertEqual(reason(obj(a={keyword: value})), "admitted", keyword)

    def test_beside_a_ref_and_in_data_positions(self):
        defs = {"S": {"type": "string"}}
        schema = with_defs(obj(a={"$ref": "#/$defs/S", "title": 1}), defs)
        self.assertEqual(reason(schema), "schema_unsupported:title")
        for value in ([1, {"title": 2}], {"deprecated": "no"}, None, 3):
            for keyword in ("default", "examples", "const"):
                shape = {keyword: value if keyword != "examples" else [value]}
                self.assertEqual(reason(obj(a=shape)), "admitted", (keyword, value))
        self.assertEqual(reason(obj(a={"enum": [{"title": 1}, None]})), "admitted")

    def test_names_that_are_annotation_keywords_are_unaffected(self):
        names = {name: {"type": "string"} for name in TEXTS + FLAGS}
        self.assertEqual(reason(obj(**names)), "admitted")
        self.assertEqual(reason(obj(title=True, deprecated=False)), "admitted")
        self.assertEqual(outcome(obj(**names), {"title": "x", "deprecated": "y"}), "valid")
        self.assertEqual(outcome(obj(**names), {"readOnly": True}), ("type", "/readOnly"))
        self.assertEqual(
            reason(with_defs(obj(), {"title": {}, "format": {"title": "T"}})), "admitted"
        )

    def test_a_tool_with_such_an_input_schema_is_refused(self):
        raw = D.get_email()
        raw["inputSchema"]["properties"]["email_id"]["description"] = ["Email", "ID"]
        tool = READ.parse_tool(raw, 0)
        self.assertIsNone(tool.schema)
        self.assertIn("schema_unsupported:description", tool.descriptor.reasons)


# The reviewer's M17 vector: 32**3 checks per item under a not or a branch.
HEAVY_DEFS = {"L4": {"type": "string"}}
for _low, _high in (("L3", "L4"), ("L2", "L3"), ("L1", "L2")):
    HEAVY_DEFS[_low] = {"allOf": [{"$ref": "#/$defs/" + _high}] * 32}
HEAVY = {"type": "array", "items": {"$ref": "#/$defs/L1"}}


class ExhaustedBudgetTest(unittest.TestCase):
    """9.5: the step budget spent inside not, or inside an anyOf or oneOf branch, stops the
    whole validation with complexity; a probe never turns it into a match or a failure."""

    def heavy(self, schema, value):
        return outcome(with_defs(obj(x=schema), HEAVY_DEFS), {"x": value})

    def test_inside_not(self):
        self.assertEqual(self.heavy({"not": HEAVY}, ["s"]), ("not", "/x"))
        self.assertEqual(self.heavy({"not": HEAVY}, [1]), "valid")
        self.assertEqual(self.heavy({"not": HEAVY}, ["s"] * 64), ("complexity", ""))
        self.assertEqual(self.heavy({"not": {"anyOf": [HEAVY]}}, ["s"]), ("not", "/x"))
        self.assertEqual(self.heavy({"not": {"anyOf": [HEAVY]}}, ["s"] * 64), ("complexity", ""))

    def test_inside_a_branch_probe(self):
        for schema in (
            {"anyOf": [HEAVY]},
            {"oneOf": [HEAVY]},
            {"oneOf": [{"type": "string"}, HEAVY]},
            {"anyOf": [{"type": "string"}, HEAVY, {"type": "array"}]},
        ):
            self.assertEqual(self.heavy(schema, ["s"]), "valid", schema)
            self.assertEqual(self.heavy(schema, ["s"] * 64), ("complexity", ""), schema)
        self.assertEqual(self.heavy({"oneOf": [HEAVY, {"type": "array"}]}, ["s"]), ("oneOf", "/x"))


if __name__ == "__main__":
    unittest.main()
