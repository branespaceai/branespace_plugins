/** Viewport rectangles in CSS pixels, top-left origin. Slot order: Top, Front, Left, Perspective. */

export interface SlotRect { readonly slot: number; readonly x: number; readonly y: number; readonly width: number; readonly height: number }

export const SLOT_COUNT = 4;
export const VIEWPORT_GAP = 2;
/** The narrowest a viewport may be dragged, where the area has the room. */
export const MIN_VIEWPORT = 48;

/** Where the splitters stand: the left column's share of the width and the top row's share of the height. */
export interface Split { readonly x: number; readonly y: number }
export const EVEN_SPLIT: Split = { x: 0.5, y: 0.5 };

/** The room a splitter shares out along `length`, and where it may stand: each side keeps its least. */
export function splitRange(length: number, gap = VIEWPORT_GAP): { room: number; least: number; most: number } {
  const room = Math.max(0, length - gap);
  const least = Math.min(MIN_VIEWPORT, Math.floor(room / 2));
  return { room, least, most: room - least };
}

/** The left column's width (or the top row's height) for a share of `length`. */
export function splitAt(length: number, share: number, gap = VIEWPORT_GAP): number {
  const { room, least, most } = splitRange(length, gap);
  return Math.min(most, Math.max(least, Math.floor(room * share)));
}

/**
 * The four-up layout, the splitters at `split`, or only `maximized` filling the area. Sizes are whole pixels and
 * never negative.
 */
export function layoutSlots(width: number, height: number, maximized?: number, gap = VIEWPORT_GAP, split: Split = EVEN_SPLIT): SlotRect[] {
  const w = Math.max(0, Math.floor(width));
  const h = Math.max(0, Math.floor(height));
  if (maximized !== undefined) return [{ slot: maximized, x: 0, y: 0, width: w, height: h }];
  const left = splitAt(w, split.x, gap);
  const top = splitAt(h, split.y, gap);
  const right = Math.max(0, w - left - gap);
  const bottom = Math.max(0, h - top - gap);
  return [
    { slot: 0, x: 0, y: 0, width: left, height: top },
    { slot: 1, x: left + gap, y: 0, width: right, height: top },
    { slot: 2, x: 0, y: top + gap, width: left, height: bottom },
    { slot: 3, x: left + gap, y: top + gap, width: right, height: bottom },
  ];
}

/** Normalised device coordinates (-1..1, y up) of a point inside a slot. */
export function toNdc(rect: SlotRect, x: number, y: number): { x: number; y: number } {
  return {
    x: rect.width > 0 ? ((x - rect.x) / rect.width) * 2 - 1 : 0,
    y: rect.height > 0 ? 1 - ((y - rect.y) / rect.height) * 2 : 0,
  };
}
