import { DEFAULT_SHAPE, DEFAULT_TITLE, EFFECT_CATALOG, HEX_COLOR, SHAPE_LABELS, TRANSITION_LABELS, type EffectType, type ShapeSpec, type ShapeType, type TitleSpec, type TransitionType } from "../timeline/effects";
import { keyframesOf, type AnimatedProperty } from "../timeline/keyframes";
import { clipDuration, clipEnd, clipsOnTrack, frameDuration, toFrameGrid, validateTimeline, type ClipTransform, type TimelineClip, type TimelineDocument, type TimelineMedia } from "../timeline/model";
import { addEffect, addShape, addTitle, moveClip, nearestFreeStart, newId, removeClip, removeEffect, setTrackFlags, splitClip, trimClipEnd, trimClipStart, updateClip, updateEffect, updateShape, updateTitle,
  type ClipPatch, type OperationResult } from "../timeline/operations";
import { STORAGE_LIMITS, sameCut, storedProblem } from "../timeline/storage";
import { FIELDS, MAX_EDITS, OPS, OP_NAMES, effectParams, millidegFromDeg, milliFromPct, msFromUs, usFromMs, type FieldName, type FieldSpec, type OpName } from "./fields";
import { quote, refusal, seconds } from "./text";

/** One edit as the propose contract carries it: an op and the fields that op takes. Values are checked before use. */
export interface AgentEdit {
  op: OpName;
  clip?: string; track?: string; as?: string; at_ms?: number[]; every_ms?: number; from_ms?: number; to_ms?: number; close_gap?: boolean;
  start_ms?: number; end_ms?: number; duration_ms?: number;
  text?: string; font_px?: number; color?: string; background?: string; align?: TitleSpec["align"]; position_pct?: number; weight?: TitleSpec["weight"];
  shape?: ShapeType; fill?: string; stroke?: string; stroke_px?: number; width_pct?: number; height_pct?: number; corner_pct?: number; points?: number; inner_pct?: number;
  volume_pct?: number; opacity_pct?: number; fade_in_ms?: number; fade_out_ms?: number; transition?: "none" | TransitionType; transition_ms?: number;
  x_pct?: number; y_pct?: number; scale_pct?: number; rotation_deg?: number;
  effect?: EffectType; enabled?: boolean; params?: Record<string, number>;
  hidden?: boolean; muted?: boolean; locked?: boolean;
}
/** The staged cut with one line per edit saying what it does, or the correction the Agent gets instead. */
export type EditOutcome = { ok: true; staged: TimelineDocument; lines: string[] } | { ok: false; reason: string };

interface State { doc: TimelineDocument; aliases: Map<string, string> }
/** An edit that cannot be staged; its message tells the Agent what to send instead. */
class Refusal extends Error {}
const fail = (text: string): never => { throw new Refusal(text); };
const has = (edit: AgentEdit, ...names: FieldName[]) => names.some((name) => edit[name] !== undefined);
const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null && !Array.isArray(value);
/** Times in the unit the Agent sends, for corrections; the lines people read use seconds. */
const ms = (time_us: number) => `${msFromUs(time_us)} ms`;
const grid = (doc: TimelineDocument, time_ms: number) => toFrameGrid(usFromMs(time_ms), doc.settings);
/** Where the clips of a track start and end, in the cut's own unit. Media rarely ends on a frame, so these edges are often between frames. */
const edgesOn = (doc: TimelineDocument, track: number, except?: string) => clipsOnTrack(doc, track).filter((clip) => clip.id !== except).flatMap((clip) => [clip.start_us, clipEnd(clip)]);
/**
 * A time the Agent sent. When it is an edge as the page shows it (rounded to a millisecond), it means that edge
 * exactly; otherwise it snaps to a frame. Without this, an edge sent back would land up to a frame beside the real
 * one and leave a gap or an overlap too small to see and large enough to drop a frame.
 */
function timeAt(doc: TimelineDocument, time_ms: number, edges: readonly number[]): number {
  const wanted = usFromMs(time_ms);
  const named = edges.filter((edge) => msFromUs(edge) === time_ms);
  return named.length ? named.reduce((best, edge) => Math.abs(edge - wanted) < Math.abs(best - wanted) ? edge : best) : toFrameGrid(wanted, doc.settings);
}
const mediaOf = (doc: TimelineDocument, clip: TimelineClip): TimelineMedia | undefined => doc.media.find((item) => item.id === clip.media_id);
const trackName = (doc: TimelineDocument, track: number) => doc.tracks[track]?.name ?? `track ${track + 1}`;
const named = (doc: TimelineDocument, clip: TimelineClip) => `${quote(mediaOf(doc, clip)?.name ?? "clip")} on ${trackName(doc, clip.track)}`;
const trackNames = (doc: TimelineDocument, kind?: "video" | "audio") => doc.tracks.filter((track) => !kind || track.kind === kind).map((track) => track.name).join(", ");

/** A pure operation's result, or its own reason as the correction. */
function done(result: OperationResult): Extract<OperationResult, { ok: true }> {
  if (result.ok) return result;
  return fail(/ is locked\.$/.test(result.reason) ? `${result.reason} Ask the person before unlocking a track.` : result.reason);
}
function clipRef(state: State, reference: string): TimelineClip {
  const id = state.aliases.get(reference) ?? reference;
  const clip = state.doc.clips.find((item) => item.id === id);
  if (clip) return clip;
  const known = [...state.aliases].filter(([, target]) => state.doc.clips.some((item) => item.id === target)).map(([name]) => name);
  return fail(`there is no clip ${quote(reference, 64)}. Use a clip id exactly as describe lists it${known.length ? `, or one of the names set with as: ${known.slice(0, 8).join(", ")}` : ""}.`);
}
function trackRef(doc: TimelineDocument, reference: string): number {
  const wanted = reference.trim().toLowerCase();
  const matches = doc.tracks.flatMap((track, index) => track.name.trim().toLowerCase() === wanted ? [index] : []);
  if (matches.length === 1) return matches[0]!;
  return fail(matches.length ? `${matches.length} tracks are named ${quote(reference)}; address their clips by id.` : `there is no track ${quote(reference)}. Tracks: ${trackNames(doc)}.`);
}
function videoTrack(doc: TimelineDocument, track: number, what: string): void {
  if (doc.tracks[track]?.kind !== "video") fail(`${what} go on a video track: ${trackNames(doc, "video")}.`);
}
/** Names a clip an edit created so later edits in the same list can address it. */
function alias(state: State, name: string, id: string): void {
  if (state.aliases.has(name) || state.doc.clips.some((clip) => clip.id === name && clip.id !== id)) fail(`the name ${quote(name)} is already taken; choose another for as.`);
  state.aliases.set(name, id);
}

function fieldProblem(name: FieldName, value: unknown): string | null {
  const spec: FieldSpec = FIELDS[name];
  const whole = (item: unknown, min: number, max: number) => typeof item === "number" && Number.isSafeInteger(item) && item >= min && item <= max;
  switch (spec.kind) {
    case "int": return whole(value, spec.min, spec.max) ? null : `must be a whole number from ${spec.min} to ${spec.max}`;
    case "ints": return Array.isArray(value) && value.length >= 1 && value.length <= spec.items && value.every((item) => whole(item, spec.min, spec.max)) ? null
      : `must list 1 to ${spec.items} whole numbers from ${spec.min} to ${spec.max}`;
    case "text": return typeof value === "string" && value.trim().length > 0 && value.length <= spec.max ? null : `must be text of 1 to ${spec.max} characters`;
    case "choice": return typeof value === "string" && spec.values.includes(value) ? null : `must be one of ${spec.values.join(", ")}`;
    case "color": return typeof value === "string" && (HEX_COLOR.test(value) || (spec.none && value === "none")) ? null : `must be a colour like #1a2b3c${spec.none ? " or the word none" : ""}`;
    case "flag": return typeof value === "boolean" ? null : "must be true or false";
    case "params": return isRecord(value) ? null : "must be an object of parameter names and whole numbers";
  }
}
/** What an op needs beyond well-formed fields; null when the edit is complete. */
const COMPLETE: Record<OpName, (edit: AgentEdit) => string | null> = {
  split: (edit) => has(edit, "clip") === has(edit, "track") ? "give clip or track, one of the two" : has(edit, "at_ms") === has(edit, "every_ms") ? "give at_ms or every_ms, one of the two"
    : has(edit, "as") && !has(edit, "clip") ? "as names the pieces of one clip, so it needs clip" : null,
  trim: (edit) => !has(edit, "clip") ? "needs clip" : !has(edit, "start_ms", "end_ms", "duration_ms") ? "give start_ms, end_ms or duration_ms"
    : has(edit, "end_ms") && has(edit, "duration_ms") ? "give end_ms or duration_ms, not both" : null,
  move: (edit) => !has(edit, "clip") ? "needs clip" : !has(edit, "start_ms", "track") ? "give start_ms, track or both" : null,
  remove: (edit) => has(edit, "clip") === has(edit, "track") ? "give clip, or track with from_ms and to_ms"
    : has(edit, "clip") ? (has(edit, "from_ms", "to_ms") ? "from_ms and to_ms go with track, not with clip" : null)
    : !(has(edit, "from_ms") && has(edit, "to_ms")) ? "track needs from_ms and to_ms" : (edit.to_ms as number) <= (edit.from_ms as number) ? "to_ms must be after from_ms" : null,
  add_title: (edit) => !(has(edit, "text") && has(edit, "start_ms")) ? "needs text and start_ms" : lookProblem(edit),
  add_shape: (edit) => !(has(edit, "shape") && has(edit, "start_ms")) ? "needs shape and start_ms" : lookProblem(edit),
  set_clip: (edit) => !has(edit, "clip") ? "needs clip" : Object.keys(edit).filter((name) => edit[name as FieldName] !== undefined).length < 3 ? "give at least one field to set" : lookProblem(edit),
  set_title: (edit) => !has(edit, "clip") ? "needs clip" : Object.keys(edit).filter((name) => edit[name as FieldName] !== undefined).length < 3 ? "give at least one field to set" : null,
  set_shape: (edit) => !has(edit, "clip") ? "needs clip" : Object.keys(edit).filter((name) => edit[name as FieldName] !== undefined).length < 3 ? "give at least one field to set" : null,
  set_effect: (edit) => !(has(edit, "clip") && has(edit, "effect")) ? "needs clip and effect" : paramsProblem(edit),
  remove_effect: (edit) => !(has(edit, "clip") && has(edit, "effect")) ? "needs clip and effect" : null,
  set_track: (edit) => !has(edit, "track") ? "needs track" : !has(edit, "hidden", "muted", "locked") ? "give hidden, muted or locked" : null,
};
function lookProblem(edit: AgentEdit): string | null {
  return edit.transition === "none" && has(edit, "transition_ms") ? "transition none takes no transition_ms" : null;
}
function paramsProblem(edit: AgentEdit): string | null {
  if (!edit.params) return null;
  const known = effectParams(edit.effect!);
  const list = () => known.map((parameter) => `${parameter.name} ${parameter.min}..${parameter.max}`).join(", ");
  for (const [name, value] of Object.entries(edit.params)) {
    if (value === null || value === undefined) continue;
    const parameter = known.find((item) => item.name === name);
    if (!parameter) return `${edit.effect} has no parameter ${quote(name)}. Its parameters: ${list()}`;
    if (typeof value !== "number" || !Number.isSafeInteger(value) || value < parameter.min || value > parameter.max) return `${name} must be a whole number from ${parameter.min} to ${parameter.max}`;
  }
  return null;
}
/** Reads the request strictly. Several unrelated mistakes come back together, so one correction round can fix them all. */
function readEdits(request: unknown): { edits: AgentEdit[] } | { problems: string[] } {
  const list = isRecord(request) ? request.edits : undefined;
  if (!Array.isArray(list) || !list.length) return { problems: ['Send {"edits": [...]} with at least one edit.'] };
  if (list.length > MAX_EDITS) return { problems: [`One proposal carries at most ${MAX_EDITS} edits; this one has ${list.length}.`] };
  const problems: string[] = [];
  const edits: AgentEdit[] = [];
  list.forEach((raw, index) => {
    const at = `Edit ${index + 1}`;
    const op = isRecord(raw) ? raw.op : undefined;
    if (!isRecord(raw) || typeof op !== "string" || !OP_NAMES.includes(op as OpName)) { problems.push(`${at}: unknown op${typeof op === "string" ? ` ${quote(op)}` : ""}. Ops: ${OP_NAMES.join(", ")}.`); return; }
    const allowed: readonly string[] = OPS[op as OpName].fields;
    const edit: AgentEdit = { op: op as OpName };
    let sound = true;
    for (const [name, value] of Object.entries(raw)) {
      // A null says "not given", which is how some models leave a field out.
      if (name === "op" || value === null || value === undefined) continue;
      if (!allowed.includes(name)) { sound = false; problems.push(`${at} (${op}): ${quote(name)} is not a field of ${op}. Its fields: ${allowed.join(", ")}.`); continue; }
      const problem = fieldProblem(name as FieldName, value);
      if (problem) { sound = false; problems.push(`${at} (${op}): ${name} ${problem}.`); continue; }
      (edit as unknown as Record<string, unknown>)[name] = value;
    }
    if (!sound) return;
    const incomplete = COMPLETE[op as OpName](edit);
    if (incomplete) problems.push(`${at} (${op}): ${incomplete}.`); else edits.push(edit);
  });
  return problems.length ? { problems } : { edits };
}

function timesText(times: readonly number[]): string {
  const shown = times.slice(0, 6).map(seconds).join(", ");
  return times.length > 6 ? `${shown} and ${times.length - 6} more` : shown;
}
function split(state: State, edit: AgentEdit): string {
  const doc = state.doc;
  const frame = frameDuration(doc.settings);
  const track = edit.track !== undefined ? trackRef(doc, edit.track) : -1;
  const byTrack = track !== -1;
  const targets = byTrack ? clipsOnTrack(doc, track) : [clipRef(state, edit.clip!)];
  if (!targets.length) fail(`${trackName(doc, track)} has no clips to split.`);
  if (edit.every_ms !== undefined && usFromMs(edit.every_ms) < frame) fail(`every_ms must be at least one frame, ${Math.ceil(frame / 1000)} ms at this frame rate.`);
  const edges = targets.flatMap((clip) => [clip.start_us, clipEnd(clip)]);
  const wanted = edit.at_ms ? [...new Set(edit.at_ms.map((value) => timeAt(doc, value, edges)))].sort((left, right) => left - right) : null;
  // A time on an edge cuts nothing and is passed over; a time where no clip is means the Agent has the cut wrong.
  const astray = wanted?.find((time) => !edges.includes(time) && !targets.some((clip) => time > clip.start_us && time < clipEnd(clip)));
  if (astray !== undefined) {
    fail(byTrack ? `no clip on ${trackName(doc, track)} is at ${ms(astray)}; cut times must fall inside a clip.` : `${ms(astray)} is outside this clip, which runs from ${ms(targets[0]!.start_us)} to ${ms(clipEnd(targets[0]!))}.`);
  }
  const plan = targets.map((clip) => {
    const end = clipEnd(clip);
    // A cut leaves at least one frame on each side; nearer an edge than that it cuts nothing.
    const inside = (time: number) => time - clip.start_us >= frame && end - time >= frame;
    if (wanted) return { clip, times: wanted.filter(inside) };
    const every = usFromMs(edit.every_ms!);
    const origin = byTrack ? 0 : clip.start_us;
    const times: number[] = [];
    for (let step = Math.max(1, Math.floor((clip.start_us - origin) / every)); times.length <= STORAGE_LIMITS.clips; step++) {
      const time = toFrameGrid(origin + step * every, doc.settings);
      if (time >= end) break;
      if (inside(time) && time !== times[times.length - 1]) times.push(time);
    }
    return { clip, times };
  });
  const cuts = plan.reduce((total, item) => total + item.times.length, 0);
  if (!cuts) fail(byTrack ? `no clip on ${trackName(doc, track)} is cut by those times; a cut needs a frame of the clip on each side.` : `those times fall on the clip's own edges; it runs from ${ms(targets[0]!.start_us)} to ${ms(clipEnd(targets[0]!))}.`);
  // Counting stops just past the limit, so the number of cuts asked for is not known here; the limit is.
  if (doc.clips.length + cuts > STORAGE_LIMITS.clips) fail(`that makes more clips than a cut holds (${STORAGE_LIMITS.clips} at most). Use fewer cuts.`);
  let next = doc;
  const pieces: string[] = [];
  const all: number[] = [];
  for (const { clip, times } of plan) {
    let current = clip.id;
    for (const time of times) { const result = done(splitClip(next, current, time)); next = result.document; pieces.push(current); current = result.clipId!; }
    pieces.push(current);
    all.push(...times);
  }
  state.doc = next;
  if (edit.as) pieces.forEach((id, index) => alias(state, `${edit.as}${index + 1}`, id));
  const where = [...new Set(all)].sort((left, right) => left - right);
  const cutClips = plan.filter((item) => item.times.length).length;
  return byTrack && cutClips > 1 ? `Split ${cutClips} clips on ${trackName(doc, track)} into ${cutClips + cuts} at ${timesText(where)}` : `Split ${named(doc, plan.find((item) => item.times.length)!.clip)} into ${cuts + 1} clips at ${timesText(where)}`;
}

function trim(state: State, edit: AgentEdit): string {
  const id = clipRef(state, edit.clip!).id;
  const current = () => state.doc.clips.find((item) => item.id === id)!;
  const frame = frameDuration(state.doc.settings);
  const before = current();
  const edges = edgesOn(state.doc, before.track);
  const wantedStart = edit.start_ms !== undefined ? timeAt(state.doc, edit.start_ms, edges) : null;
  function head() {
    if (wantedStart === null) return;
    const clip = current();
    if (clipEnd(clip) - wantedStart < frame) fail(`start_ms must be at least one frame before the clip's end at ${ms(clipEnd(clip))}.`);
    state.doc = done(trimClipStart(state.doc, id, wantedStart)).document;
    const got = current().start_us;
    if (Math.abs(got - wantedStart) >= frame) fail(`this clip can start at ${ms(got)} at the earliest: ${clipsOnTrack(state.doc, clip.track).some((item) => item.id !== id && clipEnd(item) === got) ? "the clip before it ends there" : "its media begins there"}.`);
  }
  function tail() {
    if (edit.end_ms === undefined && edit.duration_ms === undefined) return;
    const clip = current();
    // A length equal to the one the page shows keeps the end where it is; any other end is a whole frame.
    const wanted = edit.end_ms !== undefined ? timeAt(state.doc, edit.end_ms, edges)
      : msFromUs(clipDuration(clip)) === edit.duration_ms ? clipEnd(clip) : Math.max(Math.ceil((clip.start_us + frame) / frame) * frame, toFrameGrid(clip.start_us + usFromMs(edit.duration_ms!), state.doc.settings));
    if (wanted - clip.start_us < frame) fail(`the clip must keep at least one frame after its start at ${ms(clip.start_us)}.`);
    state.doc = done(trimClipEnd(state.doc, id, wanted)).document;
    const got = clipEnd(current());
    if (Math.abs(got - wanted) >= frame) fail(`this clip can end at ${ms(got)} at the latest: ${clipsOnTrack(state.doc, clip.track).some((item) => item.id !== id && item.start_us === got) ? "the next clip starts there" : "its media ends there"}.`);
    if (got - clip.start_us < frame) fail(`the clip must keep at least one frame after its start at ${ms(clip.start_us)}.`);
  }
  // A start at or past the present end is only possible once the end has moved out.
  if (wantedStart !== null && clipEnd(before) - wantedStart < frame) { tail(); head(); } else { head(); tail(); }
  const clip = current();
  return `Trim ${named(state.doc, clip)} to run from ${seconds(clip.start_us)} to ${seconds(clipEnd(clip))}`;
}

function move(state: State, edit: AgentEdit): string {
  const doc = state.doc;
  const clip = clipRef(state, edit.clip!);
  const track = edit.track !== undefined ? trackRef(doc, edit.track) : clip.track;
  const kind = doc.tracks[clip.track]!.kind;
  if (doc.tracks[track]!.kind !== kind) fail(`this clip stays on ${kind === "video" ? "a video" : "an audio"} track: ${trackNames(doc, kind)}.`);
  const wanted = edit.start_ms !== undefined ? timeAt(doc, edit.start_ms, edgesOn(doc, track, clip.id)) : clip.start_us;
  state.doc = done(moveClip(doc, clip.id, wanted, track)).document;
  const moved = state.doc.clips.find((item) => item.id === clip.id)!;
  if (Math.abs(moved.start_us - wanted) >= frameDuration(doc.settings)) {
    fail(`${trackName(doc, track)} is occupied at ${ms(wanted)} for this clip's ${ms(clipDuration(clip))}. The nearest free start is ${ms(moved.start_us)}; use it, another start or another track.`);
  }
  return `Move ${named(doc, clip)} to ${trackName(doc, track)} at ${seconds(moved.start_us)}`;
}

/**
 * Pulls the clips of a track that start at or after a time left by the length an edit has just emptied. Gaps under a
 * frame among them close too: such a gap holds no frame where a clip was dropped after another, but it can hold one
 * once the clips have moved by a length that is not whole frames, and would then show as a dropped frame.
 */
function pull(doc: TimelineDocument, track: number, from_us: number, length_us: number): TimelineDocument {
  const frame = frameDuration(doc.settings);
  const starts = new Map<string, number>();
  let previousEnd = 0;
  let closed = 0;
  for (const clip of clipsOnTrack(doc, track)) {
    if (clip.start_us < from_us) { previousEnd = clipEnd(clip); continue; }
    let start = clip.start_us - length_us - closed;
    const gap = start - previousEnd;
    if (gap !== 0 && Math.abs(gap) < frame) { closed += gap; start = previousEnd; }
    starts.set(clip.id, start);
    previousEnd = start + clipDuration(clip);
  }
  return { ...doc, clips: doc.clips.map((clip) => starts.has(clip.id) ? { ...clip, start_us: starts.get(clip.id)! } : clip) };
}
/**
 * The ends of a range to take out of a track. A clip edge less than a frame from an end becomes that end: first the
 * edge of what stays (so that what is pulled left meets it exactly, with no gap to drop a frame into and no overlap),
 * failing that the edge of what goes (so that no clip is cut into a sliver).
 */
function rangeOn(doc: TimelineDocument, track: number, from_us: number, to_us: number): [number, number] {
  const frame = frameDuration(doc.settings);
  const clips = clipsOnTrack(doc, track);
  const near = (left: number, right: number) => Math.abs(left - right) < frame;
  const staysBefore = clips.map(clipEnd).filter((edge) => near(edge, from_us));
  const goesFrom = clips.filter((clip) => near(clip.start_us, from_us) && clipEnd(clip) - from_us >= frame).map((clip) => clip.start_us);
  const from = staysBefore.length ? Math.max(...staysBefore) : goesFrom.length ? Math.min(...goesFrom) : from_us;
  const staysAfter = clips.map((clip) => clip.start_us).filter((edge) => near(edge, to_us) && edge >= from);
  const goesTo = clips.filter((clip) => near(clipEnd(clip), to_us) && to_us - clip.start_us >= frame).map(clipEnd);
  const to = staysAfter.length ? Math.min(...staysAfter) : goesTo.length ? Math.max(...goesTo) : to_us;
  return [from, to];
}
function remove(state: State, edit: AgentEdit): string {
  const doc = state.doc;
  const closing = edit.close_gap === true ? ", closing the gap" : "";
  if (edit.clip !== undefined) {
    const clip = clipRef(state, edit.clip);
    const next = done(removeClip(doc, clip.id)).document;
    // What follows takes the clip's place, up against what came before it.
    const [from, to] = rangeOn(next, clip.track, clip.start_us, clipEnd(clip));
    state.doc = closing ? pull(next, clip.track, to, to - from) : next;
    return `Remove ${named(doc, clip)} (${seconds(clip.start_us)} to ${seconds(clipEnd(clip))})${closing}`;
  }
  const track = trackRef(doc, edit.track!);
  const frame = frameDuration(doc.settings);
  const edges = edgesOn(doc, track);
  const [from, to] = rangeOn(doc, track, timeAt(doc, edit.from_ms!, edges), timeAt(doc, edit.to_ms!, edges));
  if (to - from < frame) fail("to_ms must be at least one frame after from_ms.");
  let next = doc;
  let removed = 0;
  for (const clip of clipsOnTrack(doc, track)) {
    if (clipEnd(clip) <= from || clip.start_us >= to) continue;
    let id = clip.id;
    if (clip.start_us < from) { const kept = done(splitClip(next, id, from)); next = kept.document; id = kept.clipId!; }
    if (clipEnd(clip) > to) next = done(splitClip(next, id, to)).document;
    next = done(removeClip(next, id)).document;
    removed++;
  }
  if (!removed) fail(`nothing on ${trackName(doc, track)} lies between ${ms(from)} and ${ms(to)}.`);
  state.doc = closing ? pull(next, track, to, to - from) : next;
  return `Cut ${seconds(from)} to ${seconds(to)} out of ${trackName(doc, track)}${closing}`;
}

/** Applies the look fields an edit carries to one clip and says what changed; an edit without any leaves the clip alone. */
function look(state: State, id: string, edit: AgentEdit): string[] {
  const doc = state.doc;
  const clip = doc.clips.find((item) => item.id === id)!;
  const duration = clipDuration(clip);
  const patch: ClipPatch = {};
  const transform: Partial<ClipTransform> = {};
  const parts: string[] = [];
  const still = (property: AnimatedProperty, label: string) => { if (keyframesOf(clip, property)) fail(`${label} is animated with keyframes on this clip, and the Agent cannot change keyframes.`); };
  const picture = (field: string) => { if (doc.tracks[clip.track]?.kind !== "video") fail(`${field} changes the picture, and this clip is on an audio track.`); };
  if (edit.volume_pct !== undefined) {
    if (!mediaOf(doc, clip)?.has_audio) fail("volume_pct needs a clip with sound, and this one has none.");
    still("gain_milli", "the volume");
    patch.gain_milli = milliFromPct(edit.volume_pct); parts.push(`volume ${edit.volume_pct} %`);
  }
  if (edit.opacity_pct !== undefined) { picture("opacity_pct"); still("opacity_milli", "the opacity"); patch.opacity_milli = milliFromPct(edit.opacity_pct); parts.push(`opacity ${edit.opacity_pct} %`); }
  // The page shows a clip's length rounded to the millisecond. A fade or a transition of that many milliseconds is
  // the whole clip, though it may be a few hundred microseconds more than the clip really has.
  if (has(edit, "fade_in_ms", "fade_out_ms")) {
    let fadeIn = edit.fade_in_ms !== undefined ? usFromMs(edit.fade_in_ms) : clip.fade_in_us;
    let fadeOut = edit.fade_out_ms !== undefined ? usFromMs(edit.fade_out_ms) : clip.fade_out_us;
    const over = fadeIn + fadeOut - duration;
    if (over >= 1000) fail(`this clip is ${ms(duration)} long, so fade_in_ms and fade_out_ms together may be at most ${msFromUs(duration)}.`);
    if (over > 0) { if (edit.fade_out_ms !== undefined && fadeOut >= over) fadeOut -= over; else fadeIn -= over; }
    if (edit.fade_in_ms !== undefined || fadeIn !== clip.fade_in_us) patch.fade_in_us = fadeIn;
    if (edit.fade_out_ms !== undefined || fadeOut !== clip.fade_out_us) patch.fade_out_us = fadeOut;
    if (edit.fade_in_ms !== undefined) parts.push(fadeIn ? `fade in ${seconds(fadeIn)}` : "no fade in");
    if (edit.fade_out_ms !== undefined) parts.push(fadeOut ? `fade out ${seconds(fadeOut)}` : "no fade out");
  }
  if (has(edit, "transition", "transition_ms")) {
    picture("transition");
    if (edit.transition === "none") { patch.transition_in = null; parts.push("no transition"); }
    else {
      const type = edit.transition ?? clip.transition_in?.type;
      if (!type) return fail("transition_ms needs a transition; give transition too.");
      const asked = edit.transition_ms !== undefined ? usFromMs(edit.transition_ms) : clip.transition_in?.duration_us ?? Math.min(1_000_000, duration);
      if (asked - duration >= 1000) fail(`this clip is ${ms(duration)} long, so transition_ms may be at most ${msFromUs(duration)}.`);
      const length = Math.min(asked, duration);
      patch.transition_in = { type, duration_us: length }; parts.push(`${TRANSITION_LABELS[type].toLowerCase()} for ${seconds(length)}`);
    }
  }
  if (edit.x_pct !== undefined) { picture("x_pct"); still("x_milli", "the horizontal position"); transform.x_milli = milliFromPct(edit.x_pct); }
  if (edit.y_pct !== undefined) { picture("y_pct"); still("y_milli", "the vertical position"); transform.y_milli = milliFromPct(edit.y_pct); }
  if (has(edit, "x_pct", "y_pct")) parts.push(`offset ${edit.x_pct ?? Math.round(clip.transform.x_milli / 10)} %, ${edit.y_pct ?? Math.round(clip.transform.y_milli / 10)} %`);
  if (edit.scale_pct !== undefined) { picture("scale_pct"); still("scale_milli", "the scale"); transform.scale_milli = milliFromPct(edit.scale_pct); parts.push(`scale ${edit.scale_pct} %`); }
  // A full turn is no turn: the line says what the clip ends up with.
  if (edit.rotation_deg !== undefined) { picture("rotation_deg"); still("rotation_millideg", "the rotation"); transform.rotation_millideg = millidegFromDeg(edit.rotation_deg) % 360_000; parts.push(`rotation ${edit.rotation_deg % 360} deg`); }
  if (Object.keys(transform).length) patch.transform = transform;
  if (parts.length) state.doc = done(updateClip(doc, id, patch)).document;
  return parts;
}
function setClip(state: State, edit: AgentEdit): string {
  const clip = clipRef(state, edit.clip!);
  return `Set ${named(state.doc, clip)}: ${look(state, clip.id, edit).join(", ")}`;
}

/** A colour field's value: the word none means no colour. */
const colour = (value: string) => value === "none" ? null : value.toLowerCase();
function titleLook(edit: AgentEdit): { patch: Partial<TitleSpec>; parts: string[] } {
  const patch: Partial<TitleSpec> = {};
  const parts: string[] = [];
  if (edit.font_px !== undefined) { patch.font_px = edit.font_px; parts.push(`${edit.font_px} px`); }
  if (edit.color !== undefined) { patch.color = edit.color.toLowerCase(); parts.push(`colour ${patch.color}`); }
  if (edit.background !== undefined) { patch.background = colour(edit.background); parts.push(patch.background ? `background ${patch.background}` : "no background"); }
  if (edit.align !== undefined) { patch.align = edit.align; parts.push(`aligned ${edit.align}`); }
  if (edit.position_pct !== undefined) { patch.y_milli = milliFromPct(edit.position_pct); parts.push(`${edit.position_pct} % from the top`); }
  if (edit.weight !== undefined) { patch.weight = edit.weight; parts.push(edit.weight === "bold" ? "bold" : "normal weight"); }
  return { patch, parts };
}
function shapeLook(edit: AgentEdit): { patch: Partial<ShapeSpec>; parts: string[] } {
  const patch: Partial<ShapeSpec> = {};
  const parts: string[] = [];
  if (edit.fill !== undefined) { patch.fill = colour(edit.fill); parts.push(patch.fill ? `fill ${patch.fill}` : "no fill"); }
  if (edit.stroke !== undefined) { patch.stroke = colour(edit.stroke); parts.push(patch.stroke ? `stroke ${patch.stroke}` : "no stroke"); }
  if (edit.stroke_px !== undefined) { patch.stroke_px = edit.stroke_px; parts.push(`stroke ${edit.stroke_px} px`); }
  if (edit.width_pct !== undefined) { patch.width_milli = milliFromPct(edit.width_pct); parts.push(`${edit.width_pct} % wide`); }
  if (edit.height_pct !== undefined) { patch.height_milli = milliFromPct(edit.height_pct); parts.push(`${edit.height_pct} % high`); }
  if (edit.corner_pct !== undefined) { patch.radius_milli = milliFromPct(edit.corner_pct); parts.push(`corners ${edit.corner_pct} %`); }
  if (edit.points !== undefined) { patch.points = edit.points; parts.push(`${edit.points} points`); }
  if (edit.inner_pct !== undefined) { patch.inner_milli = milliFromPct(edit.inner_pct); parts.push(`inner radius ${edit.inner_pct} %`); }
  return { patch, parts };
}
/**
 * Where a new title or shape goes: the named video track, or the topmost one that is unlocked, shown and free for the
 * span. A start counts as free when the timeline would place the clip within a frame of it, as it does beside a clip
 * that ends between frames.
 */
function placement(state: State, edit: AgentEdit, what: string): { track: number; start: number; length: number } {
  const doc = state.doc;
  const frame = frameDuration(doc.settings);
  const length = Math.max(frame, toFrameGrid(edit.duration_ms !== undefined ? usFromMs(edit.duration_ms) : 5_000_000, doc.settings));
  const startOn = (track: number) => timeAt(doc, edit.start_ms!, edgesOn(doc, track));
  if (edit.track !== undefined) { const track = trackRef(doc, edit.track); videoTrack(doc, track, what); return { track, start: startOn(track), length }; }
  const usable = doc.tracks.flatMap((track, index) => track.kind === "video" && track.locked !== true && track.hidden !== true ? [index] : []);
  for (const track of usable) {
    const start = startOn(track);
    const room = nearestFreeStart(doc, track, toFrameGrid(start, doc.settings), length);
    if (room !== null && Math.abs(room - start) < frame) return { track, start, length };
  }
  const top = usable[0];
  const room = top === undefined ? null : nearestFreeStart(doc, top, grid(doc, edit.start_ms!), length);
  return fail(`no unlocked, shown video track is free at ${edit.start_ms} ms for ${ms(length)}.${top === undefined || room === null ? "" : ` ${trackName(doc, top)} is free from ${ms(room)}.`}`);
}
/** A new clip must land where the Agent asked: the timeline would move it to the nearest free spot without saying so. */
function placed(state: State, result: OperationResult, wanted: { track: number; start: number; length: number }): TimelineClip {
  const added = done(result);
  const clip = added.document.clips.find((item) => item.id === added.clipId)!;
  if (Math.abs(clip.start_us - wanted.start) >= frameDuration(state.doc.settings)) {
    fail(`${trackName(state.doc, wanted.track)} is occupied at ${ms(wanted.start)} for ${ms(wanted.length)}. The nearest free start is ${ms(clip.start_us)}; use it, another start or another video track.`);
  }
  state.doc = added.document;
  return clip;
}
function addTitleEdit(state: State, edit: AgentEdit): string {
  const wanted = placement(state, edit, "Titles");
  const { patch, parts } = titleLook(edit);
  const clip = placed(state, addTitle(state.doc, { ...DEFAULT_TITLE, ...patch, text: edit.text! }, wanted.track, wanted.start, wanted.length), wanted);
  if (edit.as) alias(state, edit.as, clip.id);
  const details = [...parts, ...look(state, clip.id, edit)];
  return `Add the title ${quote(edit.text!)} on ${trackName(state.doc, clip.track)} at ${seconds(clip.start_us)} for ${seconds(clipDuration(clip))}${details.length ? `: ${details.join(", ")}` : ""}`;
}
function addShapeEdit(state: State, edit: AgentEdit): string {
  const wanted = placement(state, edit, "Shapes");
  const { patch, parts } = shapeLook(edit);
  const clip = placed(state, addShape(state.doc, { ...DEFAULT_SHAPE, ...patch, type: edit.shape! }, wanted.track, wanted.start, wanted.length), wanted);
  if (edit.as) alias(state, edit.as, clip.id);
  const details = [...parts, ...look(state, clip.id, edit)];
  return `Add a ${SHAPE_LABELS[edit.shape!].toLowerCase()} on ${trackName(state.doc, clip.track)} at ${seconds(clip.start_us)} for ${seconds(clipDuration(clip))}${details.length ? `: ${details.join(", ")}` : ""}`;
}
/**
 * A title's text and look, and a shape's, live in a media entry that the pieces of a cut clip share. An edit names one
 * clip, so that clip gets an entry of its own first and the other pieces keep theirs.
 */
function ownMedia(state: State, clip: TimelineClip): string {
  const doc = state.doc;
  const media = mediaOf(doc, clip)!;
  if (doc.clips.filter((item) => item.media_id === media.id).length < 2) return media.id;
  const id = newId(media.kind === "shape" ? "shape" : "title");
  const copy: TimelineMedia = { ...media, id, ...(media.title ? { title: { ...media.title } } : {}), ...(media.shape ? { shape: { ...media.shape } } : {}) };
  state.doc = { ...doc, media: [...doc.media, copy], clips: doc.clips.map((item) => item.id === clip.id ? { ...item, media_id: id } : item) };
  return id;
}
function setTitle(state: State, edit: AgentEdit): string {
  const clip = clipRef(state, edit.clip!);
  if (mediaOf(state.doc, clip)?.kind !== "title") fail("this clip is not a title; set_title changes titles only.");
  const { patch, parts } = titleLook(edit);
  if (edit.text !== undefined) { patch.text = edit.text; parts.unshift(`text ${quote(edit.text)}`); }
  const label = named(state.doc, clip);
  const media = ownMedia(state, clip);
  state.doc = done(updateTitle(state.doc, media, patch)).document;
  return `Change the title ${label}: ${parts.join(", ")}`;
}
function setShape(state: State, edit: AgentEdit): string {
  const clip = clipRef(state, edit.clip!);
  if (mediaOf(state.doc, clip)?.kind !== "shape") fail("this clip is not a shape; set_shape changes shapes only.");
  const { patch, parts } = shapeLook(edit);
  if (edit.shape !== undefined) { patch.type = edit.shape; parts.unshift(SHAPE_LABELS[edit.shape].toLowerCase()); }
  const label = named(state.doc, clip);
  const media = ownMedia(state, clip);
  state.doc = done(updateShape(state.doc, media, patch)).document;
  return `Change the shape ${label}: ${parts.join(", ")}`;
}

function setEffect(state: State, edit: AgentEdit): string {
  const clip = clipRef(state, edit.clip!);
  const type = edit.effect!;
  if (state.doc.tracks[clip.track]?.kind !== "video") fail("effects change the picture, and this clip is on an audio track.");
  let effect = clip.effects.find((item) => item.type === type);
  const added = !effect;
  if (!effect) {
    state.doc = done(addEffect(state.doc, clip.id, type)).document;
    const effects = state.doc.clips.find((item) => item.id === clip.id)!.effects;
    effect = effects[effects.length - 1]!;
  }
  const known = effectParams(type);
  const params: Record<string, number> = {};
  const parts: string[] = [];
  for (const [name, value] of Object.entries(edit.params ?? {})) {
    if (value === null || value === undefined) continue;
    const parameter = known.find((item) => item.name === name)!;
    params[parameter.key] = value * parameter.factor;
    parts.push(`${parameter.label.toLowerCase()} ${value}${name.endsWith("_pct") ? " %" : name.endsWith("_px") ? " px" : name.endsWith("_deg") ? " deg" : ""}`);
  }
  if (edit.enabled !== undefined && edit.enabled !== effect.enabled) parts.push(edit.enabled ? "turned on" : "turned off");
  if (!added && !parts.length) fail(`this clip already has ${type}; give enabled or params to change it.`);
  state.doc = done(updateEffect(state.doc, clip.id, effect.id, { ...(edit.enabled !== undefined ? { enabled: edit.enabled } : {}), params })).document;
  return `${added ? "Add" : "Change"} ${EFFECT_CATALOG[type].label.toLowerCase()} on ${named(state.doc, clip)}${parts.length ? `: ${parts.join(", ")}` : ""}`;
}
function removeEffectEdit(state: State, edit: AgentEdit): string {
  const clip = clipRef(state, edit.clip!);
  const matching = clip.effects.filter((item) => item.type === edit.effect);
  if (!matching.length) fail(`this clip has no ${edit.effect} effect. Its effects: ${clip.effects.map((item) => item.type).join(", ") || "none"}.`);
  for (const effect of matching) state.doc = done(removeEffect(state.doc, clip.id, effect.id)).document;
  return `Remove ${EFFECT_CATALOG[edit.effect!].label.toLowerCase()} from ${named(state.doc, clip)}`;
}
function setTrack(state: State, edit: AgentEdit): string {
  const doc = state.doc;
  const track = trackRef(doc, edit.track!);
  const name = trackName(doc, track);
  if (edit.hidden !== undefined && doc.tracks[track]!.kind !== "video") fail(`${name} is an audio track and cannot be hidden; use muted.`);
  const patch = { ...(edit.hidden !== undefined ? { hidden: edit.hidden } : {}), ...(edit.muted !== undefined ? { muted: edit.muted } : {}), ...(edit.locked !== undefined ? { locked: edit.locked } : {}) };
  state.doc = done(setTrackFlags(doc, track, patch)).document;
  const parts = [...(edit.hidden !== undefined ? [edit.hidden ? "Hide" : "Show"] : []), ...(edit.muted !== undefined ? [edit.muted ? "Mute" : "Unmute"] : []), ...(edit.locked !== undefined ? [edit.locked ? "Lock" : "Unlock"] : [])];
  return `${parts.join(" and ").replace(/ and ([A-Z])/g, (_, letter: string) => ` and ${letter.toLowerCase()}`)} ${name}`;
}
const APPLY: Record<OpName, (state: State, edit: AgentEdit) => string> = {
  split, trim, move, remove, add_title: addTitleEdit, add_shape: addShapeEdit, set_clip: setClip, set_title: setTitle, set_shape: setShape,
  set_effect: setEffect, remove_effect: removeEffectEdit, set_track: setTrack,
};

/**
 * Stages a list of edits on a copy of the cut. Edits run in order with the timeline's own operations; the first one
 * that cannot be honoured exactly as asked stops the list with a correction, because a silently adjusted edit would
 * leave the Agent describing a cut the person does not have. Nothing here touches the open cut.
 */
export function stageEdits(base: TimelineDocument, request: unknown): EditOutcome {
  const read = readEdits(request);
  if ("problems" in read) return { ok: false, reason: refusal(read.problems) };
  const state: State = { doc: base, aliases: new Map() };
  const lines: string[] = [];
  // A cut that is already unsound in some way is not held against the edits; a new fault is, and names its edit.
  const before = validateTimeline(base);
  for (const [index, edit] of read.edits.entries()) {
    try {
      lines.push(APPLY[edit.op](state, edit));
      const fault = validateTimeline(state.doc);
      if (fault && fault !== before) fail(`this would leave a cut that cannot be kept: ${fault}`);
    }
    catch (error) {
      if (!(error instanceof Refusal)) throw error;
      const earlier = index > 1 ? ` Edits 1 to ${index} were fine` : index === 1 ? " Edit 1 was fine" : "";
      return { ok: false, reason: refusal([`Edit ${index + 1} (${edit.op}): ${error.message}${earlier ? `${earlier}; send the whole list again with this one corrected.` : ""}`]) };
    }
  }
  if (sameCut(state.doc, base)) return { ok: false, reason: refusal(["These edits leave the cut as it is, so there is nothing to preview."]) };
  // The cut must stay one the person can save; a cut that already could not be saved is not the proposal's fault.
  const problem = storedProblem(state.doc);
  if (problem && problem !== storedProblem(base)) return { ok: false, reason: refusal([`The edited cut could not be kept: ${problem} Use fewer or smaller edits.`]) };
  return { ok: true, staged: state.doc, lines };
}
