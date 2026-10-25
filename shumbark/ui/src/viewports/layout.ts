/** Viewport rectangles in CSS pixels, top-left origin. Slot order: Top, Front, Left, Perspective. */

export interface SlotRect { readonly slot: number; readonly x: number; readonly y: number; readonly width: number; readonly height: number }

export const SLOT_COUNT = 4;
export const VIEWPORT_GAP = 2;

/** The four-up layout, or only `maximized` filling the area. Sizes are whole pixels and never negative. */
export function layoutSlots(width: number, height: number, maximized?: number, gap = VIEWPORT_GAP): SlotRect[] {
  const w = Math.max(0, Math.floor(width));
  const h = Math.max(0, Math.floor(height));
  if (maximized !== undefined) return [{ slot: maximized, x: 0, y: 0, width: w, height: h }];
  const left = Math.max(0, Math.floor((w - gap) / 2));
  const top = Math.max(0, Math.floor((h - gap) / 2));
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
