/** Where frames and values sit in Track View's edit area, and the round steps its rulers count in. */

/** A stretch of frames or of values, from the low end to the high end. */
export interface Span {
  readonly from: number;
  readonly to: number;
}

export const along = (value: number, span: Span, size: number): number => ((value - span.from) / (span.to - span.from)) * size;
export const at = (position: number, span: Span, size: number): number => span.from + (position / Math.max(1, size)) * (span.to - span.from);

/** The span zoomed by `factor` about `centre`: under 1 closer, over 1 farther. */
export function zoom(span: Span, centre: number, factor: number): Span {
  const from = centre + (span.from - centre) * factor, to = centre + (span.to - centre) * factor;
  return to - from < 1e-6 ? span : { from, to };
}

export const pan = (span: Span, by: number): Span => ({ from: span.from + by, to: span.to + by });

/** A span around `low` to `high` with a margin; a single value gets room of its own. */
export function fit(low: number, high: number, margin = 0.08): Span {
  if (!Number.isFinite(low) || !Number.isFinite(high)) return { from: 0, to: 100 };
  const size = high - low || Math.max(1, Math.abs(high));
  return { from: low - size * margin, to: high + size * margin };
}

/** A round step (1, 2 or 5 times a power of ten) that divides a span into about `count` parts. */
export function niceStep(size: number, count: number): number {
  const rough = Math.abs(size) / Math.max(1, count);
  if (!Number.isFinite(rough) || rough <= 0) return 1;
  const power = 10 ** Math.floor(Math.log10(rough));
  for (const step of [1, 2, 5, 10]) if (rough <= step * power) return step * power;
  return 10 * power;
}

/** The ruler marks of a span, at its round step. */
export function marks(span: Span, count: number, whole = false): number[] {
  const step = Math.max(whole ? 1 : 0, niceStep(span.to - span.from, count));
  const out: number[] = [];
  for (let value = Math.ceil(span.from / step) * step; value <= span.to && out.length < 200; value += step) out.push(Number(value.toPrecision(12)));
  return out;
}
