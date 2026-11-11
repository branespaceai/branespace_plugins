// @vitest-environment node
import { createSpecs } from "../../src/app/editing";
import { Ray, Vector2, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { defaults } from "../../src/geometry/objects/params";
import { PRIMITIVES } from "../../src/geometry/objects/primitives";
import {
  beginCreation, constructionPlane, creationResult, isDegenerate, measure, nextStep, planePoint, planeRotation, rayHeight, snap,
} from "../../src/interaction/creation";
import { pickables, pickRegion, pickSurface, pickWire } from "../../src/interaction/picking";
import { combine, createTool, selectTool, transformTool, type Constraint, type ToolContext, type ViewportPointer } from "../../src/interaction/tools";
import { viewCamera, viewRay } from "../../src/viewports/camera";
import { homeDisplay, homeView, viewType, type ViewState } from "../../src/viewports/views";

const grid = newScene().grid;
const top = homeView("top", grid);
const size = new Vector2(200, 200);
/** In the home Top view a 200-pixel viewport shows one scene unit per pixel, with the origin at its centre. */
const pointer = (state: ViewState, x: number, y: number, extra: Partial<ViewportPointer> = {}): ViewportPointer => ({
  slot: 0, state, display: homeDisplay(viewType(state)), camera: viewCamera(state, 1, 1000).camera,
  size, point: new Vector2(x, y), add: false, subtract: false, clone: false, ...extra,
});
const box = (id: string, x = 0) => ({ ...(nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70" }) as PrimitiveNode), transform: { position: [x, 0, 0] as const, rotation: [0, 0, 0] as const, scale: [1, 1, 1] as const } });
const sessionWith = (...nodes: PrimitiveNode[]) => {
  const session = new DocumentSession(new ComputeClient());
  if (nodes.length) session.apply("Setup", (scene) => nodes.reduce(addNode, scene));
  return session;
};
const context = (session: DocumentSession, snapping = false, constraint: Constraint = "xy", angleSnapping = false): ToolContext => ({
  session, snapping: () => snapping, angleSnapping: () => angleSnapping, constraint: () => constraint, grid: () => grid,
  creationParams: (kind) => defaults(createSpecs(kind)), prompt: () => undefined, region: () => undefined,
});

describe("construction planes and creation steps", () => {
  it("build on the plane each view faces, with matching object axes", () => {
    expect(constructionPlane(top).normal).toEqual([0, 0, 1]);
    expect(constructionPlane(homeView("front", grid)).normal).toEqual([0, -1, 0]);
    expect(constructionPlane(homeView("perspective", grid)).normal).toEqual([0, 0, 1]);
    expect(planeRotation(constructionPlane(top))).toEqual([0, 0, 0]);
    expect(planeRotation(constructionPlane(homeView("front", grid)))).toEqual([90, 0, 0]);
    expect(planeRotation(constructionPlane(homeView("left", grid)))).toEqual([90, 0, -90]);
  });

  it("measure a box's base and height, and centre it on the base", () => {
    let creation = beginCreation("box", constructionPlane(top), [10, 20]);
    creation = measure(creation, { point: [40, -10], height: 0 });
    creation = nextStep(creation)!;
    creation = measure(creation, { point: [0, 0], height: -30 });
    expect(nextStep(creation)).toBeUndefined();
    const { params, transform } = creationResult(creation, defaults(PRIMITIVES.box.params));
    expect(params).toMatchObject({ width: 30, length: 30, height: -30, width_segments: 1 });
    expect(transform).toEqual({ position: [25, 5, 0], rotation: [0, 0, 0], scale: [1, 1, 1] });
    const front = creationResult(measure(beginCreation("plane", constructionPlane(homeView("front", grid)), [0, 0]), { point: [20, 10], height: 0 }), defaults(PRIMITIVES.plane.params));
    expect(front.transform.position).toEqual([10, 0, 5]);
  });

  it("follow each kind's steps: a square base, a cone's three steps and a torus's tube radius", () => {
    const square = measure(beginCreation("box", constructionPlane(top), [0, 0]), { point: [10, -4], height: 0, square: true });
    expect(square.corner).toEqual([10, -10]);
    let cone = measure(beginCreation("cone", constructionPlane(top), [0, 0]), { point: [3, 4], height: 0 });
    cone = measure(nextStep(cone)!, { point: [0, 0], height: 12 });
    cone = measure(nextStep(cone)!, { point: [0, 2], height: 99 });
    expect(nextStep(cone)).toBeUndefined();
    expect(creationResult(cone, defaults(PRIMITIVES.cone.params)).params).toMatchObject({ radius1: 5, height: 12, radius2: 2 });
    const torus = measure(nextStep(measure(beginCreation("torus", constructionPlane(top), [0, 0]), { point: [20, 0], height: 0 }))!, { point: [26, 0], height: 0 });
    expect([torus.radius, torus.radius2]).toEqual([20, 6]);
  });

  it("create nothing from a click without a drag", () => {
    expect(isDegenerate(beginCreation("sphere", constructionPlane(top), [5, 5]))).toBe(true);
    expect(isDegenerate(measure(beginCreation("box", constructionPlane(top), [0, 0]), { point: [10, 0], height: 0 }))).toBe(true);
  });

  it("meet the plane and measure heights along its normal", () => {
    const plane = constructionPlane(top);
    expect(rayHeight(new Ray(new Vector3(0, -100, 30), new Vector3(0, 1, 0)), plane, [0, 0])).toBeCloseTo(30);
    expect(rayHeight(new Ray(new Vector3(0, 0, 100), new Vector3(0, 0, -1)), plane, [0, 0])).toBeUndefined();
    expect(planePoint(new Ray(new Vector3(0, 0, 10), new Vector3(0, 0, 1)), plane, false)).toBeUndefined();
    expect(planePoint(new Ray(new Vector3(3, 4, 10), new Vector3(0, 0, -1)), plane, false)).toEqual([3, 4]);
    expect([snap(12.4, 10), snap(17, 10), snap(0.26, 0.1)]).toEqual([10, 20, 0.3]);
  });
});

describe("picking", () => {
  const scene = { ...newScene(), nodes: [box("n1"), box("n2", 200)] };
  const wide: ViewState = { kind: "ortho", type: "top", target: [0, 0, 0], halfHeight: 300 };
  const camera = viewCamera(wide, 1, 1000).camera;
  /** In `wide`, one pixel is three units: x pixels = 100 + x units / 3. */
  const px = (units: number) => 100 + units / 3;

  it("hit the first surface along the ray in shaded views", () => {
    expect(pickSurface(pickables(scene), viewRay(camera, { x: 0, y: 0 }), true)).toBe("n1");
    expect(pickSurface(pickables(scene), viewRay(camera, { x: (px(200) - 100) / 100, y: 0 }), true)).toBe("n2");
    expect(pickSurface(pickables(scene), viewRay(camera, { x: 0.9, y: 0.9 }), true)).toBeUndefined();
    const perspective = homeView("perspective", grid);
    expect(pickSurface(pickables(scene), viewRay(viewCamera(perspective, 1).camera, { x: 0, y: 0 }), false)).toBe("n1");
  });

  it("hit wires within a few pixels in wireframe views, but not the inside of an outline", () => {
    expect(pickWire(pickables(scene), camera, size, new Vector2(px(-25) + 2, 100))).toBe("n1");
    expect(pickWire(pickables(scene), camera, size, new Vector2(100, 100))).toBeUndefined();
  });

  it("select what a region touches", () => {
    expect(pickRegion(pickables(scene), camera, size, { x0: px(150), y0: 50, x1: px(260), y1: 150 })).toEqual(["n2"]);
    expect(pickRegion(pickables(scene), camera, size, { x0: px(20), y0: 95, x1: px(30), y1: 105 })).toEqual(["n1"]);
    expect(pickRegion(pickables(scene), camera, size, { x0: px(-5), y0: 98, x1: px(5), y1: 102 })).toEqual([]);
  });

  it("combine clicks and regions with the current selection", () => {
    expect(combine(["a"], ["b"], { add: false, subtract: false }, true)).toEqual(["b"]);
    expect(combine(["a", "b"], ["b"], { add: true, subtract: false }, true)).toEqual(["a"]);
    expect(combine(["a"], ["a", "b"], { add: true, subtract: false }, false)).toEqual(["a", "b"]);
    expect(combine(["a", "b"], ["a"], { add: false, subtract: true }, false)).toEqual(["b"]);
  });
});

describe("pointer tools", () => {
  it("create a box by dragging its base and clicking its height, as one undo step", () => {
    const session = sessionWith();
    const tool = createTool(context(session), "box");
    expect(tool.down(pointer(top, 100, 100))).toBe(true);
    tool.move(pointer(top, 130, 70));
    tool.up(pointer(top, 130, 70));
    expect(tool.engaged()).toBe(true);
    tool.move(pointer(top, 130, 50));
    expect(session.dirty()).toBe(true);
    expect(tool.down(pointer(top, 130, 50))).toBe(false);
    expect(tool.engaged()).toBe(false);
    const created = session.scene().nodes[0] as PrimitiveNode;
    expect(created).toMatchObject({ id: "n1", name: "Box001", kind: "box", params: { width: 30, length: 30, height: 20 } });
    expect(created.transform.position).toEqual([15, 15, 0]);
    expect([session.selection(), session.undoLabel()]).toEqual([["n1"], "Create Box001"]);
  });

  it("drop the object on a click without a drag or a right-click, and snap to the grid", () => {
    const session = sessionWith();
    const tool = createTool(context(session, true), "sphere");
    tool.down(pointer(top, 100, 100));
    tool.up(pointer(top, 101, 100));
    expect([session.scene().nodes.length, session.undoLabel()]).toEqual([0, undefined]);
    tool.down(pointer(top, 103, 98));
    tool.move(pointer(top, 100, 130));
    expect(tool.cancel()).toBe(true);
    expect(session.scene().nodes.length).toBe(0);
    tool.down(pointer(top, 103, 98));
    tool.up(pointer(top, 117, 98));
    expect(session.scene().nodes[0]).toMatchObject({ params: { radius: 20 }, transform: { position: [0, 0, 0] } });
  });

  it("select by clicking and by region, and move the selection", () => {
    const session = sessionWith(box("n1"), box("n2", 60));
    const select = selectTool(context(session));
    const click = (x: number, y: number, extra: Partial<ViewportPointer> = {}) => {
      const at = pointer(top, x, y, { display: homeDisplay("perspective"), ...extra });
      select.down(at);
      select.up(at);
    };
    click(100, 100);
    expect(session.selection()).toEqual(["n1"]);
    click(160, 100, { add: true });
    expect(session.selection()).toEqual(["n1", "n2"]);
    click(100, 100, { add: true });
    expect(session.selection()).toEqual(["n2"]);
    click(40, 40);
    expect(session.selection()).toEqual([]);
    select.down(pointer(top, 10, 10));
    select.move(pointer(top, 190, 190));
    select.up(pointer(top, 190, 190));
    expect(session.selection()).toEqual(["n1", "n2"]);

    const move = transformTool(context(session), "move");
    const shaded = { display: homeDisplay("perspective") };
    expect(move.down(pointer(top, 160, 100, shaded))).toBe(true);
    move.move(pointer(top, 170, 80, shaded));
    move.up(pointer(top, 170, 80, shaded));
    const positions = session.scene().nodes.map((node) => (node as PrimitiveNode).transform.position);
    expect(positions).toEqual([[10, 20, 0], [70, 20, 0]]);
    expect(session.undoLabel()).toBe("Move 2 Objects");
  });

  it("take an object out of the selection with Ctrl and Shift, a click or a region, moving nothing", () => {
    const session = sessionWith(box("n1"), box("n2", 60));
    session.select(["n1", "n2"]);
    const move = transformTool(context(session), "move");
    const shaded = { display: homeDisplay("perspective"), subtract: true };
    // Pressing a selected object takes it out; an unselected one is left alone; neither press drags.
    expect([move.down(pointer(top, 160, 100, shaded)), session.selection()]).toEqual([false, ["n1"]]);
    expect([move.down(pointer(top, 160, 100, shaded)), session.selection()]).toEqual([false, ["n1"]]);
    const select = selectTool(context(session));
    session.select(["n1", "n2"]);
    select.down(pointer(top, 130, 10, { subtract: true }));
    select.move(pointer(top, 190, 190, { subtract: true }));
    select.up(pointer(top, 190, 190, { subtract: true }));
    expect([session.selection(), session.scene().nodes.map((node) => (node as PrimitiveNode).transform.position)]).toEqual([["n1"], [[0, 0, 0], [60, 0, 0]]]);
  });
});

describe("transform tools", () => {
  const shaded = { display: homeDisplay("perspective") };
  const drag = (tool: ReturnType<typeof transformTool>, from: [number, number], to: [number, number], extra: Partial<ViewportPointer> = {}) => {
    expect(tool.down(pointer(top, from[0], from[1], { ...shaded, ...extra }))).toBe(true);
    tool.move(pointer(top, to[0], to[1], { ...shaded, ...extra }));
    tool.up(pointer(top, to[0], to[1], { ...shaded, ...extra }));
  };
  const at = (session: DocumentSession, id: string) => (session.scene().nodes.find((node) => node.id === id) as PrimitiveNode).transform;

  it("rotate about the view's axis, or a constrained one, in snapped steps when asked", () => {
    const session = sessionWith(box("n1"));
    drag(transformTool(context(session), "rotate"), [100, 100], [100, -80]);
    expect([at(session, "n1").rotation, session.undoLabel()]).toEqual([[0, 0, 90], "Rotate Box n1"]);
    session.undo();
    drag(transformTool(context(session, false, "xy", true), "rotate"), [100, 100], [100, 87]);
    expect(at(session, "n1").rotation).toEqual([0, 0, 5]);
    session.undo();
    drag(transformTool(context(session, false, "x"), "rotate"), [100, 100], [100, 40]);
    expect(at(session, "n1").rotation).toEqual([30, 0, 0]);
  });

  it("scale up as the pointer goes up, several objects about their shared centre", () => {
    const session = sessionWith(box("n1", -50), box("n2", 50));
    session.select(["n1", "n2"]);
    drag(transformTool(context(session), "scale"), [50, 100], [50, 100 - Math.log(2) / 0.01]);
    expect([at(session, "n1").scale[0], at(session, "n1").position[0], at(session, "n2").position[0]].map((value) => Math.round(value * 1000) / 1000))
      .toEqual([2, -100, 100]);
    expect(session.undoLabel()).toBe("Scale 2 Objects");
  });

  it("move along one axis, or along the view's normal looking straight at it", () => {
    const session = sessionWith(box("n1"));
    drag(transformTool(context(session, false, "x"), "move"), [100, 100], [130, 60]);
    expect(at(session, "n1").position).toEqual([30, 0, 0]);
    drag(transformTool(context(session, false, "z"), "move"), [130, 100], [130, 80]);
    expect(at(session, "n1").position).toEqual([30, 0, 20]);
  });

  it("move a copy with Shift and leave no copy after a Shift-click", () => {
    const session = sessionWith(box("n1"));
    const tool = transformTool(context(session), "move");
    tool.down(pointer(top, 100, 100, { ...shaded, clone: true }));
    tool.move(pointer(top, 101, 100, { ...shaded, clone: true }));
    tool.up(pointer(top, 101, 100, { ...shaded, clone: true }));
    expect([session.scene().nodes.length, session.undoLabel()]).toEqual([1, "Setup"]);
    drag(tool, [100, 100], [140, 100], { clone: true });
    expect(session.scene().nodes.map((node) => [node.id, node.name, (node as PrimitiveNode).transform.position[0]]))
      .toEqual([["n1", "Box n1", 0], ["n2", "Box n002", 40]]);
    expect([session.selection(), session.undoLabel()]).toEqual([["n2"], "Clone Box n1"]);
  });
});
