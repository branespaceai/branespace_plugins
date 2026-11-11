// @vitest-environment node
import { Ray, Vector2, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { createSpecs } from "../../src/app/editing";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { defaults } from "../../src/geometry/objects/params";
import { constrainedOffset, constrainedPoint, nextPlane, snapOffset, type Constraint } from "../../src/interaction/constraints";
import { gizmoHandleAt, transformCenter } from "../../src/interaction/gizmo";
import { transformTool, type ToolContext, type ViewportPointer } from "../../src/interaction/tools";
import { viewCamera } from "../../src/viewports/camera";
import { homeDisplay, homeView, viewFrame, type ViewState } from "../../src/viewports/views";

const grid = newScene().grid;
const top = homeView("top", grid);
const size = new Vector2(200, 200);
/** The home Top view shows one unit per pixel, the origin at the centre; the gizmo's axes are 84 pixels long. */
const at = (x: number, y: number, state: ViewState = top, extra: Partial<ViewportPointer> = {}): ViewportPointer => ({
  slot: 0, state, display: homeDisplay("top"), camera: viewCamera(state, 1, 1000).camera, size, point: new Vector2(x, y),
  add: false, subtract: false, clone: false, ...extra,
});
const close = (a: readonly number[], b: readonly number[]) => a.forEach((value, index) => expect(value).toBeCloseTo(b[index]!, 6));

describe("constraints", () => {
  it("go round the planes and move in planes and along axes through the transform centre", () => {
    expect([nextPlane("x"), nextPlane("xy"), nextPlane("yz"), nextPlane("zx")]).toEqual(["xy", "yz", "zx", "xy"]);
    const down = new Ray(new Vector3(3, 4, 100), new Vector3(0, 0, -1));
    close(constrainedPoint(down, new Vector3(0, 0, 10), [new Vector3(1, 0, 0), new Vector3(0, 1, 0)], false)!.toArray(), [3, 4, 10]);
    close(constrainedPoint(down, new Vector3(0, 0, 10), [new Vector3(1, 0, 0)], false)!.toArray(), [3, 0, 10]);
    expect(constrainedPoint(down, new Vector3(), [new Vector3(0, 0, 1)], false)).toBeUndefined();
    // From above, the ZX plane is seen edge-on, so the move follows X, the plane's axis that lies across the view.
    const frame = viewFrame(top);
    const moved = constrainedOffset("zx", frame, [0, 0, 0], new Ray(new Vector3(0, 0, 100), new Vector3(0, 0, -1)), down, true)!;
    close(moved.toArray(), [3, 0, 0]);
    close(snapOffset(new Vector3(14, 26, 3), frame, "xy", 10).toArray(), [10, 30, 0]);
  });
});

describe("the transform gizmo", () => {
  const gizmo = (mode: "move" | "rotate" | "scale") => ({ mode, center: [0, 0, 0] as const });

  it("picks the arrows and the XY square in a Top view, but not the Z arrow or the planes seen edge-on", () => {
    expect([gizmoHandleAt(gizmo("move"), at(160, 101)), gizmoHandleAt(gizmo("move"), at(100, 40)), gizmoHandleAt(gizmo("move"), at(125, 75))]).toEqual(["x", "y", "xy"]);
    // The Z arrow points at the viewer and the YZ square lies along the Y arrow; neither takes the press.
    expect([gizmoHandleAt(gizmo("move"), at(100, 100)), gizmoHandleAt(gizmo("move"), at(100, 75)), gizmoHandleAt(gizmo("move"), at(40, 160))]).toEqual([undefined, "y", undefined]);
    const perspective = at(0, 0, homeView("perspective", grid));
    expect(gizmoHandleAt(gizmo("move"), { ...perspective, point: new Vector2(100, 100) })).toBeUndefined();
  });

  it("picks Rotate's rings, those seen edge-on giving way where they cross the ring facing the viewer, and Scale's triangle", () => {
    // From above, the Z ring is the circle; the X and Y rings are seen edge-on as lines through the centre.
    expect([gizmoHandleAt(gizmo("rotate"), at(184, 100)), gizmoHandleAt(gizmo("rotate"), at(100, 30)), gizmoHandleAt(gizmo("rotate"), at(150, 100))]).toEqual(["z", "x", "y"]);
    expect([gizmoHandleAt(gizmo("scale"), at(110, 90)), gizmoHandleAt(gizmo("scale"), at(60, 140))]).toEqual(["uniform", undefined]);
  });

  it("stands at one object's pivot, the middle of several, or nowhere", () => {
    const box = (id: string, x: number) => nodeFromJson({ id, kind: "box", name: id, color: "#1a9a70", params: { length: 10, width: 10, height: 10 }, transform: { position: [x, 0, 0] } });
    const scene = { ...newScene(), nodes: [box("a", 0), box("b", 100)] };
    expect([transformCenter(scene, ["a"]), transformCenter(scene, ["a", "b"]), transformCenter(scene, [])]).toEqual([[0, 0, 0], [50, 0, 5], undefined]);
  });

  it("lets Move grab an arrow away from the object, which then follows that axis and becomes the constraint", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => addNode(scene, nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { length: 10, width: 10, height: 10 } })), ["n1"]);
    const chosen: Constraint[] = [];
    const context: ToolContext = {
      session, snapping: () => false, angleSnapping: () => false, constraint: () => "xy", grid: () => grid,
      creationParams: (kind) => defaults(createSpecs(kind)), prompt: () => undefined, region: () => undefined,
      gizmo: () => ({ mode: "move", center: [0, 0, 0], constraint: "xy" }), setConstraint: (constraint) => chosen.push(constraint),
    };
    const tool = transformTool(context, "move");
    // (170, 100) is 70 units along X, outside the 10-unit box but on the gizmo's X arrow.
    expect(tool.down(at(170, 100))).toBe(true);
    tool.move(at(190, 80));
    tool.up(at(190, 80));
    expect([(session.scene().nodes[0] as PrimitiveNode).transform.position, chosen, session.undoLabel()]).toEqual([[20, 0, 0], ["x"], "Move Box001"]);
  });
});
