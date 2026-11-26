import { Button, Icon } from "@brane-uikit";
import { createMemo, createSignal, For, Show, type Accessor } from "solid-js";
import { artworkWindow, type Artwork } from "../media/artwork";
import { timecode } from "../media/time";
import { EFFECT_CATALOG, TRANSITION_LABELS, type EffectType, type TransitionType } from "../timeline/effects";
import { PROPERTY_LABELS, animatedProperties, keyframesOf, type AnimatedProperty, type Keyframe } from "../timeline/keyframes";
import { clipDuration, clipEnd, frameDuration, timelineDuration, toFrameGrid, type TimelineClip, type TimelineDocument, type TimelineMedia, type TrackFlag } from "../timeline/model";
import { snapCandidates, snapTime } from "../timeline/snapping";
import { EFFECT_DRAG_TYPE, SESSION_DRAG_TYPE, TRANSITION_DRAG_TYPE } from "./Browser";
import { FrameControls, type FrameState } from "./Frame";
import { StudioIcon } from "./icons";

export type TimelineEdit =
  | { kind: "move"; clipId: string; start_us: number; track: number }
  | { kind: "trim_start"; clipId: string; time_us: number }
  | { kind: "trim_end"; clipId: string; time_us: number }
  /** A keyframe of one property dragged in time; both times are clip-relative. */
  | { kind: "keyframe"; clipId: string; property: AnimatedProperty; from_us: number; time_us: number };
export interface TimelineProps {
  document: Accessor<TimelineDocument>;
  playhead: Accessor<number>;
  selectedClipId: Accessor<string | null>;
  offlineMediaIds: Accessor<Set<string>>;
  artwork: Accessor<Record<string, Artwork>>;
  onSeek: (time_us: number) => void;
  onSelect: (clipId: string | null) => void;
  onPreview: (edit: TimelineEdit) => void;
  onCommit: () => void;
  onDropMedia: (sessionId: string, track: number, time_us: number) => void;
  onApplyEffect: (clipId: string, type: EffectType) => void;
  onApplyTransition: (clipId: string, type: TransitionType) => void;
  onTrackFlag: (track: number, flag: TrackFlag, value: boolean) => void;
  /** The Split control: cuts at the playhead; absent when the host offers no split. */
  onSplit?: () => void;
  canSplit?: Accessor<boolean>;
  /** The animated property whose keyframes the selected clip shows; the first animated one when unset or not animated. */
  shownProperty: Accessor<AnimatedProperty | null>;
  onShowProperty: (property: AnimatedProperty) => void;
  /** Asks the app to choose a file for offline media; a clip shows the action while its media is offline. */
  onRelink?: (mediaId: string) => void;
  /**
   * Set while the Agent's preview waits: `document` is then the staged cut. Its new and changed clips and the tracks
   * whose state it changes are marked, and nothing can be edited here until the person applies or discards it.
   */
  staged?: Accessor<{ changed: ReadonlySet<string>; tracks: ReadonlySet<number> } | undefined>;
  frame?: FrameState;
}
const SNAP_PX = 8;
const MIN_PPS = 4;
const MAX_PPS = 400;
const HEAD_WIDTH_PX = 92;
type ClipKind = "video" | "audio" | "title" | "image" | "shape";

export function Timeline(props: TimelineProps) {
  const [pps, setPps] = createSignal(40);
  const [snapping, setSnapping] = createSignal(true);
  const [dragOverTrack, setDragOverTrack] = createSignal<number | null>(null);
  const [dropClip, setDropClip] = createSignal<string | null>(null);
  let scroller: HTMLDivElement | undefined;
  const settings = () => props.document().settings;
  const duration = createMemo(() => timelineDuration(props.document()));
  const visibleSeconds = createMemo(() => Math.max(30, Math.ceil(duration() / 1_000_000) + 10));
  const staged = () => props.staged?.();
  /** The staged cut is looked at, played and scrubbed, never edited: its clips are not the cut's. */
  const readOnly = () => staged() !== undefined;
  const contentWidth = () => visibleSeconds() * pps();
  const toPx = (time_us: number) => (time_us / 1_000_000) * pps();
  const toUs = (px: number) => Math.max(0, Math.round((px / pps()) * 1_000_000));
  const deltaUs = (px: number) => Math.round((px / pps()) * 1_000_000);
  const mediaFor = (clip: TimelineClip): TimelineMedia | undefined => props.document().media.find((item) => item.id === clip.media_id);
  const mediaName = (clip: TimelineClip) => mediaFor(clip)?.name ?? clip.media_id;
  const clipKind = (clip: TimelineClip): ClipKind => {
    const kind = mediaFor(clip)?.kind;
    return kind === "title" ? "title" : kind === "shape" ? "shape" : kind === "image" ? "image" : props.document().tracks[clip.track]?.kind === "audio" ? "audio" : "video";
  };
  const tickStep = createMemo(() => pps() >= 160 ? 1 : pps() >= 60 ? 2 : pps() >= 24 ? 5 : pps() >= 10 ? 10 : 30);
  const ticks = createMemo(() => { const step = tickStep(); return Array.from({ length: Math.floor(visibleSeconds() / step) + 1 }, (_, index) => index * step); });
  const minorPx = () => Math.max(4, toPx((tickStep() * 1_000_000) / 5));
  const threshold = () => snapping() ? toUs(SNAP_PX) : 0;
  const fpsMilli = () => Math.round((settings().fps_num * 1000) / settings().fps_den);

  function laneTime(event: PointerEvent | DragEvent, lane: HTMLElement): number {
    const rect = lane.getBoundingClientRect();
    return toUs(event.clientX - rect.left);
  }
  function seekFromPointer(event: PointerEvent, lane: HTMLElement) { props.onSeek(toFrameGrid(laneTime(event, lane), settings())); }
  /** Scrubs the playhead; a press on an empty lane also clears the selection, a press on the ruler keeps it. */
  function startPlayheadDrag(event: PointerEvent, lane: HTMLElement, clearSelection: boolean) {
    if (event.button !== 0) return;
    event.preventDefault();
    if (clearSelection) props.onSelect(null);
    seekFromPointer(event, lane);
    const move = (moveEvent: PointerEvent) => seekFromPointer(moveEvent, lane);
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  }
  function startClipDrag(event: PointerEvent, clip: TimelineClip, edge: "body" | "start" | "end", lane: HTMLElement) {
    if (event.button !== 0) return;
    if (readOnly()) { event.stopPropagation(); startPlayheadDrag(event, lane, false); return; }
    event.preventDefault(); event.stopPropagation();
    props.onSelect(clip.id);
    if (props.document().tracks[clip.track]?.locked) return;
    const originX = event.clientX;
    const originStart = clip.start_us; const originEnd = clipEnd(clip);
    const lanes = [...(lane.parentElement?.parentElement?.querySelectorAll<HTMLElement>(".studio-track-lane") ?? [])];
    let moved = false;
    const move = (moveEvent: PointerEvent) => {
      moved = true;
      const delta = deltaUs(moveEvent.clientX - originX);
      const candidates = snapCandidates(props.document(), props.playhead(), clip.id);
      if (edge === "body") {
        const wantedStart = Math.max(0, originStart + delta);
        const snappedStart = snapTime(wantedStart, candidates, threshold());
        const snappedEnd = snapTime(wantedStart + clipDuration(clip), candidates, threshold());
        const start = snappedStart !== wantedStart ? snappedStart : snappedEnd - clipDuration(clip);
        const laneIndex = lanes.findIndex((item) => { const rect = item.getBoundingClientRect(); return moveEvent.clientY >= rect.top && moveEvent.clientY <= rect.bottom; });
        props.onPreview({ kind: "move", clipId: clip.id, start_us: Math.max(0, start), track: laneIndex === -1 ? clip.track : laneIndex });
      } else if (edge === "start") {
        props.onPreview({ kind: "trim_start", clipId: clip.id, time_us: snapTime(Math.max(0, originStart + delta), candidates, threshold()) });
      } else {
        props.onPreview({ kind: "trim_end", clipId: clip.id, time_us: snapTime(Math.max(0, originEnd + delta), candidates, threshold()) });
      }
    };
    const up = () => {
      window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up);
      if (moved) props.onCommit();
    };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  }
  /** Which property's keyframes a clip shows: the chosen one when the clip animates it, otherwise its first animated property. */
  function shownFor(clip: TimelineClip): AnimatedProperty | null {
    const animated = animatedProperties(clip);
    if (!animated.length) return null;
    const wanted = props.shownProperty();
    return wanted && animated.includes(wanted) ? wanted : animated[0]!;
  }
  function cycleShown(clip: TimelineClip, property: AnimatedProperty) {
    const animated = animatedProperties(clip);
    props.onShowProperty(animated[(animated.indexOf(property) + 1) % animated.length]!);
  }
  /** Drags one keyframe in time with snapping to clip edges, the playhead and the property's other keyframes; a plain click seeks to it. */
  function startKeyframeDrag(event: PointerEvent, clip: TimelineClip, property: AnimatedProperty, frame: Keyframe) {
    if (event.button !== 0 || readOnly()) return;
    event.preventDefault(); event.stopPropagation();
    props.onSelect(clip.id);
    const origin = clip.start_us + frame.t_us;
    if (props.document().tracks[clip.track]?.locked) return;
    const originX = event.clientX;
    let moved = false;
    const move = (moveEvent: PointerEvent) => {
      moved = true;
      const others = (keyframesOf(clip, property) ?? []).filter((item) => item.t_us !== frame.t_us).map((item) => clip.start_us + item.t_us);
      const candidates = [...snapCandidates(props.document(), props.playhead()), ...others];
      const wanted = snapTime(Math.max(0, origin + deltaUs(moveEvent.clientX - originX)), candidates, threshold());
      props.onPreview({ kind: "keyframe", clipId: clip.id, property, from_us: frame.t_us, time_us: Math.max(0, Math.min(clipDuration(clip), wanted - clip.start_us)) });
    };
    const up = () => {
      window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up);
      if (moved) props.onCommit(); else props.onSeek(origin);
    };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  }
  function zoom(factor: number) { setPps(Math.max(MIN_PPS, Math.min(MAX_PPS, Math.round(pps() * factor)))); }
  function fit() {
    const width = scroller?.clientWidth ?? 800;
    const seconds = Math.max(1, duration() / 1_000_000);
    setPps(Math.max(MIN_PPS, Math.min(MAX_PPS, Math.floor((width - HEAD_WIDTH_PX - 24) / seconds))));
  }
  const dropKind = (transfer: DataTransfer | null): "session" | "effect" | "transition" | null =>
    transfer?.types.includes(SESSION_DRAG_TYPE) ? "session" : transfer?.types.includes(EFFECT_DRAG_TYPE) ? "effect" : transfer?.types.includes(TRANSITION_DRAG_TYPE) ? "transition" : null;
  function applyDrop(transfer: DataTransfer, clip: TimelineClip): boolean {
    const kind = dropKind(transfer);
    if (kind === "effect") { props.onApplyEffect(clip.id, transfer.getData(EFFECT_DRAG_TYPE) as EffectType); return true; }
    if (kind === "transition") { props.onApplyTransition(clip.id, transfer.getData(TRANSITION_DRAG_TYPE) as TransitionType); return true; }
    return false;
  }
  /** Background geometry for a clip's filmstrip or waveform window, in CSS pixels at the current zoom. */
  function artStyle(clip: TimelineClip, image: string | null | undefined, covered_us: number): Record<string, string> | undefined {
    if (!image) return undefined;
    const widthPx = Math.max(2, toPx(clipDuration(clip)));
    const window = artworkWindow(covered_us, clip.in_us, clipDuration(clip), widthPx);
    return { "background-image": `url(${image})`, "background-size": `${window.widthPx}px 100%`, "background-position": `${window.offsetPx}px 0`, "background-repeat": "no-repeat" };
  }
  const flagLabel = (flag: TrackFlag, value: boolean, name: string) =>
    flag === "hidden" ? `${value ? "Show" : "Hide"} ${name}` : flag === "muted" ? `${value ? "Unmute" : "Mute"} ${name}` : `${value ? "Unlock" : "Lock"} ${name}`;

  return <section class="studio-timeline" classList={{ "studio-timeline-staged": readOnly() }} aria-label="Timeline" data-panel="timeline">
    <header class="studio-panel-head">
      <span class="studio-panel-title">Timeline</span>
      <Show when={readOnly()}><span class="studio-chip studio-chip-agent" title="The timeline shows the cut as the Agent's preview would leave it. Apply or Discard it to edit again.">Agent preview</span></Show>
      <span class="studio-timecode studio-timeline-timecode" aria-label="Playhead time">{timecode(props.playhead(), fpsMilli())}</span>
      <span class="studio-panel-sub studio-mono">{settings().fps_num / settings().fps_den} fps · {timecode(duration(), fpsMilli())} · {settings().width}×{settings().height}</span>
      <span class="studio-panel-tools">
        <Show when={props.onSplit}><Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Split at playhead" title="Split the clips under the playhead (S)" disabled={!props.canSplit?.()} onClick={() => props.onSplit?.()}><StudioIcon name="scissors" /></Button></Show>
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Snapping" aria-pressed={snapping()} title={snapping() ? "Snapping on" : "Snapping off"} onClick={() => setSnapping(!snapping())}><StudioIcon name="magnet" /></Button>
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Zoom out" title="Zoom out" onClick={() => zoom(1 / 1.5)}><Icon name="minus" /></Button>
        <Button variant="quiet" size="small" class="br-icon-button studio-tool" aria-label="Zoom in" title="Zoom in" onClick={() => zoom(1.5)}><Icon name="plus" /></Button>
        <Button variant="quiet" size="small" class="studio-tool-text" title="Fit the cut to the panel" onClick={fit}>Fit</Button>
        <FrameControls frame={props.frame} />
      </span>
    </header>
    <div class="studio-timeline-scroll" ref={scroller}>
      <div class="studio-timeline-body" style={{ width: `${contentWidth() + HEAD_WIDTH_PX}px` }}>
        <div class="studio-ruler-row">
          <div class="studio-track-head studio-ruler-corner" aria-hidden="true" />
          <div class="studio-ruler" role="slider" aria-label="Playhead" aria-valuemin={0} aria-valuemax={Math.round(duration() / 1000)} aria-valuenow={Math.round(props.playhead() / 1000)}
            style={{ "--minor": `${minorPx()}px` }} onPointerDown={(event) => startPlayheadDrag(event, event.currentTarget, false)}>
            <For each={ticks()}>{(second) => <span class="studio-tick" style={{ left: `${toPx(second * 1_000_000)}px` }}>{timecode(second * 1_000_000, null).slice(3, 8)}</span>}</For>
          </div>
        </div>
        <For each={props.document().tracks}>{(track, index) => <div class="studio-track" data-kind={track.kind}
          classList={{ "studio-track-locked": track.locked === true, "studio-track-off": track.hidden === true || track.muted === true, "studio-track-staged": staged()?.tracks.has(index()) === true }}>
          <div class="studio-track-head">
            <span class="studio-track-name">{track.name}</span>
            <span class="studio-track-toggles">
              <Show when={track.kind === "video"}>
                <button type="button" class="studio-track-toggle" disabled={readOnly()} aria-pressed={track.hidden === true} aria-label={flagLabel("hidden", track.hidden === true, track.name)} title={flagLabel("hidden", track.hidden === true, track.name)}
                  onClick={() => props.onTrackFlag(index(), "hidden", !track.hidden)}>{track.hidden ? <StudioIcon name="eye-off" /> : <Icon name="eye" />}</button>
              </Show>
              <button type="button" class="studio-track-toggle" disabled={readOnly()} aria-pressed={track.muted === true} aria-label={flagLabel("muted", track.muted === true, track.name)} title={flagLabel("muted", track.muted === true, track.name)}
                onClick={() => props.onTrackFlag(index(), "muted", !track.muted)}><StudioIcon name={track.muted ? "volume-off" : "volume"} /></button>
              <button type="button" class="studio-track-toggle" disabled={readOnly()} aria-pressed={track.locked === true} aria-label={flagLabel("locked", track.locked === true, track.name)} title={flagLabel("locked", track.locked === true, track.name)}
                onClick={() => props.onTrackFlag(index(), "locked", !track.locked)}>{track.locked ? <Icon name="lock" /> : <StudioIcon name="unlock" />}</button>
            </span>
          </div>
          <div class="studio-track-lane" classList={{ "studio-track-drop": dragOverTrack() === index() }} data-track={index()}
            onPointerDown={(event) => startPlayheadDrag(event, event.currentTarget, !readOnly())}
            onDragOver={(event) => { if (!readOnly() && dropKind(event.dataTransfer)) { event.preventDefault(); setDragOverTrack(index()); } }}
            onDragLeave={() => setDragOverTrack(null)}
            onDrop={(event) => {
              event.preventDefault(); setDragOverTrack(null); setDropClip(null);
              const transfer = event.dataTransfer; if (!transfer || readOnly()) return;
              const kind = dropKind(transfer);
              if (kind === "session") { const id = transfer.getData(SESSION_DRAG_TYPE); if (id) props.onDropMedia(id, index(), laneTime(event, event.currentTarget)); return; }
              const at = laneTime(event, event.currentTarget);
              const target = props.document().clips.find((clip) => clip.track === index() && clip.start_us <= at && at < clipEnd(clip));
              if (target) applyDrop(transfer, target);
            }}>
            <For each={props.document().clips.filter((clip) => clip.track === index())}>{(clip) => {
              const kind = () => clipKind(clip);
              const art = () => props.artwork()[clip.media_id];
              const media = () => mediaFor(clip);
              const widthPx = () => Math.max(2, toPx(clipDuration(clip)));
              const shown = () => props.selectedClipId() === clip.id ? shownFor(clip) : null;
              return <><div class="studio-clip" data-kind={kind()}
                classList={{ "studio-clip-selected": props.selectedClipId() === clip.id, "studio-clip-offline": props.offlineMediaIds().has(clip.media_id), "studio-clip-drop": dropClip() === clip.id,
                  "studio-clip-staged": staged()?.changed.has(clip.id) === true }}
                style={{ left: `${toPx(clip.start_us)}px`, width: `${widthPx()}px` }}
                role="button" tabindex="0" aria-label={`${mediaName(clip)} clip`} aria-pressed={props.selectedClipId() === clip.id}
                onPointerDown={(event) => startClipDrag(event, clip, "body", event.currentTarget.parentElement!)}
                onKeyDown={(event) => { if (!readOnly() && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); props.onSelect(clip.id); } }}
                onDragOver={(event) => { const kind = dropKind(event.dataTransfer); if (!readOnly() && (kind === "effect" || kind === "transition")) { event.preventDefault(); event.stopPropagation(); setDropClip(clip.id); } }}
                onDragLeave={() => { if (dropClip() === clip.id) setDropClip(null); }}
                onDrop={(event) => { if (!readOnly() && event.dataTransfer && applyDrop(event.dataTransfer, clip)) { event.preventDefault(); event.stopPropagation(); setDropClip(null); setDragOverTrack(null); } }}>
                <Show when={kind() === "video" && art()?.strip}><span class="studio-clip-art" style={artStyle(clip, art()?.strip, media()?.duration_us ?? 0)} aria-hidden="true" /></Show>
                <Show when={kind() === "image" && art()?.strip}><span class="studio-clip-art studio-clip-art-still" style={{ "background-image": `url(${art()!.strip})` }} aria-hidden="true" /></Show>
                <Show when={kind() === "audio" && art()?.waveform}><span class="studio-clip-art studio-clip-art-wave" style={artStyle(clip, art()?.waveform, art()?.waveform_us ?? 0)} aria-hidden="true" /></Show>
                <Show when={kind() === "video" && media()?.has_audio && art()?.waveform}><span class="studio-clip-wave" style={artStyle(clip, art()?.waveform, art()?.waveform_us ?? 0)} aria-hidden="true" /></Show>
                <Show when={clip.fade_in_us > 0}><span class="studio-clip-fade studio-clip-fade-in" style={{ width: `${toPx(clip.fade_in_us)}px` }} aria-hidden="true" /></Show>
                <Show when={clip.fade_out_us > 0}><span class="studio-clip-fade studio-clip-fade-out" style={{ width: `${toPx(clip.fade_out_us)}px` }} aria-hidden="true" /></Show>
                <Show when={clip.transition_in}>{(transition) => <span class="studio-clip-transition" style={{ width: `${toPx(transition().duration_us)}px` }} title={TRANSITION_LABELS[transition().type]}>
                  <span class="studio-clip-transition-label">{TRANSITION_LABELS[transition().type]}</span></span>}</Show>
                <span class="studio-clip-bar">
                  <StudioIcon name={kind() === "title" ? "text" : kind() === "shape" ? "shape" : kind() === "audio" ? "music" : kind() === "image" ? "image" : "film"} />
                  <span class="studio-clip-name">{mediaName(clip)}</span>
                  <Show when={clip.effects.length > 0}><span class="studio-chip studio-chip-fx" title={clip.effects.map((effect) => EFFECT_CATALOG[effect.type].label).join(", ")}>fx</span></Show>
                  <Show when={props.offlineMediaIds().has(clip.media_id) && props.onRelink}><button type="button" class="studio-clip-relink" title="The file is not open in this session; choose it to relink" aria-label={`Relink ${mediaName(clip)}`}
                    onPointerDown={(event) => event.stopPropagation()} onClick={(event) => { event.stopPropagation(); props.onRelink?.(clip.media_id); }}>Relink…</button></Show>
                </span>
                <span class="studio-clip-handle studio-clip-handle-start" aria-hidden="true" onPointerDown={(event) => startClipDrag(event, clip, "start", event.currentTarget.parentElement!.parentElement!)} />
                <span class="studio-clip-handle studio-clip-handle-end" aria-hidden="true" onPointerDown={(event) => startClipDrag(event, clip, "end", event.currentTarget.parentElement!.parentElement!)} />
              </div>
              <Show when={shown()}>{(property) => <div class="studio-keyframes" style={{ left: `${toPx(clip.start_us)}px`, width: `${widthPx()}px` }} data-property={property()}>
                <button type="button" class="studio-keyframes-label" title="Show the next animated property's keyframes" onClick={() => cycleShown(clip, property())}>{PROPERTY_LABELS[property()]}</button>
                <For each={keyframesOf(clip, property()) ?? []}>{(frame) => <button type="button" class="studio-keyframe"
                  classList={{ "studio-keyframe-ease": frame.ease === "ease_in_out", "studio-keyframe-current": props.playhead() === clip.start_us + frame.t_us }}
                  style={{ left: `${toPx(frame.t_us)}px` }} aria-label={`${PROPERTY_LABELS[property()]} keyframe at ${timecode(clip.start_us + frame.t_us, fpsMilli())}`}
                  title={`${PROPERTY_LABELS[property()]} keyframe · drag to move, click to go there`}
                  onPointerDown={(event) => startKeyframeDrag(event, clip, property(), frame)} />}</For>
              </div>}</Show></>;
            }}</For>
          </div>
        </div>}</For>
        <div class="studio-playhead" style={{ left: `${HEAD_WIDTH_PX + toPx(props.playhead())}px` }} aria-hidden="true" />
      </div>
    </div>
    <Show when={props.document().clips.length === 0}>
      <p class="br-caption studio-timeline-hint">Add a file from the bin with its add action, or drag it onto a track. One frame is {Math.round(frameDuration(settings()) / 1000)} ms.</p>
    </Show>
  </section>;
}
