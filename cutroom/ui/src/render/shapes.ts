import type { ShapeSpec } from "../timeline/effects";
import { context2d, createCanvas, type RasterCanvas } from "./canvas";

const cache = new Map<string, RasterCanvas>();
const CACHE_LIMIT = 12;

/** Rasterises a shape centred on a transparent canvas the size of the program frame; the clip transform moves, scales and rotates it. */
export function rasterShape(spec: ShapeSpec, width: number, height: number): RasterCanvas {
  const key = `${width}x${height}:${JSON.stringify(spec)}`;
  const cached = cache.get(key);
  if (cached) return cached;
  const canvas = createCanvas(width, height);
  const context = context2d(canvas);
  if (!context) { cache.set(key, canvas); return canvas; }
  const w = (spec.width_milli / 1000) * width;
  const h = (spec.height_milli / 1000) * height;
  const cx = width / 2; const cy = height / 2;
  context.beginPath();
  switch (spec.type) {
    case "rectangle": {
      const radius = (spec.radius_milli / 1000) * Math.min(w, h);
      if (radius > 0 && typeof context.roundRect === "function") context.roundRect(cx - w / 2, cy - h / 2, w, h, radius);
      else context.rect(cx - w / 2, cy - h / 2, w, h);
      break;
    }
    case "ellipse": context.ellipse(cx, cy, w / 2, h / 2, 0, 0, Math.PI * 2); break;
    case "polygon": case "star": {
      const steps = spec.type === "star" ? spec.points * 2 : spec.points;
      for (let index = 0; index < steps; index++) {
        const angle = -Math.PI / 2 + (index / steps) * Math.PI * 2;
        const reach = spec.type === "star" && index % 2 === 1 ? spec.inner_milli / 1000 : 1;
        const x = cx + Math.cos(angle) * (w / 2) * reach; const y = cy + Math.sin(angle) * (h / 2) * reach;
        if (index === 0) context.moveTo(x, y); else context.lineTo(x, y);
      }
      context.closePath();
      break;
    }
  }
  if (spec.fill) { context.fillStyle = spec.fill; context.fill(); }
  const stroke = spec.stroke_px * (height / 1080);
  if (spec.stroke && stroke > 0) { context.lineWidth = stroke; context.lineJoin = "round"; context.strokeStyle = spec.stroke; context.stroke(); }
  if (cache.size >= CACHE_LIMIT) cache.delete(cache.keys().next().value!);
  cache.set(key, canvas);
  return canvas;
}
export function clearShapeCache(): void { cache.clear(); }
