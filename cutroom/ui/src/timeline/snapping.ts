import { clipEnd, type TimelineDocument } from "./model";

/** Times worth snapping to: zero, the playhead and every clip edge except the moving clip's own. */
export function snapCandidates(document: TimelineDocument, playhead_us: number, ignoreId?: string): number[] {
  const candidates = new Set<number>([0, playhead_us]);
  for (const clip of document.clips) {
    if (clip.id === ignoreId) continue;
    candidates.add(clip.start_us); candidates.add(clipEnd(clip));
  }
  return [...candidates].sort((left, right) => left - right);
}
/** Snaps a value to the nearest candidate within the threshold, otherwise returns it unchanged. */
export function snapTime(value_us: number, candidates: readonly number[], threshold_us: number): number {
  let best = value_us; let distance = threshold_us + 1;
  for (const candidate of candidates) {
    const gap = Math.abs(candidate - value_us);
    if (gap <= threshold_us && gap < distance) { best = candidate; distance = gap; }
  }
  return best;
}
