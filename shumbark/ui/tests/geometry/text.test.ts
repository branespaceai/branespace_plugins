// @vitest-environment node
import { describe, expect, it } from "vitest";
import { evaluateNode } from "../../src/document/evaluate";
import { type GeometryNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { signedVolume } from "../../src/geometry/mesh/polymesh";
import { MODIFIERS } from "../../src/geometry/modifiers/registry";
import { cleanText, defaults, fitParam } from "../../src/geometry/objects/params";
import { SHAPES } from "../../src/geometry/shapes/parametric";
import type { Shape } from "../../src/geometry/shapes/spline";
import { textShape, TEXT_PARAMS } from "../../src/geometry/shapes/text";

const params = (values: Record<string, unknown> = {}) => ({ ...defaults(SHAPES.text.params), ...values } as ReturnType<typeof defaults>);
const bounds = (shape: Shape) => {
  const xs = shape.splines.flatMap((spline) => spline.knots.map((knot) => knot.point[0]));
  const ys = shape.splines.flatMap((spline) => spline.knots.map((knot) => knot.point[1]));
  return { left: Math.min(...xs), right: Math.max(...xs), bottom: Math.min(...ys), top: Math.max(...ys) };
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

  it("take typed or pasted text with tabs and other control characters as spaces, as files keep it", () => {
    const spec = TEXT_PARAMS.find((item) => item.key === "text")!;
    expect(cleanText(spec, "Name\tPrice\r\nA\u0007B")).toBe("Name Price\nA B");
    expect(fitParam(spec, cleanText(spec, "Name\tPrice"))).toBe("Name Price");
    expect([...cleanText(spec, "x".repeat(1200))].length).toBe(1000);
  });
});
