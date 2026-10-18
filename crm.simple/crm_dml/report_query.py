"""Typed, ordered query facts for saved reports; never SQL or a serialized query."""

from __future__ import annotations

import math

from .language import COMPARISONS, plain, reject

MAX_TERMS = 256
MAX_INTEGER = 2**53 - 1


def object_schema(properties, required=None):
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": list(properties) if required is None else required,
    }


def query_schema():
    literal = object_schema(
        {
            "kind": {"type": "string", "enum": ["null", "string", "boolean", "integer", "float"]},
            "string_value": {"type": "string", "maxLength": 4096},
            "boolean_value": {"type": "boolean"},
            "integer_value": {"type": "integer", "minimum": -MAX_INTEGER, "maximum": MAX_INTEGER},
            "float_negative": {"type": "boolean"},
            "float_coefficient": {"type": "integer", "minimum": 0, "maximum": 2**53 - 1},
            "float_exponent": {"type": "integer", "minimum": -1126, "maximum": 971},
        },
        ["kind"],
    )
    term = object_schema(
        {
            "kind": {"type": "string", "enum": ["predicate", "and", "or", "not"]},
            "operand_count": {"type": "integer", "minimum": 1, "maximum": 16},
            "field": {"type": "string", "minLength": 1, "maxLength": 255},
            "operator": {"type": "string", "enum": list(COMPARISONS)},
            "text_mode": {"type": "string", "enum": ["exact", "folded"]},
            "values": {"type": "array", "maxItems": 64, "items": literal},
        },
        ["kind"],
    )
    return object_schema(
        {
            "conditions": {"type": "array", "maxItems": MAX_TERMS, "items": term},
            "order_by": {
                "type": "array",
                "maxItems": 4,
                "items": object_schema(
                    {
                        "field": {"type": "string", "minLength": 1, "maxLength": 255},
                        "direction": {"type": "string", "enum": ["asc", "desc"]},
                    }
                ),
            },
        }
    )


def literal(value):
    if value is None:
        return {"kind": "null"}
    if type(value) is bool:
        return {"kind": "boolean", "boolean_value": value}
    if type(value) is int and -MAX_INTEGER <= value <= MAX_INTEGER:
        return {"kind": "integer", "integer_value": value}
    if type(value) is str and len(value) <= 4096:
        return {"kind": "string", "string_value": value}
    if type(value) is float and math.isfinite(value):
        coefficient, exponent = math.frexp(abs(value))
        return {
            "kind": "float",
            "float_negative": math.copysign(1.0, value) < 0,
            "float_coefficient": int(coefficient * 2**53),
            "float_exponent": exponent - 53,
        }
    reject("unsupported_report_literal")


def snapshot(selection):
    """Capture a validated selection as postfix conditions and ordered sort keys.

    Array order supplies the expression structure, so there are no unbound parent
    identifiers. A boolean row consumes operand_count preceding results. Leaves
    carry typed scalar operands; membership preserves their order and repetition.
    Field selection, source type and result limit live once in the report root.
    """
    terms = []

    def visit(condition):
        if set(condition) in ({"and"}, {"or"}, {"not"}):
            kind = next(iter(condition))
            children = [condition[kind]] if kind == "not" else condition[kind]
            for child in children:
                visit(child)
            terms.append({"kind": kind, "operand_count": len(children)})
        else:
            values = condition["value"] if condition["op"] == "in" else [condition["value"]]
            terms.append(
                {
                    "kind": "predicate",
                    "field": condition["field"],
                    "operator": condition["op"],
                    "text_mode": condition.get("text", "exact"),
                    "values": [literal(value) for value in values],
                }
            )
        if len(terms) > MAX_TERMS:
            reject("report_query_too_large")

    if "where" in selection:
        visit(selection["where"])
    return {"conditions": terms, "order_by": plain(selection.get("order_by", []))}
