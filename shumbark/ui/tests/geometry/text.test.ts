// @vitest-environment node
import { describe, expect, it } from "vitest";
import { evaluateNode } from "../../src/document/evaluate";
import { type GeometryNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { faceCount, signedVolume, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { MODIFIERS } from "../../src/geometry/modifiers/registry";
import { cleanText, defaults, fitParam } from "../../src/geometry/objects/params";
import { SHAPES } from "../../src/geometry/shapes/parametric";
import { DEFAULT_INTERPOLATION, shapePolylines, type Shape } from "../../src/geometry/shapes/spline";
import { textShape, TEXT_PARAMS } from "../../src/geometry/shapes/text";

const params = (values: Record<string, unknown> = {}) => ({ ...defaults(SHAPES.text.params), ...values } as ReturnType<typeof defaults>);
const bounds = (shape: Shape) => {
  const xs = shape.splines.flatMap((spline) => spline.knots.map((knot) => knot.point[0]));
  const ys = shape.splines.flatMap((spline) => spline.knots.map((knot) => knot.point[1]));
  return { left: Math.min(...xs), right: Math.max(...xs), bottom: Math.min(...ys), top: Math.max(...ys) };
};

/** Places where a segment of one outline crosses another outline's, the outlines drawn as polylines. */
const crossings = (shape: Shape) => {
  const lines = shapePolylines(shape, DEFAULT_INTERPOLATION).map((line) => Array.from({ length: line.points.length / 3 }, (_, at) => [line.points[at * 3]!, line.points[at * 3 + 1]!] as const));
  let found = 0;
  lines.forEach((one, first) => lines.slice(first + 1).forEach((other) => one.forEach((p, i) => other.forEach((r, j) => {
    const q = one[(i + 1) % one.length]!, s = other[(j + 1) % other.length]!;
    const across = (q[0] - p[0]) * (s[1] - r[1]) - (q[1] - p[1]) * (s[0] - r[0]);
    if (across === 0) return;
    const t = ((r[0] - p[0]) * (s[1] - r[1]) - (r[1] - p[1]) * (s[0] - r[0])) / across, u = ((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / across;
    if (t > 1e-9 && t < 1 - 1e-9 && u > 1e-9 && u < 1 - 1e-9) found += 1;
  }))));
  return found;
};
/** Edges no face runs back along: an open edge, or a T-junction. */
const unmatched = (mesh: PolyMesh) => {
  const edges: string[] = [];
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const from = mesh.faceStarts[face]!, to = mesh.faceStarts[face + 1]!;
    for (let corner = from; corner < to; corner += 1) edges.push(`${mesh.faceVertices[corner]},${mesh.faceVertices[corner + 1 < to ? corner + 1 : from]}`);
  }
  const all = new Set(edges);
  return edges.filter((edge) => !all.has(edge.split(",").reverse().join(","))).length;
};

describe("text shapes", () => {
  it("draw each character's contours at Size, Czech letters and unknown ones included", () => {
    expect(textShape(params({ text: "A" })).splines.length).toBe(2);
    // S and its caron; R, its counter and its caron.
    expect([textShape(params({ text: "Š" })).splines.length, textShape(params({ text: "Ř" })).splines.length]).toEqual([2, 3]);
    // A character the font lacks shows as a question mark.
    expect(textShape(params({ text: "一" })).splines.length).toBe(textShape(params({ text: "?" })).splines.length);
    // DejaVu's capitals stand 1493 units of its 2048 tall; the block is centred on the pivot.
    const capital = bounds(textShape(params({ text: "I", size: 2048 })));
    expect(capital.top - capital.bottom).toBeCloseTo(1493, 0);
    expect((capital.left + capital.right) / 2).toBeCloseTo(0, 6);
    // The same parameters give the same shape object back.
    const same = params({ text: "Hi" });
    expect(textShape(same)).toBe(textShape(same));
  });

  it("kern pairs, space characters by Kerning and lines by Leading", () => {
    const width = (text: string, extra: Record<string, unknown> = {}) => { const box = bounds(textShape(params({ text, ...extra }))); return box.right - box.left; };
    // The font kerns A and V closer than their advances.
    expect(width("AV")).toBeLessThan(width("A") + width("V") + 10);
    expect(width("II", { kerning: 50 }) - width("II")).toBeCloseTo(50, 6);
    const two = bounds(textShape(params({ text: "I\nI", leading: 20 }))), one = bounds(textShape(params({ text: "I" })));
    expect(two.top - two.bottom - (one.top - one.bottom)).toBeCloseTo(((1901 + 483) / 2048) * 100 + 20, 4);
  });

  it("extrude into solids with holes, keep their text in files and refuse control characters", () => {
    const node = nodeFromJson({ id: "n1", kind: "text", name: "Text001", color: "#1a9a70", params: { text: "O", size: 100 },
      modifiers: [{ id: "m1", kind: "extrude", params: { ...defaults(MODIFIERS.extrude.params), amount: 10 } }] }) as GeometryNode;
    const solid = signedVolume(evaluateNode(node).mesh);
    const outer = bounds(textShape(params({ text: "O" })));
    expect(solid).toBeGreaterThan(0);
    // The counter is cut out: less than half the box round the letter.
    expect(solid).toBeLessThan((outer.right - outer.left) * (outer.top - outer.bottom) * 10 * 0.5);
    expect(nodeToJson(nodeFromJson(nodeToJson(node))).params).toMatchObject({ text: "O" });
    const spec = TEXT_PARAMS[0]!;
    expect([fitParam(spec, "two\nlines"), fitParam(spec, "tab\there"), fitParam(spec, "x".repeat(1001))]).toEqual(["two\nlines", "Shumbark", "Shumbark"]);
  });

  it("join a letter's outlines where its accent crosses or lies along them, so it fills and extrudes as one solid", () => {
    const letters = Array.from("ÇçĄąĘęĮįŞşŢţŲų");
    // Ą, ą, ę and į keep their counters or dots; ţ its cedilla, which only touches the t at one point.
    expect(letters.map((letter) => textShape(params({ text: letter })).splines.length)).toEqual([1, 1, 2, 2, 1, 2, 1, 2, 1, 1, 1, 2, 1, 1]);
    for (const letter of letters) expect([letter, crossings(textShape(params({ text: letter })))]).toEqual([letter, 0]);
    // The cedilla's overlap with the C is filled once, and no edge of the solid is left open.
    const extruded = (text: string) => evaluateNode(nodeFromJson({ id: "n1", kind: "text", name: "Text001", color: "#1a9a70", params: { text, size: 2048 },
      modifiers: [{ id: "m1", kind: "extrude", params: { ...defaults(MODIFIERS.extrude.params), amount: 1 } }] }) as GeometryNode).mesh;
    const volume = (text: string) => signedVolume(extruded(text));
    expect(volume("C") + volume("¸") - volume("Ç")).toBeGreaterThan(3000);
    expect(volume("Ç")).toBeGreaterThan(volume("C"));
    expect([unmatched(extruded("Ç")), unmatched(extruded("ę"))]).toEqual([0, 0]);
  });

  it("take typed or pasted text with tabs and other control characters as spaces, as files keep it", () => {
    const spec = TEXT_PARAMS.find((item) => item.key === "text")!;
    expect(cleanText(spec, "Name\tPrice\r\nA\u0007B")).toBe("Name Price\nA B");
    expect(fitParam(spec, cleanText(spec, "Name\tPrice"))).toBe("Name Price");
    expect([...cleanText(spec, "x".repeat(1200))].length).toBe(1000);
  });
});
