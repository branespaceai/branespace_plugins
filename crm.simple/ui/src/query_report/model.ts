import type { PieDatum } from "@brane-uikit";
import { validQuery, type QuerySnapshot } from "./query";
import { object } from "../contextual/bridge";
export const viewTypeId = "crm.simple.query_report.contextual.v1";
const pluginId = "ai.branespace.crm.simple", recordTypeId = "crm.query_report.v2";
export const stages = ["lead", "qualified", "customer", "other"] as const;
export type Stage = typeof stages[number];
export interface ReportRow {
  record_id: string; revision: number; full_name: string; lifecycle_stage: Stage;
  job_title?: string;
}
export interface ReportDocument {
  schema_version: 2; title: string; query_description: string; source_record_type: "crm.contact.v2";
  query: QuerySnapshot; row_projection: "crm.contact.summary.v1"; source_corpus_revision: number; scanned: number; matched_in_window: number;
  returned_count: number; offset: 0; limit: number; order_scope: "scanned_window";
  selected_fields: ["full_name", "lifecycle_stage", "job_title"]; scan_complete: boolean; has_more: boolean;
  complete: boolean; rows: ReportRow[]; semantic_summary: string;
}
export interface Report { recordId: string; revision: number; createdAt: string; document: ReportDocument }
export type SortKey = "full_name" | "lifecycle_stage" | "job_title";
export const caption = (value: string): string => value.replaceAll("_", " ").replace(/^./, char => char.toUpperCase());
const keys = (value: object, required: readonly string[], optional: readonly string[] = []) =>
  required.every(key => Object.hasOwn(value, key)) && Object.keys(value).every(key => required.includes(key) || optional.includes(key));
const text = (value: unknown, max: number, min = 0): value is string => typeof value === "string" && Array.from(value).length >= min && Array.from(value).length <= max && !/[\uD800-\uDFFF]/u.test(value);
const integer = (value: unknown, min = 0, max = Number.MAX_SAFE_INTEGER): value is number => Number.isSafeInteger(value) && Number(value) >= min && Number(value) <= max;
const identity = (value: unknown): value is string => typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value);
const digest = (value: unknown): value is string => typeof value === "string" && /^sha256:[0-9a-f]{64}$/.test(value);
const timestamp = (value: unknown): value is string => typeof value === "string" && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value) && Number.isFinite(Date.parse(value));
const documentFields = ["schema_version", "title", "query_description", "source_record_type", "query", "row_projection", "source_corpus_revision", "scanned", "matched_in_window", "returned_count", "offset", "limit", "order_scope", "selected_fields", "scan_complete", "has_more", "complete", "rows", "semantic_summary"];
export function readReport(value: unknown): Report {
  if (!object(value) || value.schema_version !== 1 || !object(value.subject) || !object(value.record) || value.record.schema_version !== 1 ||
      !object(value.record.record) || !object(value.record.document)) throw new Error("Invalid report context.");
  const subject = value.subject, record = value.record.record;
  if (subject.kind !== "domain_record" || subject.declaring_plugin_id !== pluginId || subject.record_type_id !== recordTypeId ||
      !identity(subject.record_id) || !integer(subject.observed_revision, 1) || !digest(subject.declaration_digest) ||
      record.declaring_plugin_id !== pluginId || record.record_type_id !== recordTypeId || record.record_id !== subject.record_id ||
      record.declaration_digest !== subject.declaration_digest || record.lifecycle_state !== "active" || !integer(record.revision, 1) || !timestamp(record.created_at)) {
    throw new Error("This report is no longer available for this view.");
  }
  const doc = value.record.document;
  if (!keys(doc, documentFields) || doc.schema_version !== 2 || doc.source_record_type !== "crm.contact.v2" ||
      !text(doc.title, 160, 1) || !text(doc.query_description, 512, 1) || !validQuery(doc.query) || doc.row_projection !== "crm.contact.summary.v1" || !text(doc.semantic_summary, 1800, 1) ||
      !integer(doc.source_corpus_revision) || !integer(doc.scanned, 0, 50) || !integer(doc.matched_in_window, 0, Number(doc.scanned)) ||
      !integer(doc.returned_count, 0, Number(doc.matched_in_window)) || !integer(doc.limit, 1, 50) || Number(doc.returned_count) > Number(doc.limit) ||
      doc.offset !== 0 || doc.order_scope !== "scanned_window" || !Array.isArray(doc.selected_fields) ||
      JSON.stringify(doc.selected_fields) !== '["full_name","lifecycle_stage","job_title"]' ||
      typeof doc.scan_complete !== "boolean" || typeof doc.has_more !== "boolean" || typeof doc.complete !== "boolean" ||
      !Array.isArray(doc.rows) || doc.rows.length > 50 || doc.rows.length !== doc.returned_count ||
      doc.complete !== (doc.scan_complete && !doc.has_more && doc.returned_count === doc.matched_in_window) ||
      (!doc.has_more && (!doc.scan_complete || doc.returned_count !== doc.matched_in_window)) ||
      new TextEncoder().encode(doc.semantic_summary as string).length > 1800 || new TextEncoder().encode(JSON.stringify(doc)).length > 24 * 1024) {
    throw new Error("The saved report has invalid snapshot data.");
  }
  const ids = new Set<string>();
  for (const row of doc.rows) {
    if (!object(row) || !keys(row, ["record_id", "revision", "full_name", "lifecycle_stage"], ["job_title"]) ||
        !identity(row.record_id) || ids.has(row.record_id) || !integer(row.revision, 1) || !text(row.full_name, 160, 1) ||
        typeof row.lifecycle_stage !== "string" || !stages.includes(row.lifecycle_stage as Stage) ||
        (Object.hasOwn(row, "job_title") && !text(row.job_title, 160))) throw new Error("The saved report has invalid contact rows.");
    ids.add(row.record_id);
  }
  return { recordId: record.record_id as string, revision: record.revision as number, createdAt: record.created_at as string,
    document: JSON.parse(JSON.stringify(doc)) as ReportDocument };
}
export function folded(value: string): string { return value.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replaceAll("ß", "ss").replaceAll("ς", "σ"); }
export function visibleRows(rows: readonly ReportRow[], stage: string, search: string, sort: SortKey, descending: boolean): ReportRow[] {
  const query = folded(search.trim());
  return rows.filter(row => (stage === "all_stages" || row.lifecycle_stage === stage) &&
    (!query || [row.full_name, row.lifecycle_stage, row.job_title].some(value => value && folded(value).includes(query))))
    .sort((left, right) => {
      const comparison = folded(left[sort] ?? "").localeCompare(folded(right[sort] ?? ""), undefined, { numeric: true });
      return (descending ? -comparison : comparison) || left.record_id.localeCompare(right.record_id);
    });
}
export function stageData(rows: readonly ReportRow[]): PieDatum[] {
  return stages.map((stage, index) => ({ id: stage, label: caption(stage), value: rows.filter(row => row.lifecycle_stage === stage).length, tone: (index + 1) as 1 | 2 | 3 | 4 }));
}
