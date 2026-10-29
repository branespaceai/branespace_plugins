// @vitest-environment node
import { createRoot } from "solid-js";
import { Vector2 } from "three";
import { describe, expect, it } from "vitest";
import { createSpecs } from "../../src/app/editing";
import { createSplineEditing } from "../../src/app/splines";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { type ShapeNode, type SplineNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { defaults } from "../../src/geometry/objects/params";
import { arcThrough } from "../../src/interaction/creation";
import { lineTool } from "../../src/interaction/lines";
import { createTool, selectTool, transformTool, type SubContext, type ToolContext, type ViewportPointer } from "../../src/interaction/tools";
import { viewCamera } from "../../src/viewports/camera";
import { homeDisplay, homeView } from "../../src/viewports/views";

const grid = newScene().grid;
const top = homeView("top", grid);
const camera = viewCamera(top, 1, 1000).camera;
/** In the home Top view a 200-pixel viewport shows one scene unit per pixel, the origin at its centre. */
const at = (x: number, y: number, extra: Partial<ViewportPointer> = {}): ViewportPointer => ({
  slot: 0, state: top, display: homeDisplay("top"), camera, size: new Vector2(200, 200), point: new Vector2(100 + x, 100 - y),
  add: false, subtract: false, clone: false, ...extra,
});
const setup = (sub?: () => SubContext | undefined) => {
  const session = new DocumentSession(new ComputeClient());
  const prompts: string[] = [];
  const context: ToolContext = {
    session, snapping: () => false, angleSnapping: () => false, constraint: () => "xy", grid: () => grid,
    creationParams: (kind) => defaults(createSpecs(kind)), prompt: (text) => prompts.push(text), region: () => undefined, ...(sub ? { subObject: sub } : {}),
  };
  return { session, context, prompts };
};
const knotsOf = (session: DocumentSession, id = "n1") => (session.stored().nodes.find((node) => node.id === id) as SplineNode).shape.splines.map((spline) =>
  [spline.closed, spline.knots.map((knot) => [knot.type, knot.point[0], knot.point[1]] as const)] as const);

describe("creating shapes", () => {
  it("drags circles, rectangles and stars out on the construction plane", () => {
    const { session, context } = setup();
    const circle = createTool(context, "circle");
    circle.down(at(10, 10)); circle.move(at(30, 10)); circle.up(at(30, 10));
    const made = session.stored().nodes[0] as ShapeNode;
    expect([made.type, made.kind, made.name, made.params.radius, made.transform.position]).toEqual(["shape", "circle", "Circle001", 20, [10, 10, 0]]);
    const rectangle = createTool(context, "rectangle");
    rectangle.down(at(0, 0)); rectangle.move(at(40, -20)); rectangle.up(at(40, -20));
    expect((session.stored().nodes[1] as ShapeNode).params).toMatchObject({ width: 40, length: 20 });
    const star = createTool(context, "star");
    star.down(at(0, 0)); star.move(at(30, 0)); star.up(at(30, 0)); star.move(at(12, 0)); star.down(at(12, 0));
    expect((session.stored().nodes[2] as ShapeNode).params).toMatchObject({ radius1: 30, radius2: 12 });
  });

  it("bends an arc from end to end through the point chosen last", () => {
    expect(arcThrough([10, 0], [-10, 0], [0, 10])).toEqual({ center: [0, 0], radius: 10, from: 0, to: 180 });
    expect(arcThrough([10, 0], [-10, 0], [0, -10])).toEqual({ center: [0, 0], radius: 10, from: 180, to: 360 });
    // Before the middle is chosen, the half circle on the left of the ends.
    expect(arcThrough([0, 0], [20, 0], undefined)).toMatchObject({ center: [10, 0], radius: 10 });
    const { session, context } = setup();
    const arc = createTool(context, "arc");
    arc.down(at(10, 0)); arc.move(at(-10, 0)); arc.up(at(-10, 0)); arc.move(at(0, -10)); arc.down(at(0, -10));
    expect((session.stored().nodes[0] as ShapeNode).params).toMatchObject({ radius: 10, from: 180, to: 360 });
  });

  it("draws a line knot by knot, dragging out curves, and closes it on its first knot", () => {
    const { session, context, prompts } = setup();
    const tool = lineTool(context);
    tool.down(at(0, 0)); tool.up(at(0, 0));
    tool.down(at(20, 0)); tool.move(at(30, 10)); tool.up(at(30, 10));
    tool.move(at(20, 20));
    expect(knotsOf(session)[0]![1]).toHaveLength(3);
    tool.down(at(20, 20)); tool.up(at(20, 20));
    expect(tool.cancel()).toBe(true);
    const drawn = session.stored().nodes[0] as SplineNode;
    expect([drawn.name, drawn.transform.position, knotsOf(session)]).toEqual(["Line001", [0, 0, 0], [[false, [["corner", 0, 0], ["bezier", 20, 0], ["corner", 20, 20]]]]]);
    expect(drawn.shape.splines[0]!.knots[1]!.out).toEqual([10, 10, 0]);
    expect([session.undoLabel(), prompts.at(-1)]).toEqual(["Create Line001", "Created Line001. Click to start another line."]);
    tool.down(at(50, 0)); tool.up(at(50, 0));
    tool.down(at(70, 0)); tool.up(at(70, 0));
    tool.down(at(70, 20)); tool.up(at(70, 20));
    tool.down(at(51, 1));
    expect(knotsOf(session, "n2")).toEqual([[true, [["corner", 0, 0], ["corner", 20, 0], ["corner", 20, 20]]]]);
    // A click alone, then right-click, makes nothing.
    tool.down(at(-50, -50)); tool.up(at(-50, -50));
    tool.cancel();
    expect(session.stored().nodes).toHaveLength(2);
  });
});

describe("editing splines", () => {
  const editing = () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => addNode(scene, nodeFromJson({
      id: "n1", kind: "editable_spline", name: "Line001", color: "#e5a50a",
      splines: [{ closed: false, knots: [["corner", [0, 0, 0]], ["bezier", [20, 0, 0], [-5, 0, 0], [5, 0, 0]], ["corner", [40, 0, 0]]] }],
    })), ["n1"]);
    return createRoot(() => ({ session, splines: createSplineEditing(session, () => undefined, () => false) }));
  };

  it("picks knots, moves them, and pulls a Bezier knot's handles", () => {
    const { session, splines } = editing();
    splines.setLevel("vertex");
    const { context } = setup(splines.context);
    Object.assign(context, { session });
    const select = selectTool({ ...context, session });
    select.down(at(20, 1)); select.up(at(20, 1));
    expect([...splines.context()!.items]).toEqual([1]);
    const move = transformTool({ ...context, session }, "move");
    move.down(at(0, 0)); move.move(at(0, 10)); move.up(at(0, 10));
    // A press on an unselected knot selects it and moves it alone.
    expect(knotsOf(session)[0]![1]).toEqual([["corner", 0, 10], ["bezier", 20, 0], ["corner", 40, 0]]);
    select.down(at(20, 0)); select.up(at(20, 0));
    move.down(at(25, 0)); move.move(at(25, 6)); move.up(at(25, 6));
    const knot = (session.stored().nodes[0] as SplineNode).shape.splines[0]!.knots[1]!;
    expect([knot.point, knot.out, knot.in, session.undoLabel()]).toEqual([[20, 0, 0], [5, 6, 0], [-5, -6, 0], "Move Vertex Handle"]);
  });

  it("refines, welds, deletes and detaches through the panel's commands", () => {
    const { session, splines } = editing();
    splines.setLevel("vertex");
    splines.refineTool().down(at(30, 0));
    expect(knotsOf(session)[0]![1]).toHaveLength(4);
    splines.context()!.select([0]);
    splines.setType("smooth");
    expect(knotsOf(session)[0]![1][0]).toEqual(["smooth", 0, 0]);
    splines.deleteItems();
    expect(knotsOf(session)[0]![1]).toHaveLength(3);
    splines.setLevel("spline");
    splines.context()!.select([0]);
    splines.detach();
    expect(session.stored().nodes.map((node) => [node.name, node.type === "spline" && node.shape.splines.length])).toEqual([["Line001", 0], ["Shape001", 1]]);
  });

  it("turns a parametric shape into an editable spline when a level is chosen, keeping its modifiers", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => addNode(scene, nodeFromJson({
      id: "n1", kind: "circle", name: "Circle001", color: "#3c73c8", params: { radius: 10, steps: 2 }, modifiers: [{ id: "m1", kind: "extrude", params: { amount: 5 } }],
    })), ["n1"]);
    const splines = createRoot(() => createSplineEditing(session, () => undefined, () => false));
    splines.editLevel("segment");
    const node = session.stored().nodes[0] as SplineNode;
    expect([node.type, node.params.steps, node.modifiers.map((entry) => entry.kind), splines.level(), session.undoLabel()]).toEqual(["spline", 2, ["extrude"], "segment", "Convert Circle001 to Editable Spline"]);
  });
});
