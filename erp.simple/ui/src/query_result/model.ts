import { object } from "../contextual/bridge";
import { recordTypes } from "../workspace/config";
export const viewTypeId = "erp.simple.query_result.contextual.v1";
export type Cell = string | number | boolean | null;
export interface QueryRow { record_id: string; revision: number; values: Record<string, Cell>; record_label?: string }
export interface QueryResult {
  schema_version: 1; record_type_id: string; columns: string[]; omitted_columns: string[]; rows: QueryRow[];
  source_corpus_revision: number; scanned: number; matched_in_window: number; selected_count: number;
  scan_complete: boolean; has_more: boolean; truncated: boolean;
}
const nameFields: Record<string, string> = {
  "erp.business_partner.v1": "name", "erp.item.v1": "name", "erp.warehouse.v1": "name",
  "erp.stock_position.v1": "position_name", "erp.order.v1": "order_number", "erp.order_line.v1": "description",
  "erp.invoice.v1": "invoice_number", "erp.payment.v1": "payment_reference",
};
export function recordLabels(type: string) {
  return recordTypes.find(item => item.id === type)!;
}
export function fields(data: QueryResult) {
  const name = nameFields[data.record_type_id];
  const shown = data.columns;
  return shown.includes(name) ? [name, ...shown.filter(key => key !== name)] : shown;
}
export const label = (key: string) => key === "sku" ? "SKU" : key.replaceAll("_id.", " ").replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
export const display = (cell: Cell) => cell == null || cell === "" ? "Not set" : String(cell);
const integer = (value: unknown, max: number) => Number.isSafeInteger(value) && Number(value) >= 0 && Number(value) <= max;
const identity = (value: unknown) => typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value);
export function readQueryResult(value: unknown): QueryResult {
  if (!object(value) || value.schema_version !== 1 || !object(value.subject) || value.subject.kind !== "tool_result" || !object(value.data)) throw new Error("Invalid query snapshot.");
  const data = value.data;
  const fields = ["schema_version", "record_type_id", "columns", "omitted_columns", "rows", "source_corpus_revision", "scanned", "matched_in_window", "selected_count", "scan_complete", "has_more", "truncated"];
  if (Object.keys(data).length !== fields.length || !fields.every(key => Object.hasOwn(data, key)) || data.schema_version !== 1 || typeof data.record_type_id !== "string" || !recordTypes.some(type => type.id === data.record_type_id) ||
      !Array.isArray(data.columns) || data.columns.length > 12 || data.columns.some(field => typeof field !== "string" || !field || field.length > 255) || new Set(data.columns).size !== data.columns.length ||
      !Array.isArray(data.omitted_columns) || data.omitted_columns.length > 64 || data.omitted_columns.some(field => typeof field !== "string" || !field || field.length > 255) ||
      !Array.isArray(data.rows) || data.rows.length > 50 || !integer(data.source_corpus_revision, Number.MAX_SAFE_INTEGER) || !integer(data.scanned, 50) ||
      !integer(data.matched_in_window, Number(data.scanned)) || !integer(data.selected_count, Number(data.matched_in_window)) || data.rows.length > Number(data.selected_count) ||
      typeof data.scan_complete !== "boolean" || typeof data.has_more !== "boolean" || typeof data.truncated !== "boolean" || data.truncated !== (data.rows.length !== data.selected_count) ||
      new TextEncoder().encode(JSON.stringify(data)).length > 24 * 1024) throw new Error("The query snapshot has invalid coverage or columns.");
  const ids = new Set<string>();
  for (const row of data.rows) {
    if (!object(row) || Object.keys(row).sort().join() !== ("record_label" in row ? "record_id,record_label,revision,values" : "record_id,revision,values") ||
        ("record_label" in row && !(typeof row.record_label === "string" && row.record_label.length > 0 && Array.from(row.record_label).length <= 256)) ||
        !identity(row.record_id) || ids.has(String(row.record_id)) || !integer(row.revision, Number.MAX_SAFE_INTEGER) || Number(row.revision) < 1 ||
        !object(row.values) || Object.keys(row.values).length !== data.columns.length || data.columns.some(key => !Object.hasOwn(row.values as object, key)) ||
        Object.values(row.values).some(cell => cell !== null && typeof cell !== "boolean" && !(typeof cell === "number" && Number.isSafeInteger(cell)) && !(typeof cell === "string" && Array.from(cell).length <= 256))) throw new Error("The query snapshot has invalid rows.");
    ids.add(String(row.record_id));
  }
  const result = JSON.parse(JSON.stringify(data)) as QueryResult;
  const field = nameFields[result.record_type_id];
  if (!field || result.columns.includes(field)) return result;
  const historical = value.record_labels;
  const valid = Array.isArray(historical) && historical.length === result.rows.length &&
    historical.every(name => name === null || (typeof name === "string" && name.length > 0 && Array.from(name).length <= 256));
  const names = result.rows.map((row, index) => row.record_label ?? (valid ? historical[index] : null));
  if (names.some(name => name !== null)) {
    result.columns.push(field);
    result.rows.forEach((row, index) => { row.values[field] = names[index]; });
  }
  return result;
}
