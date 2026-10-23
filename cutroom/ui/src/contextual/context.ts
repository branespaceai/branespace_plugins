import { pluginId } from "../app/config";
import { boundedText, hasExactKeys, isObject, parseReadResult, type Document, type RecordRead } from "../bridge/validation";

/** What a v3 `context.read` discloses: the bound subject, the current record and host display facts. */
export interface ContextSubject {
  kind: "domain_record";
  declaring_plugin_id: string;
  record_type_id: string;
  declaration_digest: string;
  record_id: string;
  /** Revision the host bound at mount; the record itself may be newer after a completed save. */
  observed_revision: number;
  authority_id?: string;
}
export interface ContextHost { theme: "light" | "dark"; display_mode: "inline" | "expanded" }
export interface ContextRead {
  subject: ContextSubject;
  record: RecordRead["record"];
  document: Document;
  corpus_revision: number;
  host: ContextHost;
}
const DIGEST = /^sha256:[0-9a-f]{64}$/;
const SUBJECT_KEYS = ["kind", "declaring_plugin_id", "record_type_id", "declaration_digest", "record_id", "observed_revision"];

function parseSubject(value: unknown, recordTypeId: string): ContextSubject {
  if (!isObject(value)) throw new Error("The host returned an invalid subject.");
  const keys = [...SUBJECT_KEYS];
  let authorityId: string | undefined;
  if (Object.prototype.hasOwnProperty.call(value, "authority_id")) { keys.push("authority_id"); authorityId = boundedText(value.authority_id, "Authority", 512); }
  if (!hasExactKeys(value, keys) || value.kind !== "domain_record" || value.declaring_plugin_id !== pluginId || value.record_type_id !== recordTypeId
    || typeof value.declaration_digest !== "string" || !DIGEST.test(value.declaration_digest)
    || typeof value.observed_revision !== "number" || !Number.isSafeInteger(value.observed_revision) || value.observed_revision < 1) {
    throw new Error("The host returned a subject that does not match this view.");
  }
  const subject: ContextSubject = { kind: "domain_record", declaring_plugin_id: pluginId, record_type_id: recordTypeId,
    declaration_digest: value.declaration_digest, record_id: boundedText(value.record_id, "Record identity", 255), observed_revision: value.observed_revision };
  if (authorityId !== undefined) subject.authority_id = authorityId;
  return subject;
}
function parseHost(value: unknown): ContextHost {
  if (!isObject(value) || !hasExactKeys(value, ["theme", "display_mode"]) || (value.theme !== "light" && value.theme !== "dark")
    || (value.display_mode !== "inline" && value.display_mode !== "expanded")) throw new Error("The host returned invalid display facts.");
  return { theme: value.theme, display_mode: value.display_mode };
}
/** Validates a `context.read` result exactly; the record part reuses the v1 read validation. */
export function parseContextRead(value: unknown, recordTypeId: string): ContextRead {
  if (!isObject(value) || !hasExactKeys(value, ["schema_version", "subject", "record", "host"]) || value.schema_version !== 1) {
    throw new Error("The host returned an invalid context.");
  }
  const subject = parseSubject(value.subject, recordTypeId);
  const read = parseReadResult(value.record, recordTypeId, subject.record_id);
  if (read.record.declaration_digest !== subject.declaration_digest) throw new Error("The record does not match the bound subject.");
  if (read.document === null) throw new Error("The record has no document to show.");
  return { subject, record: read.record, document: read.document, corpus_revision: read.corpus_revision, host: parseHost(value.host) };
}

/** Document field readers: a record document comes from Core's closed schema, but the view still checks what it uses. */
export function textOf(document: Document, key: string, maximum: number): string {
  const value = document[key];
  if (value === undefined) return "";
  if (typeof value !== "string" || value.length > maximum) throw new Error(`The record field ${key} is invalid.`);
  return value;
}
export function tagsOf(document: Document): string[] {
  const value = document.tags;
  if (value === undefined) return [];
  if (!Array.isArray(value) || value.length > 16 || !value.every((item) => typeof item === "string" && item.length >= 1 && item.length <= 64)) {
    throw new Error("The record tags are invalid.");
  }
  return value as string[];
}
export function integerOf(document: Document, key: string, maximum: number): number | null {
  const value = document[key];
  if (value === undefined) return null;
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0 || value > maximum) throw new Error(`The record field ${key} is invalid.`);
  return value;
}
export function choiceOf(document: Document, key: string, choices: readonly string[]): string {
  const value = document[key];
  if (typeof value !== "string" || !choices.includes(value)) throw new Error(`The record field ${key} is invalid.`);
  return value;
}
