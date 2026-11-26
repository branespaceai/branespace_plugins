import { createMemo, createSignal, type Accessor } from "solid-js";
import { describeSource, type MediaSource } from "../media/source";
import { offlineMedia as offlineMediaList } from "./relink";
import type { ProgramSources } from "../media/timelinePlayer";
import { TimelineHistory } from "../timeline/history";
import { sameCut } from "../timeline/storage";
import { clipDuration, clipEnd, emptyTimeline, frameDuration, timelineDuration, toFrameGrid, trackFlag, videoClipAt, type TimelineClip, type TimelineDocument, type TimelineMedia, type TimelineSettings, type TrackFlag } from "../timeline/model";
import { addClip, addEffect, addShape, addTitle, applyClipEdit, moveClip, moveKeyframe, removeClip, removeEffect, setAnimated, setKeyframeEase, setTrackFlags, splitClip, toggleKeyframe, trimClipEnd, trimClipStart, updateClip, updateEffect, updateShape, updateTitle, type OperationResult } from "../timeline/operations";
import { PROPERTY_LABELS, keyframesOf, neighbourKeyframe, type AnimatedProperty, type Easing } from "../timeline/keyframes";
import { DEFAULT_SHAPE, DEFAULT_TITLE, SHAPE_LABELS, type EffectType, type ShapeSpec, type ShapeType, type TitleSpec, type TransitionType } from "../timeline/effects";
import type { ClipEdit } from "../panels/ClipInspector";
import type { TimelineEdit } from "../panels/Timeline";

export interface SessionSource { id: string; file: File; source: MediaSource | null; fingerprint: string | null }

/** Timeline editing state: one history, a playhead, a selection and the edit handlers the panels call. */
export function createTimelineState(options: { sources: Accessor<SessionSource[]>; report: (text: string, error?: boolean) => void }) {
  const history = new TimelineHistory(emptyTimeline());
  const [documentEpoch, setDocumentEpoch] = createSignal(0);
  const [document, setDocument] = createSignal(history.document);
  const [playhead, setPlayheadSignal] = createSignal(0);
  const [selectedClipId, setSelectedClipId] = createSignal<string | null>(null);
  const [historyState, setHistoryState] = createSignal({ canUndo: false, canRedo: false });
  /** The animated property whose keyframes the timeline shows on the selected clip; the inspector steers it. */
  const [shownProperty, setShownProperty] = createSignal<AnimatedProperty | null>(null);
  let dragBase: TimelineDocument | null = null;

  const sync = () => setHistoryState({ canUndo: history.canUndo, canRedo: history.canRedo });
  /** Why the person's own edits are refused for now (an Agent preview waits for their Apply or Discard), or null. */
  const [editLock, setEditLockSignal] = createSignal<string | null>(null);
  /**
   * Holds or frees the person's edits. An edit still in flight when the hold begins (a slider being dragged, a clip
   * mid-drag) is recorded as it stands: its final value would be refused, and an unfinished edit would otherwise sit
   * in the way of Apply and scramble the history afterwards.
   */
  function setEditLock(reason: string | null) { if (reason !== null) commitEdit(); setEditLockSignal(reason); }
  /** Whether an edit by the person must wait; says why in the status line. What the host installs (a cut, settings) is never held back. */
  function held(): boolean { const reason = editLock(); if (reason) options.report(reason, true); return reason !== null; }
  function commit(next: TimelineDocument) { setDocument(history.push(next)); sync(); }
  function apply(result: OperationResult): boolean {
    if (held()) return false;
    if (!result.ok) { options.report(result.reason, true); return false; }
    commit(result.document);
    if (result.clipId) setSelectedClipId(result.clipId);
    return true;
  }
  const duration = createMemo(() => timelineDuration(document()));
  const settings = () => document().settings;
  // The viewer may show a staged Agent preview that ends after the cut; the playhead must be able to reach all of it.
  const [previewEnd, setPreviewEndSignal] = createSignal(0);
  const playEnd = createMemo(() => Math.max(duration(), previewEnd(), 0));
  function setPlayhead(time_us: number) { setPlayheadSignal(Math.max(0, Math.min(playEnd(), Math.round(time_us)))); }
  /** Where a staged preview ends (0 when there is none). When it ends, a playhead left beyond the cut returns to the cut's end. */
  function setPreviewEnd(time_us: number) { setPreviewEndSignal(Math.max(0, Math.round(time_us))); if (playhead() > playEnd()) setPlayheadSignal(playEnd()); }
  const programSources: ProgramSources = { media: (id) => options.sources().find((source) => source.id === id)?.source ?? null };
  /** Timeline media whose file is not open in this session; titles are never offline. */
  const offlineMedia = createMemo(() => offlineMediaList(document(), programSources));
  const offlineMediaIds = createMemo(() => new Set(offlineMedia().map((media) => media.id)));

  function describe(source: SessionSource): TimelineMedia | null {
    return source.source ? describeSource(source.id, source.source, source.fingerprint ?? "") : null;
  }
  function addSource(sessionId: string, track?: number, time_us?: number): boolean {
    const source = options.sources().find((item) => item.id === sessionId);
    const media = source ? describe(source) : null;
    if (!media) { options.report("This file cannot be placed on the timeline yet.", true); return false; }
    const targetTrack = track ?? (media.has_video ? 1 : 2);
    const result = addClip(document(), media, targetTrack, time_us ?? playhead());
    if (apply(result)) options.report(`Added ${media.name} to ${document().tracks[targetTrack]?.name ?? "the timeline"}.`);
    return result.ok;
  }
  function previewEdit(edit: TimelineEdit) {
    if (held()) return;
    dragBase ??= document();
    const base = dragBase;
    const result = edit.kind === "move" ? moveClip(base, edit.clipId, edit.start_us, edit.track)
      : edit.kind === "keyframe" ? moveKeyframe(base, edit.clipId, edit.property, edit.from_us, edit.time_us)
      : edit.kind === "trim_start" ? trimClipStart(base, edit.clipId, edit.time_us) : trimClipEnd(base, edit.clipId, edit.time_us);
    if (result.ok) setDocument(history.replace(result.document));
  }
  /** Records the edit in flight, if any, as one history entry: the end of a drag, or the moment the cut is held. */
  function commitEdit() {
    if (!dragBase) return;
    const base = dragBase; dragBase = null;
    const current = document();
    if (current === base) return;
    history.replace(base);
    commit(current);
  }
  function selectedOrUnderPlayhead(): string | null { return selectedClipId() ?? videoClipAt(document(), playhead())?.id ?? null; }
  /** What Split cuts: the selected clip when the playhead is inside it, otherwise every clip under the playhead on an unlocked track. */
  function splitTargets(): TimelineClip[] {
    const current = document();
    const at = toFrameGrid(playhead(), current.settings);
    const inside = (clip: TimelineClip) => clip.start_us < at && at < clipEnd(clip);
    const selected = current.clips.find((clip) => clip.id === selectedClipId());
    if (selected && inside(selected)) return trackFlag(current, selected.track, "locked") ? [] : [selected];
    return current.clips.filter((clip) => inside(clip) && !trackFlag(current, clip.track, "locked"));
  }
  const canSplit = createMemo(() => editLock() === null && splitTargets().length > 0);
  /** Cuts at the playhead as Premiere's Add Edit does: one history entry whether one clip or every unlocked track is cut. */
  function split() {
    if (held()) return;
    const targets = splitTargets();
    if (!targets.length) { options.report("Nothing to split: put the playhead inside a clip on an unlocked track.", true); return; }
    let next = document();
    let tail: string | undefined;
    for (const clip of targets) {
      const result = splitClip(next, clip.id, playhead());
      if (!result.ok) { options.report(result.reason, true); return; }
      next = result.document; tail = result.clipId;
    }
    commit(next);
    if (targets.length === 1 && tail) setSelectedClipId(tail);
    options.report(targets.length === 1 ? "Split the clip at the playhead." : `Split ${targets.length} clips at the playhead.`);
  }
  function remove() { const id = selectedClipId(); if (!id) return; if (apply(removeClip(document(), id))) setSelectedClipId(null); }
  function trimToPlayhead(edge: "start" | "end") {
    const id = selectedOrUnderPlayhead(); if (!id) return;
    apply(edge === "start" ? trimClipStart(document(), id, playhead()) : trimClipEnd(document(), id, playhead()));
  }
  /** Installs a cut that arrived from outside the tab (a saved record). The same cut keeps the editing history; returns whether the cut changed. */
  function load(next: TimelineDocument): boolean {
    if (sameCut(document(), next)) return false;
    dragBase = null;
    setDocumentEpoch(n => n + 1);
    setDocument(history.reset(next)); sync(); setSelectedClipId(null); setPlayheadSignal(0); setShownProperty(null);
    return true;
  }
  /** Installs a cut opened from a file as an undoable step: a wrong Open is one Undo away, and no dialog is needed. */
  function openCut(next: TimelineDocument) {
    setDocumentEpoch(n => n + 1);
    dragBase = null;
    commit(next); setSelectedClipId(null); setPlayheadSignal(0); setShownProperty(null);
  }
  function undo() { if (held()) return; setDocument(history.undo()); sync(); setSelectedClipId(null); }
  function redo() { if (held()) return; setDocument(history.redo()); sync(); setSelectedClipId(null); }
  function applySettings(next: Partial<TimelineSettings>) {
    const current = settings();
    const merged = { ...current, ...next };
    if (Object.keys(merged).every((key) => merged[key as keyof TimelineSettings] === current[key as keyof TimelineSettings])) return;
    commit({ ...document(), settings: merged });
  }
  function nudge(frames: number) { setPlayhead(playhead() + frames * frameDuration(settings())); }
  /** Property edits arrive as a stream while a slider moves; only the final value becomes a history entry. */
  function applyProperty(result: OperationResult, transient: boolean) {
    if (held()) return;
    if (!result.ok) { options.report(result.reason, true); return; }
    if (transient) { dragBase ??= document(); setDocument(history.replace(result.document)); return; }
    if (dragBase) { const base = dragBase; dragBase = null; history.replace(base); }
    commit(result.document);
  }
  /** Inspector edits land at the playhead: a keyframe for animated properties, the static value otherwise. */
  function editClip(edit: ClipEdit, transient: boolean) {
    const id = selectedClipId(); if (!id) return;
    applyProperty(applyClipEdit(document(), id, edit, playhead()), transient);
  }
  /** The stopwatch: on converts the static value into a keyframe at the playhead, off keeps the value at the playhead. */
  function animateProperty(property: AnimatedProperty, animated: boolean) {
    const id = selectedClipId(); if (!id) return;
    if (!apply(setAnimated(document(), id, property, animated, playhead()))) return;
    setShownProperty(animated ? property : null);
    options.report(animated ? `${PROPERTY_LABELS[property]} animated: edits now set keyframes at the playhead.` : `${PROPERTY_LABELS[property]} keyframes removed.`);
  }
  /** The keyframe navigator: add or remove the keyframe at the playhead, or jump to the neighbouring one. */
  function keyframeAction(property: AnimatedProperty, action: "toggle" | "previous" | "next") {
    const clip = selectedClip(); if (!clip) return;
    setShownProperty(property);
    if (action === "toggle") { apply(toggleKeyframe(document(), clip.id, property, playhead())); return; }
    const frames = keyframesOf(clip, property); if (!frames) return;
    const target = neighbourKeyframe(frames, playhead() - clip.start_us, action === "next" ? 1 : -1);
    if (target) setPlayhead(clip.start_us + target.t_us);
  }
  function easeKeyframe(property: AnimatedProperty, ease: Easing) {
    const id = selectedClipId(); if (!id) return;
    setShownProperty(property);
    apply(setKeyframeEase(document(), id, property, playhead(), ease));
  }
  function addClipEffect(type: EffectType) { const id = selectedClipId(); if (id) apply(addEffect(document(), id, type)); }
  /** Applies an effect to a named clip, as a drop from the effects browser does, and selects it. */
  function addEffectTo(clipId: string, type: EffectType) { apply(addEffect(document(), clipId, type)); }
  /** Sets the incoming transition of a named clip to one second or the clip length, whichever is shorter. */
  function setTransitionOn(clipId: string, type: TransitionType) {
    const clip = document().clips.find((item) => item.id === clipId);
    if (!clip) return;
    apply(updateClip(document(), clipId, { transition_in: { type, duration_us: Math.min(1_000_000, clipDuration(clip)) } }));
  }
  function setTrackFlag(track: number, flag: TrackFlag, value: boolean) {
    if (held()) return;
    const result = setTrackFlags(document(), track, { [flag]: value });
    if (result.ok) { commit(result.document); const name = document().tracks[track]?.name ?? "Track"; options.report(`${name} ${flag === "hidden" ? (value ? "hidden" : "shown") : flag === "muted" ? (value ? "muted" : "unmuted") : (value ? "locked" : "unlocked")}.`); }
    else options.report(result.reason, true);
  }
  function editEffect(effectId: string, key: string, value: number, transient: boolean) {
    const id = selectedClipId(); if (!id) return;
    applyProperty(updateEffect(document(), id, effectId, { params: { [key]: value } }), transient);
  }
  function toggleEffect(effectId: string, enabled: boolean) { const id = selectedClipId(); if (id) apply(updateEffect(document(), id, effectId, { enabled })); }
  function removeClipEffect(effectId: string) { const id = selectedClipId(); if (id) apply(removeEffect(document(), id, effectId)); }
  function editTitle(patch: Partial<TitleSpec>, transient: boolean) {
    const id = selectedClipId(); const clip = document().clips.find((item) => item.id === id);
    if (!clip) return;
    applyProperty(updateTitle(document(), clip.media_id, patch), transient);
  }
  function editShape(patch: Partial<ShapeSpec>, transient: boolean) {
    const id = selectedClipId(); const clip = document().clips.find((item) => item.id === id);
    if (!clip) return;
    applyProperty(updateShape(document(), clip.media_id, patch), transient);
  }
  /** Adds a shape on the first video track at the playhead; the inspector's Shape group changes its kind and look. */
  function newShape(type: ShapeType = "rectangle") {
    const track = Math.max(0, document().tracks.findIndex((item) => item.kind === "video"));
    const result = addShape(document(), { ...DEFAULT_SHAPE, type }, track, playhead());
    if (apply(result)) options.report(`Added a ${SHAPE_LABELS[type].toLowerCase()} on ${document().tracks[track]?.name ?? "the timeline"}.`);
  }
  function newTitle(text?: string) {
    const track = document().tracks.findIndex((item) => item.kind === "video");
    const result = addTitle(document(), { ...DEFAULT_TITLE, text: text ?? DEFAULT_TITLE.text }, Math.max(0, track), playhead());
    if (apply(result)) options.report("Added a title on " + (document().tracks[Math.max(0, track)]?.name ?? "the timeline") + ".");
  }
  const selectedClip = createMemo(() => { const id = selectedClipId(); return id ? document().clips.find((clip) => clip.id === id) ?? null : null; });
  const selectedMedia = createMemo(() => { const clip = selectedClip(); return clip ? document().media.find((media) => media.id === clip.media_id) ?? null : null; });
  const selectedOnVideoTrack = createMemo(() => { const clip = selectedClip(); return clip ? document().tracks[clip.track]?.kind === "video" : false; });

  /** Records an Agent preview as one undo step, but only on the exact cut it was staged on and never during a drag. */
  function acceptPreview(base: TimelineDocument, next: TimelineDocument): boolean {
    if (base !== document() || dragBase) return false;
    commit(next);
    return true;
  }
  return { document, documentEpoch, acceptPreview, setPreviewEnd, editLock, setEditLock, playhead, setPlayhead, selectedClipId, setSelectedClipId, historyState, duration, offlineMediaIds, offlineMedia, programSources, shownProperty, setShownProperty,
    addSource, load, openCut, previewEdit, commitEdit, split, canSplit, remove, trimToPlayhead, undo, redo, applySettings, nudge,
    editClip, animateProperty, keyframeAction, easeKeyframe, addClipEffect, addEffectTo, setTransitionOn, setTrackFlag, editEffect, toggleEffect, removeClipEffect, editTitle, newTitle, editShape, newShape,
    selectedClip, selectedMedia, selectedOnVideoTrack };
}
export type TimelineState = ReturnType<typeof createTimelineState>;
