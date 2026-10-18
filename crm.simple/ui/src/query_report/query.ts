import { object } from "../contextual/bridge";

export interface QuerySnapshot { conditions: unknown[]; order_by: unknown[] }
const keys = (value: object, fields: string[]) => Object.keys(value).length === fields.length && fields.every(field => Object.hasOwn(value, field));
const integer = (value: unknown, min: number, max: number): value is number => typeof value === "number" && Number.isSafeInteger(value) && value >= min && value <= max;
const text = (value: unknown, max: number, min = 0): value is string => typeof value === "string" && Array.from(value).length >= min && Array.from(value).length <= max && !/[\uD800-\uDFFF]/u.test(value);
const operators = ["eq", "ne", "lt", "le", "gt", "ge", "in", "contains", "starts_with", "is_null"];

function literal(value: unknown): boolean {
  if (!object(value)) return false;
  switch (value.kind) {
    case "null": return keys(value, ["kind"]);
    case "string": return keys(value, ["kind", "string_value"]) && text(value.string_value, 4096);
    case "boolean": return keys(value, ["kind", "boolean_value"]) && typeof value.boolean_value === "boolean";
    case "integer": return keys(value, ["kind", "integer_value"]) && integer(value.integer_value, -Number.MAX_SAFE_INTEGER, Number.MAX_SAFE_INTEGER);
    case "float": return keys(value, ["kind", "float_negative", "float_coefficient", "float_exponent"]) &&
      typeof value.float_negative === "boolean" && integer(value.float_coefficient, 0, Number.MAX_SAFE_INTEGER) && integer(value.float_exponent, -1126, 971);
    default: return false;
  }
}

export function validQuery(value: unknown): value is QuerySnapshot {
  if (!object(value) || !keys(value, ["conditions", "order_by"]) || !Array.isArray(value.conditions) || value.conditions.length > 256 || !Array.isArray(value.order_by) || value.order_by.length > 4) return false;
  let depth = 0;
  for (const term of value.conditions) {
    if (!object(term)) return false;
    if (term.kind === "predicate") {
      if (!keys(term, ["kind", "field", "operator", "text_mode", "values"]) || !text(term.field, 255, 1) ||
          typeof term.operator !== "string" || !operators.includes(term.operator) || typeof term.text_mode !== "string" || !["exact", "folded"].includes(term.text_mode) ||
          !Array.isArray(term.values) || term.values.length > 64 || !term.values.every(literal) ||
          (term.operator !== "in" && term.values.length !== 1) ||
          (term.operator === "is_null" && term.values[0]?.kind !== "boolean")) return false;
      depth++;
    } else {
      if (!keys(term, ["kind", "operand_count"]) || typeof term.kind !== "string" || !["and", "or", "not"].includes(term.kind) ||
          !integer(term.operand_count, 1, 16) || term.operand_count > depth || (term.kind === "not" && term.operand_count !== 1)) return false;
      depth += 1 - term.operand_count;
    }
  }
  if (depth !== (value.conditions.length ? 1 : 0)) return false;
  return value.order_by.every(item => object(item) && keys(item, ["field", "direction"]) && text(item.field, 255, 1) && (item.direction === "asc" || item.direction === "desc"));
}
