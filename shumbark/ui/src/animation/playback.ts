/**
 * Playback and moving in time: Play runs the active time segment in real time at the scene's frame rate,
 * dropping frames it cannot draw in time, and loops; the step commands go to the start or end, a frame
 * back or on, or the selection's previous or next key. Every move in time stops playback first.
 */
import { createSignal } from "solid-js";
import { keyFramesOf } from "../document/keying";
import type { DocumentSession } from "../document/session";

export function createPlayback(session: DocumentSession) {
  const [playing, setPlaying] = createSignal(false);
  let request = 0;
  let begun = 0;
  let from = 0;
  const tick = (now: number) => {
    const { fps, start, end } = session.stored().time;
    const length = end - start + 1;
    const step = Math.floor(((now - begun) / 1000) * fps);
    session.setFrame(start + ((((from - start + step) % length) + length) % length));
    request = requestAnimationFrame(tick);
  };
  const stop = () => {
    cancelAnimationFrame(request);
    setPlaying(false);
  };
  const play = () => {
    if (playing()) return;
    from = session.frame();
    begun = performance.now();
    setPlaying(true);
    request = requestAnimationFrame(tick);
  };
  const go = (frame: number) => { stop(); session.setFrame(frame); };
  /** The selection's next key after the current frame, or its previous one before it. */
  const key = (direction: 1 | -1) => {
    const frames = keyFramesOf(session.stored(), session.selection());
    const frame = session.frame();
    return direction > 0 ? frames.find((item) => item > frame) : [...frames].reverse().find((item) => item < frame);
  };
  return {
    playing, play, stop,
    toggle: () => (playing() ? stop() : play()),
    goToStart: () => go(session.stored().time.start),
    goToEnd: () => go(session.stored().time.end),
    previousFrame: () => go(session.frame() - 1),
    nextFrame: () => go(session.frame() + 1),
    /** Says whether there was a key to go to. */
    previousKey: (): boolean => { const frame = key(-1); if (frame !== undefined) go(frame); return frame !== undefined; },
    nextKey: (): boolean => { const frame = key(1); if (frame !== undefined) go(frame); return frame !== undefined; },
    go,
  };
}

export type Playback = ReturnType<typeof createPlayback>;
