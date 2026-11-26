import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { stageEdits } from "../../src/agent/edits";
import { FIELDS, FIELD_NAMES, MAX_EDITS, OPS, OP_NAMES, PARAM_NAMES, effectParams, type FieldSpec } from "../../src/agent/fields";
import { PAGE_LIMIT, clipOrder, describePage, guide, trackOrder, type PageState } from "../../src/agent/page";
import { DEFAULT_TITLE, EFFECT_CATALOG, EFFECT_TYPES, SHAPE_TYPES, TRANSITION_TYPES } from "../../src/timeline/effects";
import { emptyTimeline, type TimelineDocument, type TimelineMedia } from "../../src/timeline/model";
import { addClip, addTitle, setAnimated, setTrackFlags, updateClip } from "../../src/timeline/operations";

const V2 = 0, V1 = 1, A1 = 2;
const idle: PageState = { playhead_us: 0, selected: null, preview: null };
const file = (id: string, seconds: number, extra: Partial<TimelineMedia> = {}): TimelineMedia =>
  ({ id, name: `${id}.mp4`, size_bytes: 123_456_789, fingerprint: `sha256:${"ab".repeat(32)}`, duration_us: Math.round(seconds * 1_000_000), width: 1920, height: 1080, has_video: true, has_audio: true, ...extra });
function place(doc: TimelineDocument, media: TimelineMedia, track: number, start_us: number): TimelineDocument {
  const result = addClip(doc, media, track, start_us);
  if (!result.ok) throw new Error(result.reason);
  return result.document;
}
function titled(doc: TimelineDocument, text: string, start_us: number): TimelineDocument {
  const result = addTitle(doc, { ...DEFAULT_TITLE, text }, V2, start_us, 500_000);
  if (!result.ok) throw new Error(result.reason);
  return result.document;
}
const read = (doc: TimelineDocument, state: PageState = idle, offset = 0) => JSON.parse(describePage(doc, state, offset)) as Record<string, unknown> & { clips: Record<string, unknown>[]; next: number | null };
function edited(doc: TimelineDocument, ...edits: unknown[]): TimelineDocument {
  const outcome = stageEdits(doc, { edits });
  if (!outcome.ok) throw new Error(outcome.reason);
  return outcome.staged;
}

describe("the page the Agent reads", () => {
  it("lists tracks as people count them, so the first video track is the bottom one", () => {
    const doc = place(titled(place(emptyTimeline(), file("teaser", 16.033333), V1, 0), "Card", 1_000_000), file("score", 30, { has_video: false, width: null, height: null }), A1, 0);
    const muted = setTrackFlags(doc, A1, { muted: true });
    if (!muted.ok) throw new Error(muted.reason);
    const page = read(muted.document, { playhead_us: 2_500_000, selected: doc.clips[0]!.id, preview: null });
    expect(page.tracks).toEqual([
      { name: "V1", order: "video 1 of 2, the first video track, the bottom layer", clips: 1 }, { name: "V2", order: "video 2 of 2, the top layer", clips: 1 },
      { name: "A1", order: "audio 1 of 2", clips: 1, muted: true }, { name: "A2", order: "audio 2 of 2", clips: 0 }]);
    expect(page.cut).toEqual({ width: 1920, height: 1080, fps: "30", duration_ms: 30_000, clips: 3 });
    expect(page).toMatchObject({ playhead_ms: 2500, selected: doc.clips[0]!.id, preview: null, next: null });
    // Clips follow the same order, each in the units and names an edit uses.
    expect(page.clips.map((clip) => [clip.track, clip.kind])).toEqual([["V1", "video"], ["V2", "title"], ["A1", "audio"]]);
    expect(page.clips[0]).toEqual({ id: doc.clips[0]!.id, track: "V1", start_ms: 0, end_ms: 16_033, kind: "video", name: "teaser.mp4", source_ms: [0, 16_033], media_ms: 16_033, sound: true });
    expect(page.clips[1]).toMatchObject({ start_ms: 1000, end_ms: 1500, title: { text: "Card", font_px: 96, color: "#ffffff", background: "none", align: "center", position_pct: 50, weight: "bold" } });
    expect(page.clips[1]).not.toHaveProperty("name");
    expect(trackOrder(emptyTimeline()).map((entry) => entry.index)).toEqual([V1, V2, A1, 3]);
    // One video track is neither first nor top; three are counted from the bottom.
    const base = emptyTimeline();
    expect(trackOrder({ ...base, tracks: base.tracks.slice(1) })[0]!.order).toBe("video 1 of 1, the only video track");
    expect(trackOrder({ ...base, tracks: [{ id: "v3", kind: "video", name: "V3" }, ...base.tracks] }).slice(0, 3).map((entry) => entry.order))
      .toEqual(["video 1 of 3, the first video track, the bottom layer", "video 2 of 3, covers the tracks before it", "video 3 of 3, the top layer"]);
  });

  it("shows what was changed on a clip in the units an edit would set it with", () => {
    const base = place(emptyTimeline(), file("teaser", 16), V1, 0);
    const id = base.clips[0]!.id;
    const doc = edited(base, { op: "set_clip", clip: id, volume_pct: 150, opacity_pct: 50, fade_in_ms: 1000, fade_out_ms: 250, transition: "wipe_left", transition_ms: 700, x_pct: 10, y_pct: -20, scale_pct: 120, rotation_deg: 90 },
      { op: "set_effect", clip: id, effect: "color", params: { brightness_pct: 20, hue_deg: -30 } }, { op: "set_effect", clip: id, effect: "blur", enabled: false },
      { op: "add_shape", shape: "star", start_ms: 0, duration_ms: 1000, fill: "none", stroke: "#FF0000", points: 6, inner_pct: 45 });
    const page = read(doc);
    expect(page.clips[0]).toMatchObject({ volume_pct: 150, opacity_pct: 50, fade_in_ms: 1000, fade_out_ms: 250, transition: "wipe_left", transition_ms: 700, x_pct: 10, y_pct: -20, scale_pct: 120, rotation_deg: 90,
      effects: [{ effect: "color", params: { brightness_pct: 20, contrast_pct: 100, saturation_pct: 100, hue_deg: -30 } }, { effect: "blur", enabled: false, params: { radius_px: 8 } }] });
    expect(page.clips[1]).toMatchObject({ kind: "shape", name: "Star", shape: { shape: "star", fill: "none", stroke: "#ff0000", stroke_px: 8, width_pct: 50, height_pct: 30, corner_pct: 0, points: 6, inner_pct: 45 } });
    // A clip left as it was added carries none of these keys.
    expect(Object.keys(read(base).clips[0]!).sort()).toEqual(["end_ms", "id", "kind", "media_ms", "name", "sound", "source_ms", "start_ms", "track"]);
    // Animated properties are named by the field the Agent may not set; a mask and a matte are flagged.
    const animated = setAnimated(doc, id, "opacity_milli", true, 0);
    if (!animated.ok) throw new Error(animated.reason);
    const masked = updateClip(animated.document, id, { mask: {}, matte: "luma" });
    if (!masked.ok) throw new Error(masked.reason);
    const moving = setAnimated(masked.document, id, "mask_x_milli", true, 0);
    if (!moving.ok) throw new Error(moving.reason);
    expect(read(moving.document).clips[0]).toMatchObject({ keyframes: ["opacity_pct", "mask"], mask: true, matte: "luma" });
  });

  it("carries the guide on the first page only, generated from the tables that check the edits", () => {
    const doc = place(emptyTimeline(), file("teaser", 16), V1, 0);
    const first = read(doc) as unknown as { guide: { how: string[]; ops: Record<string, string>; fields: Record<string, string>; effects: Record<string, string>; cannot: string } };
    expect(Object.keys(first.guide.ops)).toEqual(OP_NAMES);
    // Every field of an op is named in that op's line, and every field belongs to some op.
    for (const op of OP_NAMES) for (const name of OPS[op].fields) {
      const covered = first.guide.ops[op]!.includes(name) || (["add_title", "add_shape"].includes(op) && OPS.set_clip.fields.includes(name as never) && first.guide.ops[op]!.includes("any look field of set_clip"));
      expect(covered, `${op} line names ${name}`).toBe(true);
    }
    expect(new Set(OP_NAMES.flatMap((op) => [...OPS[op].fields]))).toEqual(new Set(FIELD_NAMES));
    expect(first.guide.fields).toMatchObject({ opacity_pct: "0..100", volume_pct: "0..200", align: "left|center|right", color: "#rrggbb", background: "#rrggbb or none", shape: "rectangle|ellipse|polygon|star", points: "3..12", corner_pct: "0..50", inner_pct: "10..90",
      transition: "none|cross_dissolve|dip_to_black|wipe_left|wipe_right|slide_left|slide_right", position_pct: "0..100", x_pct: "-200..200", scale_pct: "1..1000" });
    expect(Object.keys(first.guide.effects)).toEqual(EFFECT_TYPES);
    // The value an effect starts with tells a percent that scales (contrast) from one that adds (brightness).
    expect(first.guide.effects).toMatchObject({ color: "brightness_pct -100..100 (starts at 0), contrast_pct 0..300 (starts at 100), saturation_pct 0..300 (starts at 100), hue_deg -180..180 (starts at 0)",
      sharpen: "amount_pct 0..200 (starts at 50)", blur: "radius_px 0..60 (starts at 8)" });
    expect(first.guide.ops.set_clip).toContain("right and down are positive");
    expect(first.guide.ops.set_clip).toContain("rotation_deg (clockwise)");
    expect(first.guide.fields.rotation_deg).toBe("-360..360");
    expect(first.guide.how.join(" ")).toContain("snap to frames of 33 ms");
    expect(first.guide.how.join(" ")).toContain("The first video track is the bottom layer");
    expect(first.guide.cannot).toContain("cannot see or hear the media");
    expect(guide({ ...doc, settings: { ...doc.settings, fps_num: 25 } }).how).toEqual(expect.arrayContaining([expect.stringContaining("frames of 40 ms")]));
    // An empty cut still explains itself.
    expect(read(emptyTimeline())).toMatchObject({ clips: [], next: null, guide: { cannot: expect.any(String) } });
    let many = doc;
    for (let index = 0; index < 13; index++) many = titled(many, `Title ${index}`, index * 1_000_000);
    expect(read(many).clips).toHaveLength(12);
    expect(read(many).next).toBe(12);
    const second = read(many, idle, 12);
    expect(second.clips).toHaveLength(2);
    expect(second.next).toBeNull();
    expect(second).not.toHaveProperty("guide");
    expect(read(many, idle, 99)).toMatchObject({ clips: [], next: null });
  });

  it("describes a pending preview beside the cut, with the request that made it while that is short", () => {
    const doc = place(emptyTimeline(), file("teaser", 16), V1, 0);
    const request = [{ op: "split", track: "V1", every_ms: 4000 }];
    const page = read(doc, { ...idle, preview: { lines: ["Split teaser.mp4 into 4 clips"], request } });
    expect(page.preview).toEqual({ pending: ["Split teaser.mp4 into 4 clips"], edits: request });
    expect(page.clips).toHaveLength(1);
    const long = Array.from({ length: 60 }, (_, index) => ({ op: "add_title", text: `Title ${index} ${"x".repeat(40)}`, start_ms: index * 6000 }));
    const heavy = read(doc, { ...idle, preview: { lines: long.map((_, index) => `Add the title ${index}`), request: long } });
    expect(heavy.preview).toMatchObject({ edits: "left out for length; send a complete new list to change the preview" });
    // Short lines are all there.
    expect((heavy.preview as { pending: string[] }).pending).toHaveLength(60);
    // Sixty-three titles with every style and look field make lines of some three hundred characters. The page keeps
    // within its bound, keeps the guide and the clips, and says how many lines it left out.
    const styled = Array.from({ length: 63 }, (_, index) => ({ op: "add_title", text: `Title ${index}`, start_ms: index * 6000, duration_ms: 5000, font_px: 120, color: "#ffcc00", background: "#000000", align: "left", position_pct: 85,
      weight: "normal", opacity_pct: 90, fade_in_ms: 500, fade_out_ms: 500, transition: "cross_dissolve", transition_ms: 400, x_pct: 10, y_pct: -10, scale_pct: 120, rotation_deg: 15 }));
    const outcome = stageEdits(doc, { edits: styled });
    if (!outcome.ok) throw new Error(outcome.reason);
    expect(Math.max(...outcome.lines.map((line) => line.length))).toBeGreaterThan(250);
    const text = describePage(doc, { ...idle, preview: { lines: outcome.lines, request: styled } }, 0);
    expect(text.length).toBeLessThanOrEqual(PAGE_LIMIT);
    const crowded = JSON.parse(text) as { clips: unknown[]; guide?: unknown; preview: { pending: string[] } };
    expect(crowded.guide).toBeDefined();
    expect(crowded.clips).toHaveLength(1);
    expect(crowded.preview.pending.at(-1)).toMatch(/^and \d+ more edits$/);
    expect(crowded.preview.pending.length).toBeLessThan(12);
  });

  it("keeps names bounded and clean, and never shows a size, a fingerprint or anything like a path", () => {
    const bell = String.fromCharCode(7);
    const doc = titled(place(emptyTimeline(), file("media-file", 9, { name: `take${bell}one ${"x".repeat(200)}.mp4` }), V1, 0), `Opening${bell}card`, 0);
    const text = describePage(doc, idle, 0);
    const page = JSON.parse(text) as { clips: Record<string, unknown>[] };
    // A control character becomes a space, and the name stops at ninety characters.
    expect(page.clips[0]!.name).toBe(`take one ${"x".repeat(81)}`);
    expect((page.clips[1]!.title as { text: string }).text).toBe("Opening card");
    for (const secret of ["fingerprint", "size_bytes", "path", "123456789", "abababab", "\\u0007"]) expect(text).not.toContain(secret);
  });

  it("keeps a page within the contract's bound whatever a cut file holds, losing no clip", () => {
    let doc = emptyTimeline();
    for (let index = 0; index < 14; index++) doc = titled(doc, `Title ${index} ${"long ".repeat(70)}`, index * 1_000_000);
    // Ids of control characters, far longer than a project file may carry (64): each character costs six in JSON.
    const ids = doc.clips.map((_, index) => String.fromCharCode(1).repeat(198) + String(index).padStart(2, "0"));
    const odd: TimelineDocument = { ...doc, clips: doc.clips.map((clip, index) => ({ ...clip, id: ids[index]! })) };
    const seen: string[] = [];
    const sizes: number[] = [];
    let offset: number | null = 0;
    while (offset !== null) {
      const text = describePage(odd, idle, offset);
      expect(text.length).toBeLessThanOrEqual(PAGE_LIMIT);
      const value = JSON.parse(text) as { clips: { id: string }[]; next: number | null };
      expect(value.clips.length).toBeGreaterThan(0);
      seen.push(...value.clips.map((clip) => clip.id));
      sizes.push(value.clips.length);
      offset = value.next;
    }
    expect(sizes[0]).toBeLessThan(12);
    expect(seen).toEqual(clipOrder(odd).map((clip) => clip.id));
    expect(new Set(seen).size).toBe(14);
  });
});

describe("the contract file the manifest carries", () => {
  type Schema = { type: string; properties?: Record<string, Schema>; items?: Schema; enum?: string[]; maxItems?: number; maxLength?: number; minimum?: number; maximum?: number; required?: string[] };
  const contracts = JSON.parse(readFileSync(resolve(process.cwd(), "../scripts/agent_contracts.json"), "utf8")) as
    { contract_id: string; semantic_profile: { document: string }; request_schema: { schema: Schema }; response_schema: { schema: Schema } }[];
  const describeContract = contracts.find((item) => item.contract_id === "cutroom.document.describe.v2")!;
  const propose = contracts.find((item) => item.contract_id === "cutroom.document.propose.v2")!;
  const edit = propose.request_schema.schema.properties!.edits!.items!;

  it("lists exactly the ops, fields, choices and effect parameters the Studio checks", () => {
    expect(contracts.map((item) => item.contract_id)).toEqual(["cutroom.document.describe.v2", "cutroom.document.propose.v2"]);
    expect(propose.request_schema.schema.properties!.edits!.maxItems).toBe(MAX_EDITS);
    expect(Object.keys(edit.properties!).sort()).toEqual(["op", ...FIELD_NAMES].sort());
    expect(edit.required).toEqual(["op"]);
    expect([...edit.properties!.op!.enum!].sort()).toEqual([...OP_NAMES].sort());
    const kinds: Record<FieldSpec["kind"], string> = { int: "integer", ints: "array", text: "string", choice: "string", color: "string", flag: "boolean", params: "object" };
    for (const name of FIELD_NAMES) {
      const spec: FieldSpec = FIELDS[name];
      const schema = edit.properties![name]!;
      expect(schema.type, name).toBe(kinds[spec.kind]);
      if (spec.kind === "choice") expect([...schema.enum!].sort(), name).toEqual([...spec.values].sort());
      // Bounds the Studio checks are looser in the schema on purpose: a value Core refuses comes back to the Agent
      // as a bare code, a value the Studio refuses comes back with the range.
      if (spec.kind === "text") expect(schema.maxLength!, name).toBeGreaterThan(spec.max);
      if (spec.kind === "int") { expect(schema.minimum!, name).toBeLessThan(spec.min); expect(schema.maximum!, name).toBeGreaterThan(spec.max); }
      if (spec.kind === "ints") { expect(schema.items!.type).toBe("integer"); expect(schema.maxItems).toBe(spec.items); expect(schema.items!.minimum!).toBeLessThan(spec.min); expect(schema.items!.maximum!).toBeGreaterThan(spec.max); }
      if (spec.kind === "color") expect(schema.maxLength!, name).toBeGreaterThan(7);
    }
    for (const [name, schema] of Object.entries(edit.properties!.params!.properties!)) { expect(schema.type, name).toBe("integer"); expect(schema.minimum!, name).toBeLessThan(-180); expect(schema.maximum!, name).toBeGreaterThan(300); }
    expect([...edit.properties!.effect!.enum!].sort()).toEqual([...EFFECT_TYPES].sort());
    expect([...edit.properties!.shape!.enum!].sort()).toEqual([...SHAPE_TYPES].sort());
    expect([...edit.properties!.transition!.enum!].sort()).toEqual(["none", ...TRANSITION_TYPES].sort());
    expect(Object.keys(edit.properties!.params!.properties!).sort()).toEqual([...PARAM_NAMES]);
    // Every catalog parameter converts to whole numbers in the Agent's units.
    for (const type of EFFECT_TYPES) effectParams(type).forEach((parameter, index) => {
      const source = EFFECT_CATALOG[type].params[index]!;
      expect([parameter.min * parameter.factor, parameter.max * parameter.factor], `${type}.${parameter.name}`).toEqual([source.min, source.max]);
    });
    expect(describeContract.response_schema.schema.properties!.page!.maxLength).toBe(PAGE_LIMIT);
  });

  it("stays within what Core accepts for a tool: description, schema size, nodes and depth", () => {
    for (const contract of contracts) expect(new TextEncoder().encode(contract.semantic_profile.document).byteLength, contract.contract_id).toBeLessThanOrEqual(2048);
    for (const op of OP_NAMES) expect(propose.semantic_profile.document, op).toContain(op);
    // Every field is named in the description a model reads before it has read a page.
    for (const name of FIELD_NAMES) expect(propose.semantic_profile.document, name).toMatch(new RegExp(`\\b${name}\\b`));
    // Track names are the cut's own: the description does not promise a V1.
    expect(propose.semantic_profile.document).not.toContain("V1");
    expect(propose.semantic_profile.document).not.toMatch(/[\r\n]/);
    let nodes = 0, deepest = 0;
    const walk = (node: Schema, depth: number) => {
      nodes++; deepest = Math.max(deepest, depth);
      for (const child of Object.values(node.properties ?? {})) walk(child, depth + 1);
      if (node.items) walk(node.items, depth + 1);
    };
    walk(propose.request_schema.schema, 1);
    expect(nodes).toBeLessThanOrEqual(256);
    expect(deepest).toBeLessThanOrEqual(8);
    expect(Object.keys(edit.properties!).length).toBeLessThanOrEqual(64);
    expect(JSON.stringify(propose.request_schema.schema).length).toBeLessThanOrEqual(16_384);
    expect(propose.response_schema.schema.properties!.status).toMatchObject({ const: "previewed" });
  });
});
