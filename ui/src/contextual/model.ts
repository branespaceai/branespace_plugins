import { object, type Document } from "./bridge";
export interface Config { kind: "crm" | "erp"; pluginId: string; viewTypeId: string; recordTypeId: string; title: string; label: string }
export interface ContextRecord { record: { record_id: string; revision: number; label: string }; document: Document }
export const clone = <T,>(value: T): T => JSON.parse(JSON.stringify(value));
export function readRecord(value: unknown, config: Config): ContextRecord {
  if (!object(value) || value.schema_version !== 1 || !object(value.subject) || value.subject.kind !== "domain_record" ||
      value.subject.declaring_plugin_id !== config.pluginId || value.subject.record_type_id !== config.recordTypeId ||
      !object(value.record) || !object(value.record.record) || !object(value.record.document)) throw new Error("Invalid contextual record.");
  const identity = value.record.record;
  if (identity.record_id !== value.subject.record_id || identity.lifecycle_state !== "active" ||
      identity.declaring_plugin_id !== config.pluginId || identity.record_type_id !== config.recordTypeId ||
      !Number.isSafeInteger(identity.revision) || Number(identity.revision) < 1 || typeof identity.label !== "string") {
    throw new Error("The record is no longer available for this view.");
  }
  const doc = value.record.document;
  const integer = (key: string, max: number) => Number.isSafeInteger(doc[key]) && Number(doc[key]) >= 0 && Number(doc[key]) <= max;
  if (config.kind === "crm" ? !integer("amount_cents", Number.MAX_SAFE_INTEGER) || !integer("probability_percent", 100) || typeof doc.stage !== "string" || !stages.includes(doc.stage) :
      !integer("quantity_on_hand", 1e9) || !integer("reorder_point", 1e9) || typeof doc.status !== "string" || !statuses.includes(doc.status)) throw new Error("The record has invalid planning values.");
  return clone(value.record) as unknown as ContextRecord;
}
export const stages = ["prospecting", "qualification", "proposal", "negotiation", "closed_won", "closed_lost"];
export const statuses = ["available", "on_hold", "inactive"];
export function cents(value: string): number | undefined {
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(value);
  if (!match || value.length > 32) return;
  const amount = BigInt(match[1]) * 100n + BigInt((match[2] ?? "").padEnd(2, "0"));
  return amount <= BigInt(Number.MAX_SAFE_INTEGER) ? Number(amount) : undefined;
}
export function money(value: number): string { const amount = BigInt(value); return `${amount / 100n}.${String(amount % 100n).padStart(2, "0")}`; }
export function integer(value: string, max: number): number | undefined {
  if (!/^\d+$/.test(value)) return;
  const number = Number(value); return Number.isSafeInteger(number) && number >= 0 && number <= max ? number : undefined;
}
export function controls(doc: Document, kind: Config["kind"]): Record<string, string> {
  return kind === "crm" ? { amount: money(Number(doc.amount_cents)), probability: String(doc.probability_percent), stage: String(doc.stage), next_step: String(doc.next_step ?? "") } :
    { quantity: String(doc.quantity_on_hand), reorder: String(doc.reorder_point), target: String(Math.min(1e9, Math.max(Number(doc.quantity_on_hand), Number(doc.reorder_point) * 2))), status: String(doc.status), last_count_date: String(doc.last_count_date ?? "") };
}
export function proposal(original: Document | undefined, fields: Record<string, string>, kind: Config["kind"]): Document | undefined {
  if (!original) return;
  const draft = clone(original);
  if (kind === "crm") {
    const amount = cents(fields.amount), probability = integer(fields.probability, 100);
    if (amount === undefined || probability === undefined || !stages.includes(fields.stage) || fields.next_step.length > 512) return;
    draft.amount_cents = amount; draft.probability_percent = probability; draft.stage = fields.stage;
    if (fields.next_step || Object.hasOwn(draft, "next_step")) draft.next_step = fields.next_step;
  } else {
    const quantity = integer(fields.quantity, 1e9), reorder = integer(fields.reorder, 1e9), target = integer(fields.target, 1e9);
    if (quantity === undefined || reorder === undefined || target === undefined || !statuses.includes(fields.status) ||
        (fields.last_count_date && !/^\d{4}-\d{2}-\d{2}$/.test(fields.last_count_date))) return;
    draft.quantity_on_hand = quantity; draft.reorder_point = reorder; draft.status = fields.status;
    if (fields.last_count_date || Object.hasOwn(draft, "last_count_date")) draft.last_count_date = fields.last_count_date;
  }
  return draft;
}
