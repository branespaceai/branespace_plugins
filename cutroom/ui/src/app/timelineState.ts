import { createMemo, createSignal, type Accessor } from "solid-js";
import type { IsoMedia } from "../media/iso";
import type { ProgramSources } from "../media/timelinePlayer";
import { TimelineHistory } from "../timeline/history";
import { clipDuration, emptyTimeline, frameDuration, timelineDuration, videoClipAt, type TimelineDocument, type TimelineMedia, type TimelineSettings, type TrackFlag } from "../timeline/model";
import { addClip, addEffect, addTitle, moveClip, removeClip, removeEffect, setTrackFlags, splitClip, trimClipEnd, trimClipStart, updateClip, updateEffect, updateTitle, type OperationResult } from "../timeline/operations";
import { DEFAULT_TITLE, type EffectType, type TitleSpec, type TransitionType } from "../timeline/effects";
import type { ClipEdit } from "../panels/ClipInspector";
import type { TimelineEdit } from "../panels/Timeline";

export interface SessionSource { id: string; file: File; iso: IsoMedia | null; fingerprint: string | null }

/** Timeline editing state: one history, a playhead, a selection and the edit handlers the panels call. */
export function createTimelineState(options: { sources: Accessor<SessionSource[]>; report: (text: string, error?: boolean) => void }) {
  const history = new TimelineHistory(emptyTimeline());
  const [document, setDocument] = createSignal(history.document);
  const [playhead, setPlayheadSignal] = createSignal(0);
  const [selectedClipId, setSelectedClipId] = createSignal<string | null>(null);
  const [historyState, setHistoryState] = createSignal({ canUndo: false, canRedo: false });
  let dragBase: TimelineDocument | null = null;

  const sync = () => setHistoryState({ canUndo: history.canUndo, canRedo: history.canRedo });
  function commit(next: TimelineDocument) { setDocument(history.push(next)); sync(); }
  function apply(result: OperationResult): boolean {
    if (!result.ok) { options.report(result.reason, true); return false; }
    commit(result.document);
    if (result.clipId) setSelectedClipId(result.clipId);
    return true;
  }
  const duration = createMemo(() => timelineDuration(document()));
  const settings = () => document().settings;
  function setPlayhead(time_us: number) { setPlayheadSignal(Math.max(0, Math.min(Math.max(duration(), 0), Math.round(time_us)))); }
  const programSources: ProgramSources = { media: (id) => options.sources().find((source) => source.id === id)?.iso ?? null };
  const offlineMediaIds = createMemo(() => new Set(document().media.filter((media) => !programSources.media(media.id)).map((media) => media.id)));

  function describe(source: SessionSource): TimelineMedia | null {
    const iso = source.iso;
    if (!iso) return null;
    return { id: source.id, name: source.file.name, size_bytes: source.file.size, fingerprint: source.fingerprint ?? "", duration_us: iso.duration_us,
      width: iso.video?.width ?? null, height: iso.video?.height ?? null, has_video: iso.video !== null, has_audio: iso.audio !== null };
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
    dragBase ??= document();
    const base = dragBase;
    const result = edit.kind === "move" ? moveClip(base, edit.clipId, edit.start_us, edit.track)
      : edit.kind === "trim_start" ? trimClipStart(base, edit.clipId, edit.time_us) : trimClipEnd(base, edit.clipId, edit.time_us);
    if (result.ok) setDocument(history.replace(result.document));
  }
  function commitEdit() {
    if (!dragBase) return;
    const base = dragBase; dragBase = null;
    const current = document();
    if (current === base) return;
    history.replace(base);
    commit(current);
  }
  function selectedOrUnderPlayhead(): string | null { return selectedClipId() ?? videoClipAt(document(), playhead())?.id ?? null; }
  function split() { const id = selectedOrUnderPlayhead(); if (id) apply(splitClip(document(), id, playhead())); }
  function remove() { const id = selectedClipId(); if (!id) return; if (apply(removeClip(document(), id))) setSelectedClipId(null); }
  function trimToPlayhead(edge: "start" | "end") {
    const id = selectedOrUnderPlayhead(); if (!id) return;
    apply(edge === "start" ? trimClipStart(document(), id, playhead()) : trimClipEnd(document(), id, playhead()));
  }
  function undo() { setDocument(history.undo()); sync(); setSelectedClipId(null); }
  function redo() { setDocument(history.redo()); sync(); setSelectedClipId(null); }
  function applySettings(next: Partial<TimelineSettings>) {
    const current = settings();
    const merged = { ...current, ...next };
    if (Object.keys(merged).every((key) => merged[key as keyof TimelineSettings] === current[key as keyof TimelineSettings])) return;
    commit({ ...document(), settings: merged });
  }
  function nudge(frames: number) { setPlayhead(playhead() + frames * frameDuration(settings())); }
  /** Property edits arrive as a stream while a slider moves; only the final value becomes a history entry. */
  function applyProperty(result: OperationResult, transient: boolean) {
    if (!result.ok) { options.report(result.reason, true); return; }
    if (transient) { dragBase ??= document(); setDocument(history.replace(result.document)); return; }
    if (dragBase) { const base = dragBase; dragBase = null; history.replace(base); }
    commit(result.document);
  }
  function editClip(edit: ClipEdit, transient: boolean) {
    const id = selectedClipId(); if (!id) return;
    applyProperty(updateClip(document(), id, edit), transient);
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
  function newTitle(text?: string) {
    const track = document().tracks.findIndex((item) => item.kind === "video");
    const result = addTitle(document(), { ...DEFAULT_TITLE, text: text ?? DEFAULT_TITLE.text }, Math.max(0, track), playhead());
    if (apply(result)) options.report("Added a title on " + (document().tracks[Math.max(0, track)]?.name ?? "the timeline") + ".");
  }
  const selectedClip = createMemo(() => { const id = selectedClipId(); return id ? document().clips.find((clip) => clip.id === id) ?? null : null; });
  const selectedMedia = createMemo(() => { const clip = selectedClip(); return clip ? document().media.find((media) => media.id === clip.media_id) ?? null : null; });
  const selectedOnVideoTrack = createMemo(() => { const clip = selectedClip(); return clip ? document().tracks[clip.track]?.kind === "video" : false; });

  return { document, playhead, setPlayhead, selectedClipId, setSelectedClipId, historyState, duration, offlineMediaIds, programSources,
    addSource, previewEdit, commitEdit, split, remove, trimToPlayhead, undo, redo, applySettings, nudge,
    editClip, addClipEffect, addEffectTo, setTransitionOn, setTrackFlag, editEffect, toggleEffect, removeClipEffect, editTitle, newTitle, selectedClip, selectedMedia, selectedOnVideoTrack };
}
export type TimelineState = ReturnType<typeof createTimelineState>;
