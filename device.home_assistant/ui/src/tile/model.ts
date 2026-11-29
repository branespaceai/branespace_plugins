// Strict reading of the host-bound ha.entity.v1 record. Every value is
// integration-supplied text: it is validated here and rendered as text only.
import { object } from "./bridge";

export const config = {
  pluginId: "ai.branespace.device.home_assistant",
  viewTypeId: "ha.device_tile.contextual.v1",
  recordTypeId: "ha.entity.v1",
} as const;
export interface Point { time: number; value: number }
export interface Chart {
  unit: string; points: Point[]; truncated: boolean;
  summary: { min: string; max: string; first: string; last: string; count: number };
}
export interface Reading {
  name: string; entityId: string; area: string; device: string; state: string; unit: string;
  availability: string; changedAgo: string; observedAt: string; attributes: { name: string; value: string }[];
  numeric: boolean; chart?: Chart;
}
const HIDDEN_ATTRIBUTES = new Set(["friendly_name", "unit_of_measurement", "icon"]);
const MAX_SHOWN_ATTRIBUTES = 8;

function text(value: unknown, max: number, required = false): string {
  if (value === undefined && !required) return "";
  if (typeof value !== "string" || value.length > max) throw new Error("The entity record is invalid.");
  return value;
}
export function time(value: string): number | undefined {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(value)) return undefined;
  const parsed = Date.parse(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}
export function number(value: string): number | undefined {
  if (!/^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$/.test(value)) return undefined;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}
export function ago(from: string, to: string): string {
  const start = time(from), end = time(to);
  if (start === undefined || end === undefined) return "";
  const minutes = Math.max(0, Math.round((end - start) / 60_000));
  if (minutes < 1) return "changed just now";
  if (minutes < 60) return `changed ${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `changed ${hours} h ago`;
  return `changed ${Math.round(hours / 24)} days ago`;
}
function chart(value: unknown): Chart | undefined {
  if (value === undefined) return undefined;
  if (!object(value) || !object(value.summary) || !Array.isArray(value.points) || value.points.length > 96 ||
      typeof value.truncated !== "boolean") throw new Error("The entity chart is invalid.");
  const summary = value.summary;
  const points: Point[] = [];
  for (const item of value.points) {
    if (!Array.isArray(item) || item.length !== 2) throw new Error("The entity chart is invalid.");
    const at = time(text(item[0], 32, true)), reading = number(text(item[1], 64, true));
    if (at !== undefined && reading !== undefined) points.push({ time: at, value: reading });
  }
  const count = Number(text(summary.count, 16, true));
  return {
    unit: text(value.unit, 64), points, truncated: value.truncated,
    summary: { min: text(summary.min, 64, true), max: text(summary.max, 64, true), first: text(summary.first, 64, true),
      last: text(summary.last, 64, true), count: Number.isSafeInteger(count) ? count : 0 },
  };
}
export function readEntity(value: unknown): Reading {
  if (!object(value) || value.schema_version !== 1 || !object(value.subject) || value.subject.kind !== "domain_record" ||
      value.subject.declaring_plugin_id !== config.pluginId || value.subject.record_type_id !== config.recordTypeId ||
      !object(value.record) || !object(value.record.record) || !object(value.record.document)) {
    throw new Error("The entity record is invalid.");
  }
  const identity = value.record.record;
  if (identity.record_id !== value.subject.record_id || identity.lifecycle_state !== "active" ||
      identity.declaring_plugin_id !== config.pluginId || identity.record_type_id !== config.recordTypeId) {
    throw new Error("The entity is no longer available for this tile.");
  }
  const doc = value.record.document;
  const attributes: { name: string; value: string }[] = [];
  if (!Array.isArray(doc.attributes) || doc.attributes.length > 24) throw new Error("The entity record is invalid.");
  for (const pair of doc.attributes) {
    if (!object(pair)) throw new Error("The entity record is invalid.");
    const name = text(pair.name, 64, true), shown = text(pair.value, 256, true);
    if (!HIDDEN_ATTRIBUTES.has(name) && attributes.length < MAX_SHOWN_ATTRIBUTES) attributes.push({ name, value: shown });
  }
  const state = text(doc.state, 255, true), observedAt = text(doc.observed_at, 32, true);
  return {
    name: text(doc.name, 160, true), entityId: text(doc.entity_id, 255, true), area: text(doc.area_name, 160),
    device: text(doc.device_name, 160), state, unit: text(doc.unit, 64), availability: text(doc.availability, 16, true),
    changedAgo: ago(text(doc.last_changed, 32, true), observedAt), observedAt, attributes,
    numeric: number(state) !== undefined, chart: chart(doc.recent_24h),
  };
}
export function attributeLabel(name: string): string {
  const words = name.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}
