/**
 * The Text shape: lines of text as closed splines in the built-in font (Shumbark Sans, from DejaVu Sans; see
 * fontData.ts). Each glyph's TrueType contours of quadratic pieces become Bezier corner knots, a quadratic's
 * control point turned into the two cubic handles that trace it exactly. Size is the font's em in scene units;
 * Kerning adds space between characters and Leading between lines, after the font's own pair kerning. Lines
 * align left, centred or right, and the whole block stands centred on the pivot. Characters the font lacks show
 * as a question mark.
 */
import { choice, length, num, text, type ParamSpec, type ParamValues } from "../objects/params";
import { ASCENT, DESCENT, GLYPH_DATA, UNITS_PER_EM } from "./fontData";
import { makeKnot, type Knot, type Shape, type Spline, type Vec3 } from "./spline";

/** Characters a Text shape holds at most. */
export const MAX_TEXT = 1000;
export const TEXT_PARAMS: readonly ParamSpec[] = [
  { key: "text", label: "Text", type: "string", default: "Shumbark", max: MAX_TEXT },
  { ...length("size", "Size", 100), min: 1e-3 }, length("kerning", "Kerning", 0, true), length("leading", "Leading", 0, true),
  choice("align", "Align", [["left", "Left"], ["center", "Center"], ["right", "Right"]], "center"),
];

interface Glyph { readonly advance: number; readonly contours: readonly (readonly (readonly [number, number, boolean])[])[] }
let font: { glyphs: Map<number, Glyph>; kerning: Map<number, number> } | undefined;

/** The glyphs and kerning pairs, decoded once from the generated data. */
function loaded(): NonNullable<typeof font> {
  if (font) return font;
  const bytes = Uint8Array.from(atob(GLYPH_DATA), (character) => character.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  let at = 0;
  const u16 = () => { const value = view.getUint16(at, true); at += 2; return value; };
  const i16 = () => { const value = view.getInt16(at, true); at += 2; return value; };
  const u32 = () => { const value = view.getUint32(at, true); at += 4; return value; };
  const glyphs = new Map<number, Glyph>();
  for (let count = u16(); count > 0; count -= 1) {
    const code = u32(), advance = u16();
    const contours = Array.from({ length: u16() }, () => Array.from({ length: u16() }, () => {
      const x = i16(), y = i16(), on = bytes[at++] === 1;
      return [x, y, on] as const;
    }));
    glyphs.set(code, { advance, contours });
  }
  const kerning = new Map<number, number>();
  for (let count = u32(); count > 0; count -= 1) { const left = u32(), right = u32(); kerning.set(left * 0x110000 + right, i16()); }
  font = { glyphs, kerning };
  return font;
}

/** One TrueType contour as a closed spline, scaled by `scale` and moved by (`dx`, `dy`). */
function contourSpline(points: readonly (readonly [number, number, boolean])[], scale: number, dx: number, dy: number): Spline | undefined {
  if (points.length < 2) return undefined;
  const place = ([x, y]: readonly [number, number, boolean]): [number, number] => [dx + x * scale, dy + y * scale];
  // On-curve points, each with the control point of the piece that follows it (between two controls lies an on point).
  const ons: { at: [number, number]; control?: [number, number] }[] = [];
  const count = points.length;
  let first = points.findIndex(([, , on]) => on);
  const virtual = first < 0;
  if (virtual) first = 0;
  for (let step = 0; step < count; step += 1) {
    const point = points[(first + step) % count]!, next = points[(first + step + 1) % count]!;
    if (step === 0 && virtual) {
      ons.push({ at: place([(point[0] + next[0]) / 2, (point[1] + next[1]) / 2, true]) });
      continue;
    }
    if (point[2]) { ons.push({ at: place(point) }); continue; }
    ons[ons.length - 1]!.control = place(point);
    if (!next[2]) ons.push({ at: place([(point[0] + next[0]) / 2, (point[1] + next[1]) / 2, true]) });
  }
  if (virtual) ons[ons.length - 1]!.control = place(points[0]!);
  const knots: Knot[] = ons.map((own, index) => {
    const before = ons[(index + ons.length - 1) % ons.length]!;
    const third = (control: [number, number] | undefined): Vec3 => (control ? [((control[0] - own.at[0]) * 2) / 3, ((control[1] - own.at[1]) * 2) / 3, 0] : [0, 0, 0]);
    return makeKnot("bezier_corner", [own.at[0], own.at[1], 0], third(before.control), third(own.control));
  });
  return { closed: true, knots };
}

const laid = new WeakMap<ParamValues, Shape>();
/** The Text shape for its parameters (the same shape while they stay the same object). */
export function textShape(params: ParamValues): Shape {
  const known = laid.get(params);
  if (known) return known;
  const { glyphs, kerning } = loaded();
  const scale = num(params, "size") / UNITS_PER_EM;
  const spacing = num(params, "kerning"), lineHeight = (ASCENT - DESCENT) * scale + num(params, "leading");
  const lines = text(params, "text").split("\n");
  const fallback = glyphs.get(0x3f)!;
  // Each line's pen positions first, so lines can align before their splines are made.
  const placed = lines.map((line) => {
    const codes = Array.from(line, (character) => character.codePointAt(0)!);
    let pen = 0;
    const pens = codes.map((code, index) => {
      const at = pen;
      const glyph = glyphs.get(code) ?? fallback;
      pen += glyph.advance * scale + spacing + (kerning.get(code * 0x110000 + (codes[index + 1] ?? -1)) ?? 0) * scale;
      return at;
    });
    return { codes, pens, width: Math.max(0, pen - spacing) };
  });
  const widest = Math.max(0, ...placed.map((line) => line.width));
  const align = text(params, "align");
  const top = ((lines.length - 1) * lineHeight) / 2 - ((ASCENT + DESCENT) / 2) * scale;
  const splines: Spline[] = [];
  placed.forEach((line, row) => {
    const start = align === "left" ? -widest / 2 : align === "right" ? widest / 2 - line.width : -line.width / 2;
    line.codes.forEach((code, index) => {
      const glyph = glyphs.get(code) ?? fallback;
      for (const contour of glyph.contours) {
        const spline = contourSpline(contour, scale, start + line.pens[index]!, top - row * lineHeight);
        if (spline) splines.push(spline);
      }
    });
  });
  const shape = { splines };
  laid.set(params, shape);
  return shape;
}
