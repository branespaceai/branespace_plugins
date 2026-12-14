"""The schema subset of the Branespace mailopoly skill: admission and validation of tool input and
output schemas, by position, never by property name, with every unit of work charged.

mailopoly_read.py loads this module by its explicit path after its self-check. It opens no file
or socket and reads no clock: the caller passes a deadline check. It is wider than Core's closed
dialect and narrower than jsonschema, and fails closed everywhere else: it may refuse what
jsonschema 4.26 accepts, never the reverse. No regular expression is ever compiled from a schema.
Standard library only, Python 3.9 or later.
"""

import json
import re
from fractions import Fraction

VERSION = "0.2.0"
DIALECTS = (
    "https://json-schema.org/draft/2020-12/schema",
    "https://json-schema.org/draft/2019-09/schema",
)
DIALECTS += ("http://json-schema.org/draft-07/schema#",)
# Keywords by role (9.2): checked, containers of named schemas, annotations, and refused.
VALIDATION = ("type", "enum", "const", "properties", "required", "additionalProperties", "items")
VALIDATION += (
    "minItems",
    "maxItems",
    "uniqueItems",
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
)
VALIDATION += (
    "exclusiveMinimum",
    "exclusiveMaximum",
    "multipleOf",
    "minProperties",
    "maxProperties",
)
VALIDATION += ("allOf", "anyOf", "oneOf", "not", "$ref")
CONTAINERS = ("properties", "$defs", "definitions")
ANNOTATIONS = ("title", "description", "default", "examples", "deprecated", "readOnly", "writeOnly")
ANNOTATIONS += ("$comment", "format")
# Annotations must have their own shapes, so that no text hides under one (S4): strings, flags.
TEXTS, FLAGS = (
    ("title", "description", "$comment", "format"),
    ("deprecated", "readOnly", "writeOnly"),
)
REFUSED = (
    "pattern",
    "patternProperties",
    "propertyNames",
    "if",
    "then",
    "else",
    "dependentSchemas",
)
REFUSED += (
    "dependentRequired",
    "dependencies",
    "contains",
    "minContains",
    "maxContains",
    "prefixItems",
)
REFUSED += ("additionalItems", "unevaluatedItems", "unevaluatedProperties", "contentEncoding")
REFUSED += ("contentMediaType", "contentSchema", "$id", "$anchor", "$dynamicRef", "$dynamicAnchor")
REFUSED += ("$recursiveRef", "$recursiveAnchor", "$vocabulary", "discriminator", "nullable")
TYPES = ("object", "array", "string", "integer", "number", "boolean", "null")
COUNTS = ("minItems", "maxItems", "minLength", "maxLength", "minProperties", "maxProperties")
BOUNDS = ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum")
BRANCHES = ("allOf", "anyOf", "oneOf")
MAX_BYTES, MAX_DEPTH, MAX_NODES, MAX_DEFS, MAX_PROPERTIES = 65536, 24, 2048, 128, 256
MAX_ENUM, MAX_REQUIRED, MAX_BRANCHES, MAX_CHAIN, MAX_COUNT = 512, 256, 32, 16, 2**31 - 1
MAX_STEPS, CHECK_EVERY, MAX_POINTER = 200000, 1024, 200
_REF = re.compile("#/([$]defs|definitions)/([A-Za-z0-9_.-]{1,128})")
_KEYWORD, _PART = re.compile("[A-Za-z$_]{1,32}"), re.compile("[A-Za-z0-9_.-]{1,64}")


class Unsupported(ValueError):
    """A schema outside the subset: schema_unsupported (with the keyword when it has a plain
    shape), schema_too_large, schema_too_deep, schema_recursive or schema_ref."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


class Invalid(ValueError):
    """The first failure of a value: a validation keyword, type or complexity, and the JSON
    pointer of the value."""

    def __init__(self, keyword, at):
        super().__init__(keyword)
        self.keyword, self.at = keyword, at


class _TooComplex(Exception):
    """More than 200,000 steps; never caught by an anyOf, oneOf or not branch."""


def _unsupported(keyword):
    shown = ":" + keyword if isinstance(keyword, str) and _KEYWORD.fullmatch(keyword) else ""
    return Unsupported("schema_unsupported" + shown)


def canonical_key(value):
    """JSON equality as a key: an integral float as its integer, bools apart from numbers."""
    if value is True or value is False or value is None:
        return json.dumps(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=True)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    if isinstance(value, list):
        return "[" + ",".join(canonical_key(item) for item in value) + "]"
    keys = sorted(value)
    return (
        "{"
        + ",".join(json.dumps(k, ensure_ascii=True) + ":" + canonical_key(value[k]) for k in keys)
        + "}"
    )


class Admitted:
    """An admitted schema: its root, its named definitions, and the keys of its enum and const
    values, built once per command."""

    def __init__(self, root, definitions, keys):
        self.root, self.definitions, self.keys = root, definitions, keys


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _schema(value):
    return isinstance(value, (bool, dict))


def _shape(keyword, value):
    """Whether a supported keyword's value has the subset's shape (9.2)."""
    if keyword == "type":
        names = value if isinstance(value, list) else [value]
        return (
            bool(names)
            and len(set(map(str, names))) == len(names)
            and all(n in TYPES for n in names)
        )
    if keyword in COUNTS:
        return type(value) is int and 0 <= value <= MAX_COUNT
    if keyword in BOUNDS:
        return _number(value)
    if keyword == "multipleOf":
        return _number(value) and value > 0
    if keyword == "uniqueItems":
        return isinstance(value, bool)
    if keyword in ("items", "additionalProperties", "not"):
        return _schema(value)
    if keyword == "enum":
        return isinstance(value, list)
    if keyword == "required":
        return (
            isinstance(value, list)
            and all(isinstance(n, str) for n in value)
            and len(set(value)) == len(value)
        )
    if keyword in ("properties", "$defs", "definitions"):
        return isinstance(value, dict) and all(_schema(item) for item in value.values())
    if keyword in BRANCHES:
        return isinstance(value, list) and len(value) >= 1 and all(_schema(item) for item in value)
    return True


def _too_large(keyword, value):
    limits = {
        "properties": MAX_PROPERTIES,
        "$defs": MAX_DEFS,
        "definitions": MAX_DEFS,
        "enum": MAX_ENUM,
    }
    limits.update(required=MAX_REQUIRED, allOf=MAX_BRANCHES, anyOf=MAX_BRANCHES, oneOf=MAX_BRANCHES)
    return keyword in limits and len(value) > limits[keyword]


def admit(schema):
    """The admitted schema, or Unsupported with the reason (9.1). The root must be an object
    schema; keywords are read by position only."""
    try:
        return _admit(schema)
    except RecursionError:
        raise Unsupported("schema_too_deep") from None


def _admit(schema):
    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise _unsupported("type")
    try:
        text = json.dumps(
            schema, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
    except (ValueError, TypeError, RecursionError):
        raise Unsupported("schema_too_large") from None
    if len(text) > MAX_BYTES:
        raise Unsupported("schema_too_large")
    definitions, keys, edges, nodes = {}, {}, {}, 0
    for container in ("$defs", "definitions"):
        if isinstance(schema.get(container), dict):
            for name, inner in schema[container].items():
                definitions["#/" + container + "/" + name] = inner
    stack = [(schema, 1, None)]
    while stack:
        node, depth, owner = stack.pop()
        nodes += 1
        if nodes > MAX_NODES:
            raise Unsupported("schema_too_large")
        if depth > MAX_DEPTH:
            raise Unsupported("schema_too_deep")
        if isinstance(node, bool):
            continue
        if "$ref" in node and any(k not in ANNOTATIONS + ("$ref",) for k in node):
            raise Unsupported("schema_ref")
        for keyword, value in node.items():
            if keyword == "$schema":
                if node is not schema or value not in DIALECTS:
                    raise _unsupported(keyword)
            elif keyword == "$ref":
                if (
                    not isinstance(value, str)
                    or _REF.fullmatch(value) is None
                    or value not in definitions
                ):
                    raise Unsupported("schema_ref")
                edges.setdefault(owner, set()).add(value)
            elif keyword in ANNOTATIONS:
                if (keyword in TEXTS and not isinstance(value, str)) or (
                    keyword in FLAGS and not isinstance(value, bool)
                ):
                    raise _unsupported(keyword)
                continue
            elif keyword not in VALIDATION + CONTAINERS or not _shape(keyword, value):
                raise _unsupported(keyword)
            elif _too_large(keyword, value):
                raise Unsupported("schema_too_large")
            if keyword == "enum":
                keys[id(node)] = frozenset(canonical_key(member) for member in value)
            elif keyword == "const":
                keys[("const", id(node))] = canonical_key(value)
            elif keyword in ("properties", "$defs", "definitions"):
                for name, inner in value.items():
                    child = (
                        ("#/" + keyword + "/" + name)
                        if node is schema and keyword != "properties"
                        else owner
                    )
                    stack.append((inner, depth + 1, child))
            elif keyword in BRANCHES:
                stack.extend((inner, depth + 1, owner) for inner in value)
            elif keyword in ("items", "additionalProperties", "not") and isinstance(value, dict):
                stack.append((value, depth + 1, owner))
    _chains(edges, definitions)
    return Admitted(schema, definitions, keys)


def _chains(edges, definitions):
    """No cycle in the $defs reference graph (schema_recursive) and no chain of more than 16
    references (schema_too_deep)."""
    longest, state = {}, {}

    def depth(name):
        if state.get(name) == "open":
            raise Unsupported("schema_recursive")
        if name in longest:
            return longest[name]
        state[name] = "open"
        longest[name] = 1 + max([depth(target) for target in edges.get(name, ())] or [0])
        state[name] = "done"
        return longest[name]

    for targets in edges.values():
        for target in targets:
            if depth(target) > MAX_CHAIN:
                raise Unsupported("schema_too_deep")
    for name in definitions:
        depth(name)


def _is(value, name):
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return name == "number" or isinstance(value, int) or value.is_integer()


def multiple(value, divisor):
    """multipleOf exactly as jsonschema 4.26: a float divisor by float division, with exact
    fractions only when the quotient overflows; an integer divisor by Python's %."""
    if isinstance(divisor, float):
        quotient = value / divisor
        try:
            return int(quotient) == quotient
        except OverflowError:
            return (Fraction(value) / Fraction(divisor)).denominator == 1
    return not value % divisor


def _pointer(at):
    parts = (str(p) if isinstance(p, int) or _PART.fullmatch(p) else "*" for p in at)
    return "".join("/" + part for part in parts)[:MAX_POINTER]


class _Validator:
    def __init__(self, admitted, check):
        self.admitted, self.check, self.steps = admitted, check, 0

    def charge(self, count=1):
        before, self.steps = self.steps, self.steps + count
        if self.steps > MAX_STEPS:
            raise _TooComplex()
        if self.check is not None and before // CHECK_EVERY != self.steps // CHECK_EVERY:
            self.check()

    def key(self, value):
        text = canonical_key(value)
        self.charge(1 + len(text) // 64)
        return text

    def sub(self, schema, value, at, keyword):
        if schema is False:
            raise Invalid(keyword, at)
        if schema is not True:
            self.node(schema, value, at)

    def probe(self, schema, value, at):
        try:
            self.sub(schema, value, at, "not")
        except Invalid:
            return False
        return True

    def node(self, schema, value, at):
        self.charge()
        keys = self.admitted.keys
        for keyword, rule in schema.items():
            if keyword == "type":
                names = rule if isinstance(rule, list) else [rule]
                if not any(_is(value, name) for name in names):
                    raise Invalid("type", at)
            elif keyword == "enum" and self.key(value) not in keys[id(schema)]:
                raise Invalid("enum", at)
            elif keyword == "const" and self.key(value) != keys[("const", id(schema))]:
                raise Invalid("const", at)
            elif keyword == "$ref":
                self.sub(self.admitted.definitions[rule], value, at, "$ref")
            elif keyword in BRANCHES or keyword == "not":
                self.branches(keyword, rule, value, at)
            elif isinstance(value, dict):
                self.object(keyword, rule, schema, value, at)
            elif isinstance(value, list):
                self.array(keyword, rule, value, at)
            elif isinstance(value, str):
                if (keyword == "minLength" and len(value) < rule) or (
                    keyword == "maxLength" and len(value) > rule
                ):
                    raise Invalid(keyword, at)
            elif _number(value) and not self.number(keyword, rule, value):
                raise Invalid(keyword, at)

    def branches(self, keyword, rule, value, at):
        if keyword == "not":
            if self.probe(rule, value, at):
                raise Invalid("not", at)
            return
        if keyword == "allOf":
            for branch in rule:
                self.charge()
                self.sub(branch, value, at, "allOf")
            return
        matched = 0
        for branch in rule:
            self.charge()
            matched += self.probe(branch, value, at)
            if keyword == "anyOf" and matched:
                return
        if matched != 1 or keyword == "anyOf":
            raise Invalid(keyword, at)

    def object(self, keyword, rule, schema, value, at):
        if keyword == "properties":
            for name, inner in rule.items():
                if name in value:
                    self.charge()
                    self.sub(inner, value[name], at + (name,), "properties")
        elif keyword == "required":
            for name in rule:
                self.charge()
                if name not in value:
                    raise Invalid("required", at)
        elif keyword == "additionalProperties":
            declared = (
                schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
            )
            for name in sorted(value):
                if name not in declared:
                    self.charge()
                    self.sub(rule, value[name], at + (name,), "additionalProperties")
        elif (keyword == "minProperties" and len(value) < rule) or (
            keyword == "maxProperties" and len(value) > rule
        ):
            raise Invalid(keyword, at)

    def array(self, keyword, rule, value, at):
        if keyword == "items":
            for index, item in enumerate(value):
                self.charge()
                self.sub(rule, item, at + (index,), "items")
        elif (keyword == "minItems" and len(value) < rule) or (
            keyword == "maxItems" and len(value) > rule
        ):
            raise Invalid(keyword, at)
        elif keyword == "uniqueItems" and rule is True:
            seen = set()
            for item in value:
                key = self.key(item)
                if key in seen:
                    raise Invalid("uniqueItems", at)
                seen.add(key)

    def number(self, keyword, rule, value):
        if keyword == "minimum":
            return value >= rule
        if keyword == "maximum":
            return value <= rule
        if keyword == "exclusiveMinimum":
            return value > rule
        if keyword == "exclusiveMaximum":
            return value < rule
        return keyword != "multipleOf" or multiple(value, rule)


def validate(admitted, value, check=None):
    """None when the value is valid; Invalid with the keyword and the pointer of the first
    failure in a depth-first, document-order walk. More than 200,000 steps is complexity; check
    is called every 1,024 steps and may raise at the command's deadline."""
    try:
        _Validator(admitted, check).node(admitted.root, value, ())
    except Invalid as invalid:
        raise Invalid(invalid.keyword, _pointer(invalid.at)) from None
    except (_TooComplex, RecursionError):
        raise Invalid("complexity", "") from None
