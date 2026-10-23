import { describe, expect, it } from "vitest";
import { parseQueryResult, parseReadResult, type RecordSummary } from "../src/bridge/validation";
import { pluginId, projectType } from "../src/app/config";

const DIGEST = `sha256:${"a".repeat(64)}`;
function summary(overrides: Partial<RecordSummary> = {}): RecordSummary {
  return { record_id: "2f7b1c6e-4d0b-4f08-9d76-3a1b1a2c3d4e", revision: 2, lifecycle_state: "active", label: "Trailer", summary: "1080p\n30",
    created_event_sequence: 1, created_at: "2026-10-16T12:00:00Z", changed_event_sequence: 2, changed_at: "2026-10-16T12:30:00Z", ...overrides };
}
function page(records: unknown[] = [summary()], extra: Record<string, unknown> = {}) {
  return { schema_version: 1, declaring_plugin_id: pluginId, record_type_id: projectType.id, declaration_digest: DIGEST, corpus_revision: 7, records, ...extra };
}

describe("query result validation", () => {
  it("accepts an exact page and keeps the cursor", () => {
    const parsed = parseQueryResult(page([summary()], { next_cursor: "c2" }), projectType.id);
    expect(parsed.records).toHaveLength(1);
    expect(parsed.next_cursor).toBe("c2");
  });
  it("rejects extra keys, foreign plugins, floats and inactive records", () => {
    expect(() => parseQueryResult(page([summary()], { surprise: 1 }), projectType.id)).toThrow();
    expect(() => parseQueryResult({ ...page(), declaring_plugin_id: "other" }, projectType.id)).toThrow();
    expect(() => parseQueryResult(page([summary({ revision: 1.5 })]), projectType.id)).toThrow();
    expect(() => parseQueryResult(page([summary({ lifecycle_state: "tombstoned" as "active" })]), projectType.id)).toThrow();
    expect(() => parseQueryResult(page(Array.from({ length: 51 }, () => summary())), projectType.id)).toThrow();
  });
});

describe("read result validation", () => {
  const record = { ...summary(), declaring_plugin_id: pluginId, record_type_id: projectType.id, declaration_digest: DIGEST };
  it("accepts a record with its document", () => {
    const parsed = parseReadResult({ schema_version: 1, record, document: { name: "Trailer" }, corpus_revision: 7 }, projectType.id, record.record_id);
    expect(parsed.document).toEqual({ name: "Trailer" });
    expect(parsed.record.label).toBe("Trailer");
  });
  it("rejects a record that does not match the request or an invalid document", () => {
    expect(() => parseReadResult({ schema_version: 1, record, document: null, corpus_revision: 7 }, projectType.id, "other-id")).toThrow();
    expect(() => parseReadResult({ schema_version: 1, record, document: "text", corpus_revision: 7 }, projectType.id, record.record_id)).toThrow();
    expect(() => parseReadResult({ schema_version: 1, record: { ...record, record_type_id: "cutroom.media.v1" }, document: null, corpus_revision: 7 }, projectType.id, record.record_id)).toThrow();
  });
});
