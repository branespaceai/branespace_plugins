import type { TitleSpec } from "../timeline/effects";
import { context2d, createCanvas, type RasterCanvas } from "./canvas";

const cache = new Map<string, RasterCanvas>();
const CACHE_LIMIT = 12;

/** Rasterises a title onto a transparent canvas the size of the program frame. Fonts are system fonts; the sandbox allows no others. */
export function rasterTitle(spec: TitleSpec, width: number, height: number): RasterCanvas {
  const key = `${width}x${height}:${JSON.stringify(spec)}`;
  const cached = cache.get(key);
  if (cached) return cached;
  const canvas = createCanvas(width, height);
  const context = context2d(canvas);
  if (!context) { cache.set(key, canvas); return canvas; }
  const scale = height / 1080;
  const fontPx = Math.max(8, Math.round(spec.font_px * scale));
  context.font = `${spec.weight} ${fontPx}px system-ui, -apple-system, "Segoe UI", sans-serif`;
  context.textBaseline = "middle";
  context.textAlign = spec.align;
  const maxWidth = width * 0.9;
  const lines: string[] = [];
  for (const paragraph of spec.text.split("\n")) {
    const words = paragraph.split(/\s+/).filter(Boolean);
    let line = "";
    for (const word of words) {
      const candidate = line ? `${line} ${word}` : word;
      if (context.measureText(candidate).width > maxWidth && line) { lines.push(line); line = word; }
      else line = candidate;
    }
    lines.push(line);
  }
  const lineHeight = fontPx * 1.2;
  const blockHeight = lineHeight * lines.length;
  const centerY = (spec.y_milli / 1000) * height;
  const x = spec.align === "left" ? width * 0.05 : spec.align === "right" ? width * 0.95 : width / 2;
  if (spec.background) {
    const widest = Math.max(...lines.map((line) => context.measureText(line).width), 0);
    const pad = fontPx * 0.4;
    const boxX = spec.align === "left" ? x - pad : spec.align === "right" ? x - widest - pad : x - widest / 2 - pad;
    context.fillStyle = spec.background;
    context.fillRect(boxX, centerY - blockHeight / 2 - pad * 0.5, widest + pad * 2, blockHeight + pad);
  }
  context.fillStyle = spec.color;
  context.shadowColor = "rgba(0,0,0,0.45)"; context.shadowBlur = fontPx * 0.12; context.shadowOffsetY = fontPx * 0.04;
  lines.forEach((line, index) => context.fillText(line, x, centerY - blockHeight / 2 + lineHeight * (index + 0.5), maxWidth));
  if (cache.size >= CACHE_LIMIT) cache.delete(cache.keys().next().value!);
  cache.set(key, canvas);
  return canvas;
}
export function clearTitleCache(): void { cache.clear(); }
