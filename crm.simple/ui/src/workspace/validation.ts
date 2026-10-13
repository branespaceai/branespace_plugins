import { pluginId } from "./config";

export type ObjectValue = Record<string, unknown>;
export interface RecordSummary {
  record_id: string;
  revision: number;
  lifecycle_state: "active";
  label: string;
  summary: string;
  created_event_sequence: number;
  created_at: string;
  changed_event_sequence: number;
  changed_at: string;
}
export interface RecordPage {
  records: RecordSummary[];
  next_cursor?: string;
}

export function isObject(value: unknown): value is ObjectValue {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export function hasExactKeys(value: ObjectValue, expected: readonly string[]): boolean {
  const keys = Object.keys(value).sort();
  const wanted = [...expected].sort();
  return keys.length === wanted.length && keys.every((key, index) => key === wanted[index]);
}

export function boundedText(value: unknown, label: string, maximum: number): string {
  if (typeof value !== "string" || value.length > maximum) {
    throw new Error(`${label} is invalid.`);
  }
  return value;
}

function integer(value: unknown, minimum: number): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= minimum;
}

function parseRecordSummary(value: unknown): RecordSummary {
  if (!isObject(value) || !hasExactKeys(value, [
    "record_id", "revision", "lifecycle_state", "label", "summary",
    "created_event_sequence", "created_at", "changed_event_sequence", "changed_at",
  ]) || value.lifecycle_state !== "active") {
    throw new Error("The host returned an invalid record summary.");
  }
  boundedText(value.record_id, "Record identity", 255);
  boundedText(value.label, "Record label", 4096);
  boundedText(value.summary, "Record summary", 4096);
  boundedText(value.created_at, "Created time", 64);
  boundedText(value.changed_at, "Changed time", 64);
  if (!integer(value.revision, 1) || !integer(value.created_event_sequence, 1)
    || !integer(value.changed_event_sequence, value.created_event_sequence)) {
    throw new Error("The host returned an invalid record revision.");
  }
  return value as unknown as RecordSummary;
}

export function parseQueryResult(value: unknown, expectedRecordTypeId: string): RecordPage {
  if (!isObject(value) || value.schema_version !== 1
    || value.declaring_plugin_id !== pluginId || value.record_type_id !== expectedRecordTypeId
    || typeof value.declaration_digest !== "string"
    || !/^sha256:[0-9a-f]{64}$/.test(value.declaration_digest)
    || !integer(value.corpus_revision, 0) || !Array.isArray(value.records)
    || value.records.length > 50) {
    throw new Error("The host returned an invalid record page.");
  }
  const keys = ["schema_version", "declaring_plugin_id", "record_type_id",
    "declaration_digest", "corpus_revision", "records"];
  let nextCursor: string | undefined;
  if (Object.prototype.hasOwnProperty.call(value, "next_cursor")) {
    keys.push("next_cursor");
    nextCursor = boundedText(value.next_cursor, "Next cursor", 512);
  }
  if (!hasExactKeys(value, keys)) throw new Error("The host returned an invalid record page.");
  return { records: value.records.map(parseRecordSummary), next_cursor: nextCursor };
}
