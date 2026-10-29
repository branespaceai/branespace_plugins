/**
 * SVG drawings as shapes: each path, rectangle, circle, ellipse, line, polyline and polygon becomes an editable
 * spline, its subpaths its splines, with the file's transforms applied and Y turned up (SVG's runs down). Arcs
 * become Bezier pieces of at most a quarter turn, quadratic curves cubic ones; one SVG user unit is one scene unit
 * before the Import dialog's scale. Text, images, <use> copies and what definitions, clip paths, masks, markers,
 * patterns and symbols hold are left out, each said once. The file is untrusted: it is parsed as inert XML
 * (nothing in it runs or loads), and every number is checked.
 */
import { makeKnot, type Knot, type Shape, type Spline, type Vec3 } from "../../geometry/shapes/spline";
import { ExchangeError, type ImportedModel, type ImportedObject } from "./model";

/** a, b, c, d, e, f: x' = a x + c y + e, y' = b x + d y + f, as SVG writes matrices. */
type Affine = readonly [number, number, number, number, number, number];
const IDENTITY: Affine = [1, 0, 0, 1, 0, 0];
const multiply = (m: Affine, n: Affine): Affine => [
  m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3],
  m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5],
];
type Point = readonly [number, number];

/** Elements whose content is never drawn where it stands. */
const UNDRAWN = new Set(["defs", "clipPath", "mask", "marker", "pattern", "symbol", "style", "script", "metadata", "title", "desc", "linearGradient", "radialGradient", "filter", "foreignObject"]);
/** The most elements and path commands an import reads, so a hostile file cannot run the page out of memory. */
const MAX_ELEMENTS = 200_000;
const MAX_COMMANDS = 2_000_000;
const UNITS: Readonly<Record<string, number>> = { "": 1, px: 1, pt: 4 / 3, pc: 16, mm: 96 / 25.4, cm: 96 / 2.54, in: 96 };

export const isSvgText = (start: string) => /^(<\?xml[^>]*>\s*)?(<!--[\s\S]*?-->\s*)*(<!DOCTYPE\s+svg[^>]*>\s*)?<svg[\s>]/i.test(start);

/** One subpath at a time: knots with their handles, in the file's own coordinates. */
class PathBuilder {
  readonly splines: Spline[] = [];
  #knots: { point: Point; in: Point; out: Point }[] = [];
  #start: Point = [0, 0];
  current: Point = [0, 0];

  moveTo(point: Point): void {
    this.#finish(false);
    this.#knots = [{ point, in: [0, 0], out: [0, 0] }];
    this.#start = point;
    this.current = point;
  }
  lineTo(point: Point): void { this.cubicTo(this.current, point, point); }
  cubicTo(c1: Point, c2: Point, point: Point): void {
    if (this.#knots.length === 0) this.#knots = [{ point: this.current, in: [0, 0], out: [0, 0] }];
    const last = this.#knots.at(-1)!;
    last.out = [c1[0] - last.point[0], c1[1] - last.point[1]];
    this.#knots.push({ point, in: [c2[0] - point[0], c2[1] - point[1]], out: [0, 0] });
    this.current = point;
  }
  close(): void {
    this.#finish(true);
    this.current = this.#start;
  }
  end(): void { this.#finish(false); }

  #finish(closed: boolean): void {
    const knots = this.#knots;
    this.#knots = [];
    if (closed && knots.length > 1) {
      // A path that came back to its start ends on its first knot: the two are one.
      const first = knots[0]!, last = knots.at(-1)!;
      if (Math.hypot(first.point[0] - last.point[0], first.point[1] - last.point[1]) < 1e-9) { first.in = last.in; knots.pop(); }
    }
    if (knots.length < 2) return;
    this.splines.push({ closed, knots: knots.map((knot): Knot => {
      const curved = knot.in[0] !== 0 || knot.in[1] !== 0 || knot.out[0] !== 0 || knot.out[1] !== 0;
      return curved ? makeKnot("bezier_corner", [knot.point[0], knot.point[1], 0], [knot.in[0], knot.in[1], 0], [knot.out[0], knot.out[1], 0]) : makeKnot("corner", [knot.point[0], knot.point[1], 0]);
    }) });
  }

  /** An elliptical arc to `to`, as SVG draws it (endpoint form, implementation notes F.6.5). */
  arcTo(radii: Point, rotation: number, large: boolean, sweep: boolean, to: Point): void {
    const [x1, y1] = this.current, [x2, y2] = to;
    let rx = Math.abs(radii[0]), ry = Math.abs(radii[1]);
    if (x1 === x2 && y1 === y2) return;
    if (rx === 0 || ry === 0) return this.lineTo(to);
    const phi = (rotation * Math.PI) / 180, cos = Math.cos(phi), sin = Math.sin(phi);
    const dx = (x1 - x2) / 2, dy = (y1 - y2) / 2;
    const xp = cos * dx + sin * dy, yp = -sin * dx + cos * dy;
    const fit = (xp * xp) / (rx * rx) + (yp * yp) / (ry * ry);
    if (fit > 1) { rx *= Math.sqrt(fit); ry *= Math.sqrt(fit); }
    const top = rx * rx * ry * ry - rx * rx * yp * yp - ry * ry * xp * xp, bottom = rx * rx * yp * yp + ry * ry * xp * xp;
    const coefficient = (large === sweep ? -1 : 1) * Math.sqrt(Math.max(0, top / bottom));
    const cxp = (coefficient * rx * yp) / ry, cyp = (-coefficient * ry * xp) / rx;
    const cx = cos * cxp - sin * cyp + (x1 + x2) / 2, cy = sin * cxp + cos * cyp + (y1 + y2) / 2;
    const angle = (ux: number, uy: number, vx: number, vy: number) => Math.atan2(ux * vy - uy * vx, ux * vx + uy * vy);
    const start = angle(1, 0, (xp - cxp) / rx, (yp - cyp) / ry);
    let delta = angle((xp - cxp) / rx, (yp - cyp) / ry, (-xp - cxp) / rx, (-yp - cyp) / ry);
    if (!sweep && delta > 0) delta -= Math.PI * 2;
    if (sweep && delta < 0) delta += Math.PI * 2;
    const pieces = Math.max(1, Math.ceil(Math.abs(delta) / (Math.PI / 2) - 1e-9));
    const step = delta / pieces, k = (4 / 3) * Math.tan(step / 4);
    const place = (t: number): Point => [cx + rx * Math.cos(t) * cos - ry * Math.sin(t) * sin, cy + rx * Math.cos(t) * sin + ry * Math.sin(t) * cos];
    const turn = (t: number): Point => [-rx * Math.sin(t) * cos - ry * Math.cos(t) * sin, -rx * Math.sin(t) * sin + ry * Math.cos(t) * cos];
    for (let piece = 0; piece < pieces; piece += 1) {
      const a = start + step * piece, b = a + step;
      const p1 = piece === 0 ? this.current : place(a), p2 = piece === pieces - 1 ? to : place(b);
      const d1 = turn(a), d2 = turn(b);
      this.cubicTo([p1[0] + k * d1[0], p1[1] + k * d1[1]], [p2[0] - k * d2[0], p2[1] - k * d2[1]], p2);
    }
  }
}

/** Numbers and single-letter commands of a path's data, with arc flags read one digit at a time. */
class PathReader {
  #at = 0;
  constructor(private readonly text: string) {}
  #skip(): void { while (this.#at < this.text.length && /[\s,]/.test(this.text[this.#at]!)) this.#at += 1; }
  done(): boolean { this.#skip(); return this.#at >= this.text.length; }
  command(): string | undefined {
    this.#skip();
    const letter = this.text[this.#at];
    if (letter && /[MmLlHhVvCcSsQqTtAaZz]/.test(letter)) { this.#at += 1; return letter; }
    return undefined;
  }
  number(): number {
    this.#skip();
    const match = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?/.exec(this.text.slice(this.#at, this.#at + 64));
    if (!match) throw new ExchangeError("A path in the drawing has malformed data.");
    this.#at += match[0].length;
    const value = Number(match[0]);
    if (!Number.isFinite(value)) throw new ExchangeError("A path in the drawing has a number out of range.");
    return value;
  }
  flag(): boolean {
    this.#skip();
    const digit = this.text[this.#at];
    if (digit !== "0" && digit !== "1") throw new ExchangeError("A path in the drawing has a malformed arc.");
    this.#at += 1;
    return digit === "1";
  }
  /** Whether more numbers follow, so the last command repeats. */
  more(): boolean { this.#skip(); return this.#at < this.text.length && /[\d.+-]/.test(this.text[this.#at]!); }
}

function readPath(data: string, builder: PathBuilder, budget: { commands: number }): void {
  const reader = new PathReader(data);
  let command: string | undefined;
  let lastCubic: Point | undefined, lastQuadratic: Point | undefined;
  while (!reader.done()) {
    const next = reader.command();
    if (next) command = next;
    // Only commands that take numbers repeat; numbers after a Z are malformed.
    else if (!command || !reader.more() || command.toUpperCase() === "Z") throw new ExchangeError("A path in the drawing has malformed data.");
    if ((budget.commands -= 1) < 0) throw new ExchangeError(`The drawing has more than ${MAX_COMMANDS.toLocaleString("en-US")} path commands.`);
    const relative = command === command!.toLowerCase();
    const [ox, oy] = relative ? builder.current : [0, 0];
    const point = (): Point => { const x = reader.number(), y = reader.number(); return [ox + x, oy + y]; };
    const upper = command!.toUpperCase();
    let cubic: Point | undefined, quadratic: Point | undefined;
    switch (upper) {
      case "M": builder.moveTo(point()); command = relative ? "l" : "L"; break;
      case "L": builder.lineTo(point()); break;
      case "H": { const x = reader.number(); builder.lineTo([relative ? builder.current[0] + x : x, builder.current[1]]); break; }
      case "V": { const y = reader.number(); builder.lineTo([builder.current[0], relative ? builder.current[1] + y : y]); break; }
      case "C": { const c1 = point(), c2 = point(), to = point(); builder.cubicTo(c1, c2, to); cubic = c2; break; }
      case "S": {
        const [x, y] = builder.current;
        const c1: Point = lastCubic ? [2 * x - lastCubic[0], 2 * y - lastCubic[1]] : [x, y];
        const c2 = point(), to = point();
        builder.cubicTo(c1, c2, to);
        cubic = c2;
        break;
      }
      case "Q": case "T": {
        const [x, y] = builder.current;
        const q: Point = upper === "Q" ? point() : lastQuadratic ? [2 * x - lastQuadratic[0], 2 * y - lastQuadratic[1]] : [x, y];
        const to = point();
        builder.cubicTo([x + (2 / 3) * (q[0] - x), y + (2 / 3) * (q[1] - y)], [to[0] + (2 / 3) * (q[0] - to[0]), to[1] + (2 / 3) * (q[1] - to[1])], to);
        quadratic = q;
        break;
      }
      case "A": {
        const rx = reader.number(), ry = reader.number(), rotation = reader.number(), large = reader.flag(), sweep = reader.flag();
        builder.arcTo([rx, ry], rotation, large, sweep, point());
        break;
      }
      case "Z": builder.close(); break;
    }
    lastCubic = cubic;
    lastQuadratic = quadratic;
  }
  builder.end();
}

function parseTransform(value: string | null): Affine {
  if (!value) return IDENTITY;
  let matrix = IDENTITY;
  const pattern = /(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^)]*)\)/g;
  for (const [, name, list] of value.matchAll(pattern)) {
    const n = (list ?? "").split(/[\s,]+/).filter(Boolean).map(Number);
    if (!n.every(Number.isFinite)) throw new ExchangeError("The drawing has a malformed transform.");
    const radians = ((n[0] ?? 0) * Math.PI) / 180;
    let step: Affine = IDENTITY;
    if (name === "matrix" && n.length === 6) step = n as unknown as Affine;
    else if (name === "translate") step = [1, 0, 0, 1, n[0] ?? 0, n[1] ?? 0];
    else if (name === "scale") step = [n[0] ?? 1, 0, 0, n[1] ?? n[0] ?? 1, 0, 0];
    else if (name === "rotate") {
      const [cx, cy] = [n[1] ?? 0, n[2] ?? 0];
      step = multiply(multiply([1, 0, 0, 1, cx, cy], [Math.cos(radians), Math.sin(radians), -Math.sin(radians), Math.cos(radians), 0, 0]), [1, 0, 0, 1, -cx, -cy]);
    } else if (name === "skewX") step = [1, 0, Math.tan(radians), 1, 0, 0];
    else if (name === "skewY") step = [1, Math.tan(radians), 0, 1, 0, 0];
    matrix = multiply(matrix, step);
  }
  return matrix;
}

/** A length attribute in user units; percentages and missing values give the fallback. */
function lengthOf(element: Element, name: string, fallback = 0): number {
  const raw = element.getAttribute(name)?.trim();
  const match = raw ? /^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)\s*(px|pt|pc|mm|cm|in)?$/.exec(raw) : null;
  const value = match ? Number(match[1]) * UNITS[match[2] ?? ""]! : fallback;
  return Number.isFinite(value) ? value : fallback;
}

/** The splines an element draws, in its own coordinates. */
function elementSplines(element: Element, budget: { commands: number }): Spline[] {
  const builder = new PathBuilder();
  const length = (name: string, fallback = 0) => lengthOf(element, name, fallback);
  switch (element.localName) {
    case "path": readPath(element.getAttribute("d") ?? "", builder, budget); break;
    case "rect": {
      const x = length("x"), y = length("y"), width = length("width"), height = length("height");
      if (!(width > 0 && height > 0)) break;
      const given = (name: string) => element.hasAttribute(name) && length(name) >= 0;
      let rx = given("rx") ? length("rx") : given("ry") ? length("ry") : 0, ry = given("ry") ? length("ry") : rx;
      rx = Math.min(rx, width / 2); ry = Math.min(ry, height / 2);
      if (rx > 0 && ry > 0) {
        builder.moveTo([x + rx, y]);
        builder.lineTo([x + width - rx, y]); builder.arcTo([rx, ry], 0, false, true, [x + width, y + ry]);
        builder.lineTo([x + width, y + height - ry]); builder.arcTo([rx, ry], 0, false, true, [x + width - rx, y + height]);
        builder.lineTo([x + rx, y + height]); builder.arcTo([rx, ry], 0, false, true, [x, y + height - ry]);
        builder.lineTo([x, y + ry]); builder.arcTo([rx, ry], 0, false, true, [x + rx, y]);
      } else {
        builder.moveTo([x, y]); builder.lineTo([x + width, y]); builder.lineTo([x + width, y + height]); builder.lineTo([x, y + height]);
      }
      builder.close();
      break;
    }
    case "circle": case "ellipse": {
      const cx = length("cx"), cy = length("cy");
      const rx = element.localName === "circle" ? length("r") : length("rx"), ry = element.localName === "circle" ? rx : length("ry");
      if (!(rx > 0 && ry > 0)) break;
      builder.moveTo([cx + rx, cy]);
      builder.arcTo([rx, ry], 0, false, true, [cx, cy + ry]); builder.arcTo([rx, ry], 0, false, true, [cx - rx, cy]);
      builder.arcTo([rx, ry], 0, false, true, [cx, cy - ry]); builder.arcTo([rx, ry], 0, false, true, [cx + rx, cy]);
      builder.close();
      break;
    }
    case "line": builder.moveTo([length("x1"), length("y1")]); builder.lineTo([length("x2"), length("y2")]); builder.end(); break;
    case "polyline": case "polygon": {
      const numbers = (element.getAttribute("points") ?? "").trim().split(/[\s,]+/).filter(Boolean).map(Number);
      if (!numbers.every(Number.isFinite)) throw new ExchangeError("A polyline in the drawing has malformed points.");
      for (let index = 0; index + 1 < numbers.length; index += 2) {
        const point: Point = [numbers[index]!, numbers[index + 1]!];
        if (index === 0) builder.moveTo(point); else builder.lineTo(point);
      }
      if (element.localName === "polygon") builder.close(); else builder.end();
      break;
    }
  }
  return builder.splines;
}

/** Splines in the file's frame, Y turned up: points as points, handles as directions. */
function placed(splines: readonly Spline[], m: Affine): Spline[] {
  const point = (p: Vec3): Vec3 => [m[0] * p[0] + m[2] * p[1] + m[4], -(m[1] * p[0] + m[3] * p[1] + m[5]) || 0, 0];
  const direction = (v: Vec3): Vec3 => [m[0] * v[0] + m[2] * v[1], -(m[1] * v[0] + m[3] * v[1]) || 0, 0];
  return splines.map((spline) => ({ closed: spline.closed, knots: spline.knots.map((knot) => makeKnot(knot.type, point(knot.point), direction(knot.in), direction(knot.out))) }));
}

export function readSvg(text: string): ImportedModel {
  if (typeof DOMParser === "undefined") throw new ExchangeError("This browser cannot read SVG files here.");
  const document = new DOMParser().parseFromString(text, "image/svg+xml");
  const root = document.documentElement;
  if (document.getElementsByTagName("parsererror").length > 0 || root.localName !== "svg") throw new ExchangeError("The file is not a well-formed SVG drawing.");
  const objects: ImportedObject[] = [];
  const notes = new Set<string>();
  const budget = { commands: MAX_COMMANDS };
  let elements = 0;
  const hidden = (element: Element) => element.getAttribute("display") === "none" || /(^|;)\s*display\s*:\s*none/.test(element.getAttribute("style") ?? "");
  const visit = (element: Element, matrix: Affine) => {
    if ((elements += 1) > MAX_ELEMENTS) throw new ExchangeError(`The drawing has more than ${MAX_ELEMENTS.toLocaleString("en-US")} elements.`);
    const name = element.localName;
    if (UNDRAWN.has(name) || hidden(element)) return;
    if (name === "text") return void notes.add("Text was left out; convert it to outlines (paths) in the drawing program first.");
    if (name === "image") return void notes.add("Pictures were left out.");
    if (name === "use") return void notes.add("Copies made with <use> were left out.");
    let local = multiply(matrix, parseTransform(element.getAttribute("transform")));
    // A nested drawing stands where its x and y put it.
    if (name === "svg" && element !== root) local = multiply(local, [1, 0, 0, 1, lengthOf(element, "x"), lengthOf(element, "y")]);
    const splines = elementSplines(element, budget);
    // Shapes without an id are named Shape001 and so on as they join the scene.
    if (splines.length) objects.push({ kind: "shape", name: element.getAttribute("id") ?? "", shape: { splines: placed(splines, local) } satisfies Shape });
    for (const child of element.children) visit(child, local);
  };
  visit(root, IDENTITY);
  if (objects.length === 0) throw new ExchangeError("The drawing has no paths or shapes this release imports.");
  return { format: "SVG drawing", objects, materials: [], up: "z", notes: [...notes] };
}
