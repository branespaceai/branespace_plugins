import { EFFECT_CATALOG, EFFECT_TYPES, SHAPE_LIMITS, SHAPE_TYPES, TRANSITION_TYPES, type EffectType } from "../timeline/effects";

/**
 * The Agent's vocabulary for the cut. It writes whole milliseconds, percent and degrees, the units people say;
 * the cut keeps microseconds and thousandths. This one table drives the validation (edits.ts), the guide the
 * Agent reads (page.ts) and the test that pins scripts/agent_contracts.json to it.
 */
export const DAY_MS = 86_400_000;
export const usFromMs = (ms: number) => ms * 1000;
export const msFromUs = (us: number) => Math.round(us / 1000);
export const milliFromPct = (pct: number) => pct * 10;
export const pctFromMilli = (milli: number) => Math.round(milli / 10);
export const millidegFromDeg = (deg: number) => deg * 1000;
export const degFromMillideg = (millideg: number) => Math.round(millideg / 1000);

export type FieldSpec =
  | { kind: "int"; min: number; max: number }
  /** A list of whole numbers, each within the range. */
  | { kind: "ints"; min: number; max: number; items: number }
  | { kind: "text"; max: number }
  | { kind: "choice"; values: readonly string[] }
  /** #rrggbb, or the word none where a colour may be absent. */
  | { kind: "color"; none: boolean }
  | { kind: "flag" }
  /** An effect's parameters, checked against the effect named in the same edit. */
  | { kind: "params" };

const int = (min: number, max: number): FieldSpec => ({ kind: "int", min, max });
const time = int(0, DAY_MS);
const flag: FieldSpec = { kind: "flag" };
const pct = ([min, max]: readonly [number, number]) => int(Math.ceil(min / 10), Math.floor(max / 10));

export const FIELDS = {
  clip: { kind: "text", max: 64 }, track: { kind: "text", max: 90 }, as: { kind: "text", max: 24 },
  at_ms: { kind: "ints", min: 0, max: DAY_MS, items: 255 }, every_ms: int(1, DAY_MS),
  from_ms: time, to_ms: time, close_gap: flag,
  start_ms: time, end_ms: time, duration_ms: int(1, DAY_MS),
  text: { kind: "text", max: 400 }, font_px: int(8, 400), color: { kind: "color", none: false }, background: { kind: "color", none: true },
  align: { kind: "choice", values: ["left", "center", "right"] }, position_pct: int(0, 100), weight: { kind: "choice", values: ["normal", "bold"] },
  shape: { kind: "choice", values: SHAPE_TYPES }, fill: { kind: "color", none: true }, stroke: { kind: "color", none: true },
  stroke_px: int(...SHAPE_LIMITS.stroke_px), width_pct: pct(SHAPE_LIMITS.width_milli), height_pct: pct(SHAPE_LIMITS.height_milli),
  corner_pct: pct(SHAPE_LIMITS.radius_milli), points: int(...SHAPE_LIMITS.points), inner_pct: pct(SHAPE_LIMITS.inner_milli),
  volume_pct: int(0, 200), opacity_pct: int(0, 100), fade_in_ms: time, fade_out_ms: time,
  transition: { kind: "choice", values: ["none", ...TRANSITION_TYPES] }, transition_ms: int(1, DAY_MS),
  x_pct: int(-200, 200), y_pct: int(-200, 200), scale_pct: int(1, 1000), rotation_deg: int(-360, 360),
  effect: { kind: "choice", values: EFFECT_TYPES }, enabled: flag, params: { kind: "params" },
  hidden: flag, muted: flag, locked: flag,
} as const satisfies Record<string, FieldSpec>;
export type FieldName = keyof typeof FIELDS;
export const FIELD_NAMES = Object.keys(FIELDS) as FieldName[];

/** How a clip looks and sounds apart from its content; a new title or shape may carry these too (volume apart). */
export const CLIP_LOOK = ["opacity_pct", "fade_in_ms", "fade_out_ms", "transition", "transition_ms", "x_pct", "y_pct", "scale_pct", "rotation_deg"] as const satisfies readonly FieldName[];
export const TITLE_LOOK = ["font_px", "color", "background", "align", "position_pct", "weight"] as const satisfies readonly FieldName[];
export const SHAPE_LOOK = ["fill", "stroke", "stroke_px", "width_pct", "height_pct", "corner_pct", "points", "inner_pct"] as const satisfies readonly FieldName[];

/** Each edit the Agent may stage: the fields it takes and the line the guide prints for it. */
export const OPS = {
  split: { fields: ["clip", "track", "at_ms", "every_ms", "as"],
    help: "clip, or track to cut every clip on it; at_ms [timeline times] or every_ms (counted from the clip's start, or from 0 for a track); with clip, as \"part\" names the pieces part1, part2, ... in time order" },
  trim: { fields: ["clip", "start_ms", "end_ms", "duration_ms"],
    help: "clip; start_ms and/or end_ms move its edges on the timeline, or duration_ms sets its length from its start. A file cannot go past its media (source_ms, media_ms)" },
  move: { fields: ["clip", "start_ms", "track"], help: "clip; start_ms and/or track" },
  remove: { fields: ["clip", "track", "from_ms", "to_ms", "close_gap"],
    help: "clip; or track with from_ms and to_ms to cut that time range out; close_gap true pulls the later clips on that track left" },
  add_title: { fields: ["text", "track", "start_ms", "duration_ms", "as", ...TITLE_LOOK, ...CLIP_LOOK],
    help: "text, start_ms; optional duration_ms (5000), track (the top free video track), font_px, color, background (none), align, position_pct (0 top, 100 bottom), weight, as, and any look field of set_clip" },
  add_shape: { fields: ["shape", "track", "start_ms", "duration_ms", "as", ...SHAPE_LOOK, ...CLIP_LOOK],
    help: "shape, start_ms; optional duration_ms (5000), track, fill, stroke (none), stroke_px, width_pct, height_pct (of the frame), corner_pct (rectangle), points (polygon, star), inner_pct (star), as, and any look field of set_clip" },
  set_clip: { fields: ["clip", "volume_pct", ...CLIP_LOOK],
    help: "clip; volume_pct (100 as recorded), opacity_pct, fade_in_ms, fade_out_ms, transition with transition_ms (the way into the clip; none removes it), x_pct, y_pct (offset of the centre in percent of the frame's width and height; right and down are positive), scale_pct (100 fills the frame), rotation_deg (clockwise)" },
  set_title: { fields: ["clip", "text", ...TITLE_LOOK], help: "clip (a title); text, font_px, color, background, align, position_pct, weight" },
  set_shape: { fields: ["clip", "shape", ...SHAPE_LOOK], help: "clip (a shape); shape, fill, stroke, stroke_px, width_pct, height_pct, corner_pct, points, inner_pct" },
  set_effect: { fields: ["clip", "effect", "enabled", "params"], help: "clip, effect; adds the effect or changes the clip's first one of that kind; enabled; params" },
  remove_effect: { fields: ["clip", "effect"], help: "clip, effect" },
  set_track: { fields: ["track", "hidden", "muted", "locked"], help: "track; hidden (video), muted, locked" },
} as const satisfies Record<string, { fields: readonly FieldName[]; help: string }>;
export type OpName = keyof typeof OPS;
export const OP_NAMES = Object.keys(OPS) as OpName[];
/** The most edits one proposal may carry (the contract's maxItems). */
export const MAX_EDITS = 64;

export interface AgentParam { name: string; key: string; label: string; factor: number; min: number; max: number; initial: number }
/** An effect's parameters in the Agent's units: thousandths become percent, thousandths of a degree become degrees. */
export function effectParams(type: EffectType): AgentParam[] {
  return EFFECT_CATALOG[type].params.map((parameter) => {
    const [suffix, unit, factor] = parameter.key.endsWith("_millideg") ? ["_millideg", "_deg", 1000] as const
      : parameter.key.endsWith("_milli") ? ["_milli", "_pct", 10] as const : ["", "", 1] as const;
    return { name: suffix ? parameter.key.slice(0, -suffix.length) + unit : parameter.key, key: parameter.key, label: parameter.label, factor,
      min: Math.ceil(parameter.min / factor), max: Math.floor(parameter.max / factor), initial: Math.round(parameter.default / factor) };
  });
}
/** Every parameter name any effect takes, as the contract's params object lists them. */
export const PARAM_NAMES: readonly string[] = [...new Set(EFFECT_TYPES.flatMap((type) => effectParams(type).map((parameter) => parameter.name)))].sort();

/** How the guide prints a field's range or choices. */
export function fieldRange(name: FieldName): string {
  const spec: FieldSpec = FIELDS[name];
  switch (spec.kind) {
    case "int": return `${spec.min}..${spec.max}`;
    case "ints": return `up to ${spec.items} whole numbers`;
    case "text": return `text, at most ${spec.max} characters`;
    case "choice": return spec.values.join("|");
    case "color": return spec.none ? "#rrggbb or none" : "#rrggbb";
    case "flag": return "true|false";
    case "params": return "an object of the effect's parameters";
  }
}
