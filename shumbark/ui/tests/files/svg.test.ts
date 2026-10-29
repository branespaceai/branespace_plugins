// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { type SplineNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { detectFormat, gatherExport, readModel } from "../../src/files/exchange/formats";
import { ExchangeError, placeModel, type ImportedShape } from "../../src/files/exchange/model";
import { bezierAt, segmentControls, segmentCount, type Shape } from "../../src/geometry/shapes/spline";

const svg = (body: string) => new TextEncoder().encode(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">${body}</svg>`);
const shapes = (body: string) => readModel("drawing.svg", svg(body)).objects as ImportedShape[];
const corners = (shape: Shape) => shape.splines.map((spline) => [spline.closed, spline.knots.map((knot) => [knot.point[0], knot.point[1]])]);
/** Every point the shape's curves pass, at a few steps along each segment. */
const along = (shape: Shape) => shape.splines.flatMap((spline) => Array.from({ length: segmentCount(spline) }, (_, segment) => [0, 0.5].map((t) => bezierAt(segmentControls(spline, segment), t)))).flat();

describe("SVG import", () => {
  it("reads paths, rectangles, circles, lines and polygons as shapes, with Y turned up", () => {
    const read = shapes(`
      <path id="zig" d="M 0 0 L 10 0 l 0 10 H 20 v -5 h 5 V 0 Z"/>
      <rect x="10" y="20" width="30" height="10"/>
      <polygon points="0,0 10,0 5,8"/>
      <polyline points="0 0, 10 10, 20 0"/>
      <line x1="0" y1="0" x2="0" y2="40"/>
      <circle cx="50" cy="50" r="10"/>`);
    expect(read.map((shape) => shape.name)).toEqual(["zig", "", "", "", "", ""]);
    expect(corners(read[0]!.shape)).toEqual([[true, [[0, 0], [10, 0], [10, -10], [20, -10], [20, -5], [25, -5], [25, 0]]]]);
    expect(corners(read[1]!.shape)).toEqual([[true, [[10, -20], [40, -20], [40, -30], [10, -30]]]]);
    expect(corners(read[2]!.shape)).toEqual([[true, [[0, 0], [10, 0], [5, -8]]]]);
    expect(corners(read[3]!.shape)[0]![0]).toBe(false);
    expect(corners(read[4]!.shape)).toEqual([[false, [[0, 0], [0, -40]]]]);
    // A circle of four quarter arcs, every point of its curves on the circle.
    expect(read[5]!.shape.splines[0]!.knots).toHaveLength(4);
    for (const point of along(read[5]!.shape)) expect(Math.hypot(point[0] - 50, point[1] + 50)).toBeCloseTo(10, 2);
  });

  it("follows curves, smooth curves, quadratics and arcs, relative and absolute, and transforms", () => {
    const [curve] = shapes(`<path d="M0,0 C10,10 20,10 30,0 S50,-10 60,0 Q70,10 80,0 T100,0"/>`);
    expect(curve!.shape.splines[0]!.knots.map((knot) => [knot.type, knot.point[0], knot.point[1]])).toEqual([
      ["bezier_corner", 0, 0], ["bezier_corner", 30, 0], ["bezier_corner", 60, 0], ["bezier_corner", 80, 0], ["bezier_corner", 100, 0],
    ]);
    // S reflects the last control point; Y is turned up.
    expect(curve!.shape.splines[0]!.knots[1]!.out).toEqual([10, 10, 0]);
    const [arc] = shapes(`<path d="M10 0 a10 10 0 0 1 -20 0"/>`);
    for (const point of along(arc!.shape)) expect(Math.hypot(point[0], point[1])).toBeCloseTo(10, 2);
    // Arc flags may run into the next number, as compact files write them.
    const [compact] = shapes(`<path d="M0 0a5 5 0 1010 0"/>`);
    expect(compact!.shape.splines[0]!.knots.at(-1)!.point.map((value) => Math.round(value * 1e6) / 1e6 || 0)).toEqual([10, 0, 0]);
    const [moved] = shapes(`<g transform="translate(10 5) scale(2)"><path d="M0 0 L5 0" transform="rotate(90)"/></g>`);
    expect(corners(moved!.shape).map(([closed, points]) => [closed, (points as number[][]).map((point) => point.map((value) => Math.round(value * 1e6) / 1e6 || 0))])).toEqual([[false, [[10, -5], [10, -15]]]]);
  });

  it("leaves out text, pictures, copies, definitions and hidden elements, saying so once", () => {
    const model = readModel("drawing.svg", svg(`
      <defs><path d="M0 0 L1 1"/></defs><text>Logo</text><text>Again</text><image href="a.png"/><use href="#a"/>
      <path d="M0 0 L5 5" style="display: none"/><path d="M0 0 L9 9"/>`));
    expect([model.objects.length, model.format, model.up, model.notes]).toEqual([1, "SVG drawing", "z", [
      "Text was left out; convert it to outlines (paths) in the drawing program first.", "Pictures were left out.", "Copies made with <use> were left out.",
    ]]);
  });

  it("refuses broken files and paths", () => {
    expect(() => readModel("a.svg", new TextEncoder().encode("<svg><path d='M0 0 L'/></svg"))).toThrow(ExchangeError);
    expect(() => shapes(`<path d="M0 0 L 5"/>`)).toThrow("A path in the drawing has malformed data.");
    expect(() => shapes(`<path d="M0 0 Z 5 5"/>`)).toThrow("A path in the drawing has malformed data.");
    expect(() => shapes(`<path d="M0 0 A 5 5 0 2 0 10 0"/>`)).toThrow("A path in the drawing has a malformed arc.");
    expect(() => shapes(`<text>only text</text>`)).toThrow("The drawing has no paths or shapes this release imports.");
    expect([detectFormat("logo.svg", new Uint8Array()), detectFormat("drawing", svg(""))]).toEqual(["svg", "svg"]);
  });

  it("places each shape as an editable spline with its pivot in its middle", () => {
    const model = readModel("drawing.svg", svg(`<rect id="plate" x="10" y="10" width="20" height="10"/><circle cx="0" cy="0" r="5"/>`));
    const placed = placeModel(newScene(), model, { up: "z", scale: 2 });
    const [plate, circle] = placed.scene.nodes as SplineNode[];
    expect([plate!.name, plate!.transform.position, corners(plate!.shape)[0]]).toEqual(["plate", [40, -30, 0], [true, [[-20, 10], [20, 10], [20, -10], [-20, -10]]]]);
    expect([circle!.name, circle!.type, circle!.params.steps]).toEqual(["Shape001", "spline", 6]);
    // Standing up, the drawing faces the Front view.
    const standing = placeModel(newScene(), model, { up: "y", scale: 1 }).scene.nodes[0] as SplineNode;
    expect(standing.transform.position).toEqual([20, 0, -15]);
  });
});

describe("exporting shapes", () => {
  it("exports renderable shapes as their tubes and keeps the rest as empty nodes", () => {
    const shape = (renderable: boolean, id: string) => nodeFromJson({ id, kind: "circle", name: `Circle${id}`, color: "#3c73c8", params: { radius: 10, renderable, sides: 4 } });
    const exported = gatherExport({ ...newScene(), nodes: [shape(true, "n1"), shape(false, "n2")] }, { generator: "test" });
    expect([exported.meshes.length, exported.meshes[0]!.mesh.faceStarts.length - 1, exported.nodes.map((node) => node.mesh)]).toEqual([1, 28 * 4, [0, undefined]]);
  });
});
