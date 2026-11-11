import { Button, ContextMenu } from "@brane-uikit";
import { For, Show, type JSX } from "solid-js";
import { TANGENT_LABELS, TANGENTS } from "../document/animation";
import { deleteKeys, keyFramesOf, moveKeys, setKeyTangents } from "../document/keying";
import type { DocumentSession, Gesture } from "../app/session";
import type { Playback } from "./playback";
import { Tip } from "../chrome/Tip";

/** The ruler's labelled step: a round number of frames, about a tenth of the segment. */
export function rulerStep(length: number): number {
  for (const step of [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000, 10000, 25000, 50000, 100000]) if (step >= length / 10) return step;
  return 250000;
}

const glyph = (path: string): JSX.Element =>
  <svg class="sb-time-glyph" viewBox="0 0 16 16" aria-hidden="true"><path d={path} fill="currentColor" /></svg>;
const GLYPHS = {
  start: "M3 3h2v10H3zM13 3v10L6 8z", previous: "M11 3v10L4 8z", play: "M5 3v10l8-5z", stop: "M4 4h8v8H4z", next: "M5 3v10l7-5z", end: "M11 3h2v10h-2zM3 3v10l7-5z",
  clock: "M8 1.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zm0 1.5a5 5 0 1 1 0 10A5 5 0 0 1 8 3zm-.75 1.5v4.1l3 1.8.75-1.25-2.25-1.35V4.5z",
  curves: "M2 13h12v1.5H2zM2.5 11.5C5 4 7 3 8.5 7.5S12 10 13.5 3l1.3.4C13 11.5 10.5 12 7 8.5 6 6 5 6 3.9 12z",
} as const;

/**
 * The time slider and track bar under the viewports, with Auto Key and the playback controls. The slider spans
 * the active time segment and carries the current frame; the track bar marks the frames the selected objects
 * have keys at. Drag along it to move in time; drag a key mark to move those keys, or right-click it to delete
 * them or change how they go on to the next ones.
 */
export function TimeBar(props: { session: DocumentSession; playback: Playback; onTimeConfig(): void; onTrackView?(): void }) {
  const { session, playback } = props;
  const time = () => session.stored().time;
  const span = () => Math.max(1, time().end - time().start);
  const place = (frame: number) => `${((frame - time().start) / span()) * 100}%`;
  const marks = () => keyFramesOf(session.stored(), session.selection()).filter((frame) => frame >= time().start && frame <= time().end);
  const ruler = () => {
    const step = rulerStep(span());
    const frames: number[] = [];
    for (let frame = Math.ceil(time().start / step) * step; frame <= time().end; frame += step) frames.push(frame);
    return frames;
  };
  let track!: HTMLDivElement;
  let scale!: HTMLDivElement;
  // The key menus render in a portal, whose events still bubble here: only events from the track itself count.
  const onTrack = (event: Event) => track.contains(event.target as Node);
  const frameAt = (event: PointerEvent) => {
    const box = scale.getBoundingClientRect();
    const share = box.width > 0 ? Math.min(1, Math.max(0, (event.clientX - box.left) / box.width)) : 0;
    return Math.round(time().start + share * span());
  };
  const capture = (event: PointerEvent) => { try { (event.currentTarget as Element).setPointerCapture(event.pointerId); } catch { /* not capturable */ } };

  let scrubbing: number | undefined;
  const onTrackDown = (event: PointerEvent) => {
    if (event.button !== 0 || !onTrack(event)) return;
    playback.stop();
    scrubbing = event.pointerId;
    capture(event);
    session.setFrame(frameAt(event));
    event.preventDefault();
  };
  // The track takes a key mark's drag too, the pointer captured on it: the marks are made again as their keys move.
  const onTrackMove = (event: PointerEvent) => { if (scrubbing === event.pointerId) session.setFrame(frameAt(event)); else onMarkMove(event); };
  const onTrackUp = (event: PointerEvent) => { if (scrubbing === event.pointerId) scrubbing = undefined; onMarkUp(event); };
  const onTrackCancel = (event: PointerEvent) => { if (scrubbing === event.pointerId) scrubbing = undefined; onMarkCancel(event); };

  // A key mark drags the selection's keys at its frame; the move is one undo step.
  let dragging: { readonly pointerId: number; readonly from: number; readonly ids: readonly string[]; readonly gesture: Gesture } | undefined;
  const onMarkDown = (frame: number) => (event: PointerEvent) => {
    if (event.button !== 0 || !onTrack(event)) return;
    event.stopPropagation();
    event.preventDefault();
    playback.stop();
    const ids = session.selection();
    dragging = { pointerId: event.pointerId, from: frame, ids, gesture: session.gesture(`Move Keys at Frame ${frame}`) };
    try { track.setPointerCapture(event.pointerId); } catch { /* not capturable; moves over the track still reach it */ }
  };
  const onMarkMove = (event: PointerEvent) => {
    const drag = dragging;
    if (!drag || drag.pointerId !== event.pointerId) return;
    const to = frameAt(event);
    drag.gesture.update((scene) => moveKeys(scene, drag.ids, drag.from, to));
  };
  const onMarkUp = (event: PointerEvent) => {
    if (dragging?.pointerId !== event.pointerId) return;
    dragging.gesture.commit();
    dragging = undefined;
  };
  /** A drag the browser takes away leaves the keys where they were. */
  const onMarkCancel = (event: PointerEvent) => {
    if (dragging?.pointerId !== event.pointerId) return;
    dragging.gesture.cancel();
    dragging = undefined;
  };
  const keysAt = (frame: number, label: string, edit: (ids: readonly string[]) => Parameters<DocumentSession["apply"]>[1]) => {
    const ids = session.selection();
    session.apply(label, edit(ids));
  };

  const control = (label: string, title: string, path: string, run: () => void, pressed?: () => boolean) =>
    <Tip as={Button} variant="quiet" size="small" class="sb-time-button" tip={title} aria-label={label} aria-pressed={pressed?.()} onClick={run}>{glyph(path)}</Tip>;

  return <div class="sb-timebar" data-auto-key={session.autoKey() ? "" : undefined}>
    <div class="sb-time-controls" role="toolbar" aria-label="Animation">
      <Tip as={Button} variant="quiet" size="small" class="sb-auto-key" tip="Auto Key (N): edits key the current frame" aria-pressed={session.autoKey()}
        data-active={session.autoKey() ? "" : undefined} onClick={() => session.setAutoKey(!session.autoKey())}>Auto Key</Tip>
      {control("Go to Start", "Go to Start (Home)", GLYPHS.start, playback.goToStart)}
      {control("Previous Frame", "Previous Frame (,)", GLYPHS.previous, playback.previousFrame)}
      <Show when={playback.playing()} fallback={control("Play", "Play (/)", GLYPHS.play, playback.play)}>
        {control("Stop", "Stop (/)", GLYPHS.stop, playback.stop, () => true)}
      </Show>
      {control("Next Frame", "Next Frame (.)", GLYPHS.next, playback.nextFrame)}
      {control("Go to End", "Go to End (End)", GLYPHS.end, playback.goToEnd)}
      <input class="br-input sb-frame-field" type="number" step="1" aria-label="Current frame" value={session.frame()}
        onChange={(event) => { const frame = Number(event.currentTarget.value); if (Number.isFinite(frame)) playback.go(frame); event.currentTarget.value = String(session.frame()); }} />
      {control("Time Configuration", "Time Configuration", GLYPHS.clock, props.onTimeConfig)}
      <Show when={props.onTrackView}>{(open) => control("Track View", "Track View: keys and curves", GLYPHS.curves, () => open()())}</Show>
    </div>
    <div class="sb-time-track" ref={track} role="slider" tabindex="0" aria-label="Time slider" aria-valuemin={time().start} aria-valuemax={time().end}
      aria-valuenow={session.frame()} aria-valuetext={`Frame ${session.frame()} of ${time().end}`}
      onPointerDown={onTrackDown} onPointerMove={onTrackMove} onPointerUp={onTrackUp} onPointerCancel={onTrackCancel}
      onKeyDown={(event) => {
        if (!onTrack(event)) return;
        if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
          event.preventDefault();
          event.stopPropagation();
          if (event.key === "ArrowLeft") playback.previousFrame(); else playback.nextFrame();
        }
      }}>
      <div class="sb-time-scale" ref={scale}>
      <For each={ruler()}>{(frame) =>
        <span class="sb-time-tick" style={{ left: place(frame) }} aria-hidden="true">{frame}</span>}
      </For>
      <For each={marks()}>{(frame) =>
        <ContextMenu>
          {/* The mark is both the context menu's trigger and the tooltip's. */}
          <Tip as={(trigger: Record<string, unknown>) => <ContextMenu.Trigger as="span" {...trigger} />}
            class="sb-key-mark" style={{ left: place(frame) }} data-current={frame === session.frame() ? "" : undefined}
            tip={`Keys at frame ${frame}: drag to move them, right-click for more`} placement="top"
            onPointerDown={onMarkDown(frame)} />
          <ContextMenu.Portal>
            <ContextMenu.Content class="br-popup br-menu sb-menu" aria-label={`Keys at frame ${frame}`}>
              <ContextMenu.Item class="br-menu-item sb-menu-item" textValue="Delete Keys"
                onSelect={() => keysAt(frame, `Delete Keys at Frame ${frame}`, (ids) => (scene) => deleteKeys(scene, ids, new Set([frame]), session.frame()))}>
                <span class="sb-menu-check" aria-hidden="true" /><span class="sb-menu-label">Delete Keys</span>
              </ContextMenu.Item>
              <ContextMenu.Separator class="br-menu-separator" />
              <For each={TANGENTS.filter((tangent) => tangent !== "custom")}>{(tangent) =>
                <ContextMenu.Item class="br-menu-item sb-menu-item" textValue={TANGENT_LABELS[tangent]}
                  onSelect={() => keysAt(frame, `${TANGENT_LABELS[tangent]} Tangents at Frame ${frame}`, (ids) => (scene) => setKeyTangents(scene, ids, frame, tangent))}>
                  <span class="sb-menu-check" aria-hidden="true" /><span class="sb-menu-label">{`${TANGENT_LABELS[tangent]} Tangents`}</span>
                </ContextMenu.Item>}
              </For>
            </ContextMenu.Content>
          </ContextMenu.Portal>
        </ContextMenu>}
      </For>
      <span class="sb-time-thumb" style={{ left: place(session.frame()) }} aria-hidden="true">{`${session.frame()} / ${time().end}`}</span>
      </div>
    </div>
  </div>;
}
