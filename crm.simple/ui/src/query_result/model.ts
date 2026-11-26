import { object } from "../contextual/bridge";
import { recordTypes } from "../workspace/config";
export const viewTypeId = "crm.simple.query_result.contextual.v1";
export type Cell = string | number | boolean | null;
export interface QueryRow { record_id: string; revision: number; values: Record<string, Cell>; record_label?: string }
export interface QueryResult {
  schema_version: 1; record_type_id: string; columns: string[]; omitted_columns: string[]; rows: QueryRow[];
  source_corpus_revision: number; scanned: number; matched_in_window: number; selected_count: number;
  scan_complete: boolean; has_more: boolean; truncated: boolean;
}
export function recordLabels(recordTypeId: string) {
  const type = recordTypes.find(item => item.id === recordTypeId);
  if (type) return type;
  if (recordTypeId === "crm.query_report.v2") return { singular: "query report", plural: "Query reports" };
  return { singular: "record", plural: "Records" };
}
export function hasPartialResults(data: QueryResult): boolean {
  return !data.scan_complete || data.has_more || data.truncated || data.rows.length < data.matched_in_window;
}
const referenceNames = new Map([
  ["account_id", "name"], ["primary_account_id", "name"], ["opportunity_id", "name"],
  ["contact_id", "full_name"], ["primary_contact_id", "full_name"],
]);
function referenceNameColumn(field: string): string | undefined {
  const name = referenceNames.get(field.slice(field.lastIndexOf(".") + 1));
  return name && `${field}.${name}`;
}
function capturedName(row: QueryRow, column: string): string | undefined {
  const name = row.values[column];
  return typeof name === "string" && name.trim() ? name : undefined;
}
export function visibleColumns(columns: readonly string[]): string[] {
  const joinedNames = new Set(columns.map(referenceNameColumn));
  return columns.filter(field => !joinedNames.has(field));
}
export function displayValue(row: QueryRow, field: string): Cell {
  const cell = row.values[field] ?? null;
  const nameColumn = referenceNameColumn(field);
  if (cell === null || !nameColumn) return cell;
  return capturedName(row, nameColumn) ?? "Name unavailable";
}
export function initialGroup(data: QueryResult, columns: readonly string[]): string {
  const named = columns.filter(field => {
    const joined = referenceNameColumn(field);
    return !joined || data.rows.some(row => capturedName(row, joined));
  });
  return ["lifecycle_stage", "billing_city", "city", "industry", "status", "account_id", "account_id.name", "stage"]
    .find(field => named.includes(field)) ?? named[0] ?? columns[0] ?? "";
}
export function tableColumns(columns: string[]): string[] {
  const name = ["full_name", "name", "relationship_name", "subject", "title"].find(field => columns.includes(field));
  return name && name !== columns[0] ? [name, ...columns.filter(field => field !== name)] : columns;
}
export const label = (value: string) => (referenceNameColumn(value) ? value.slice(0, -3) : value)
  .replaceAll("_id.", " ").replaceAll("_", " ")
  .replaceAll(".", " · ").replace(/^./, char => char.toUpperCase());
export const display = (value: Cell | undefined) => value === null || value === undefined ? "Not set" : String(value);
const integer = (value: unknown, max: number) => Number.isSafeInteger(value) && Number(value) >= 0 && Number(value) <= max;
const identity = (value: unknown) => typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value);
export function readQueryResult(value: unknown): QueryResult {
  if (!object(value) || value.schema_version !== 1 || !object(value.subject) || value.subject.kind !== "tool_result" || !object(value.data)) throw new Error("Invalid query snapshot.");
  const data = value.data;
  const fields = ["schema_version", "record_type_id", "columns", "omitted_columns", "rows", "source_corpus_revision", "scanned", "matched_in_window", "selected_count", "scan_complete", "has_more", "truncated"];
  if (Object.keys(data).sort().join() !== fields.sort().join() || data.schema_version !== 1 || typeof data.record_type_id !== "string" || !data.record_type_id.startsWith("crm.") ||
      !Array.isArray(data.columns) || data.columns.length > 12 || data.columns.some(field => typeof field !== "string" || field.length > 255) || new Set(data.columns).size !== data.columns.length ||
      !Array.isArray(data.omitted_columns) || data.omitted_columns.length > 64 || data.omitted_columns.some(field => typeof field !== "string" || field.length > 255) ||
      !Array.isArray(data.rows) || data.rows.length > 50 || !integer(data.source_corpus_revision, Number.MAX_SAFE_INTEGER) || !integer(data.scanned, 50) ||
      !integer(data.matched_in_window, Number(data.scanned)) || !integer(data.selected_count, Number(data.matched_in_window)) || data.rows.length > Number(data.selected_count) ||
      typeof data.scan_complete !== "boolean" || typeof data.has_more !== "boolean" || typeof data.truncated !== "boolean" || data.truncated !== (data.rows.length !== data.selected_count) ||
      new TextEncoder().encode(JSON.stringify(data)).length > 24 * 1024) throw new Error("The query snapshot has invalid coverage or columns.");
  const ids = new Set<string>();
  for (const row of data.rows) {
    if (!object(row) || Object.keys(row).sort().join() !== ("record_label" in row ? "record_id,record_label,revision,values" : "record_id,revision,values") ||
        ("record_label" in row && !(typeof row.record_label === "string" && row.record_label.length > 0 && Array.from(row.record_label).length <= 256)) ||
        !identity(row.record_id) || ids.has(String(row.record_id)) || !integer(row.revision, Number.MAX_SAFE_INTEGER) || Number(row.revision) < 1 ||
        !object(row.values) || Object.keys(row.values).sort().join() !== [...data.columns].sort().join() ||
        Object.values(row.values).some(cell => cell !== null && typeof cell !== "boolean" && !(typeof cell === "number" && Number.isSafeInteger(cell)) && !(typeof cell === "string" && Array.from(cell).length <= 256))) throw new Error("The query snapshot has invalid rows.");
    ids.add(String(row.record_id));
  }
  const result = JSON.parse(JSON.stringify(data)) as QueryResult;
  const field = recordNameField(result.record_type_id);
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
export function recordNameField(type: string): string | undefined {
  switch (type) {
    case "crm.contact.v2": return "full_name";
    case "crm.account.v1":
    case "crm.opportunity.v1": return "name";
    case "crm.contact_account_relationship.v1": return "relationship_name";
    case "crm.activity.v1": return "subject";
    case "crm.query_report.v2": return "title";
  }
}
function categoryId(row: QueryRow, field: string): string {
  const cell = row.values[field] ?? null;
  const joined = referenceNameColumn(field);
  if (cell !== null && joined && !capturedName(row, joined)) return "unavailable";
  return JSON.stringify(cell);
}
export function groupCounts(rows: readonly QueryRow[], field: string) {
  const groups = new Map<string, { id: string; label: string; value: number }>();
  for (const row of rows) {
    const id = categoryId(row, field);
    const entry = groups.get(id) ?? { id, label: display(displayValue(row, field)), value: 0 };
    entry.value++; groups.set(id, entry);
  }
  return [...groups.values()].sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
}
export function filterRows(rows: readonly QueryRow[], search: string, field: string, category: string | undefined, sort: string, descending: boolean) {
  const folded = (value: string) => value.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();
  const query = folded(search.trim());
  return rows.filter(row => (!query || Object.keys(row.values).some(key => folded(display(displayValue(row, key))).includes(query))) &&
    (category === undefined || categoryId(row, field) === category)).sort((a, b) => {
      const left = displayValue(a, sort), right = displayValue(b, sort);
      const delta = typeof left === "number" && typeof right === "number" ? left - right : display(left).localeCompare(display(right), undefined, { numeric: true });
      return (descending ? -delta : delta) || a.record_id.localeCompare(b.record_id);
    });
}
