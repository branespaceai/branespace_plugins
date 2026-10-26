// @vitest-environment node
import { Vector2, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { createSpecs } from "../../src/app/editing";
import { ComputeClient } from "../../src/compute/client";
import { addNode } from "../../src/document/edits";
import { nodeFromJson, type CameraNode, type LightNode } from "../../src/document/nodes";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/document/session";
import { defaults } from "../../src/geometry/objects/params";
import { pickables, pickRegion } from "../../src/interaction/picking";
import { placePrompt, placeTool } from "../../src/interaction/placing";
import { pickAt, type ToolContext, type ViewportPointer } from "../../src/interaction/tools";
import { viewCamera, viewRay } from "../../src/viewports/camera";
import { homeDisplay, homeView, type ViewState } from "../../src/viewports/views";

const grid = newScene().grid;
const size = new Vector2(200, 200);
/** Home orthographic views show one scene unit per pixel here, the origin at the centre. */
const pointer = (state: ViewState, x: number, y: number, shaded = false): ViewportPointer => ({
  slot: 0, state, display: shaded ? homeDisplay("perspective") : homeDisplay("top"), camera: viewCamera(state, 1, 1000).camera,
  size, point: new Vector2(x, y), add: false, subtract: false, clone: false,
});
const top = homeView("top", grid);
const front = homeView("front", grid);
const setup = (snapping = false) => {
  const session = new DocumentSession(new ComputeClient());
  const created: string[] = [];
  const context: ToolContext = {
    session, snapping: () => snapping, angleSnapping: () => false, constraint: () => "xy", grid: () => grid,
    creationParams: (kind) => defaults(createSpecs(kind)), prompt: () => undefined, region: () => undefined, created: (id) => created.push(id),
  };
  return { session, context, created };
};

describe("placing lights and cameras", () => {
  it("put one ten grid squares in front of the plane at each click, looking into it", () => {
    const { session, context, created } = setup();
    const tool = placeTool(context, "spot");
    expect(tool.down(pointer(top, 130, 80))).toBe(false);
    const spot = session.scene().nodes[0] as LightNode;
    expect(spot).toMatchObject({ type: "light", kind: "spot", name: "FSpot001", transform: { position: [30, 20, 100], rotation: [0, 0, 0] } });
    expect([session.selection(), session.undoLabel(), created]).toEqual([["n1"], "Create FSpot001", ["n1"]]);
    placeTool(context, "camera").down(pointer(front, 90, 100));
    const camera = session.scene().nodes[1] as CameraNode;
    expect(camera).toMatchObject({ type: "camera", name: "Camera001", params: { fov: 45, target_distance: 160 } });
    expect(camera.transform.position).toEqual([-10, -100, 0]);
    expect(camera.transform.rotation).toEqual([90, 0, 0]);
  });

  it("put a light under the pointer in Perspective, raised along the view at most halfway to the eye", () => {
    const { session, context } = setup();
    const at = pointer(homeView("perspective", grid), 100, 120, true);
    placeTool(context, "omni").down(at);
    const light = session.scene().nodes[0] as LightNode;
    // The home view's eye is 150 units up, so the light stops at 75 rather than at ten grid squares.
    expect(light.transform.position[2]).toBeCloseTo(75, 6);
    const ray = viewRay(at.camera, { x: 0, y: -0.2 });
    expect(new Vector3(...light.transform.position).sub(ray.origin).normalize().dot(ray.direction)).toBeCloseTo(1, 6);
    expect([placePrompt("omni"), placePrompt("spot")]).toEqual(["Click in a viewport to place an Omni.", "Click in a viewport to place a Free Spot."]);
  });

  it("snap to the grid when snapping is on", () => {
    const { session, context } = setup(true);
    placeTool(context, "omni").down(pointer(top, 113, 86));
    expect((session.scene().nodes[0] as LightNode).transform.position).toEqual([10, 10, 100]);
  });
});

describe("picking icons", () => {
  const box = nodeFromJson({ id: "b1", kind: "box", name: "Box001", color: "#1a9a70", params: { length: 20, width: 20, height: 20 } });
  const omni = (id: string, y: number) => nodeFromJson({ id, kind: "omni_light", name: id, transform: { position: [0, y, 10] } });
  const sessionWith = (...nodes: ReturnType<typeof nodeFromJson>[]) => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => nodes.reduce(addNode, scene));
    return session;
  };

  it("take an icon in front of a surface and leave one behind it, in shaded and wire viewports", () => {
    // The Front view looks along +Y: an omni at y = -50 stands in front of the box, one at y = 50 behind it.
    expect(pickAt(sessionWith(box, omni("front", -50)), pointer(front, 100, 90, true))).toBe("front");
    expect(pickAt(sessionWith(box, omni("back", 50)), pointer(front, 100, 90, true))).toBe("b1");
    expect(pickAt(sessionWith(omni("alone", 50)), pointer(front, 100, 90))).toBe("alone");
    expect(pickAt(sessionWith(omni("alone", 50)), pointer(front, 120, 90))).toBeUndefined();
  });

  it("select icons with a region, and leave frozen ones out", () => {
    const session = sessionWith(box, omni("o1", 0), nodeFromJson({ id: "o2", kind: "omni_light", name: "o2", frozen: true, transform: { position: [60, 0, 10] } }));
    // The region lies inside the box's outline, touching none of its edges, but holds the omni's icon.
    expect(pickRegion(pickables(session.scene()), pointer(top, 0, 0).camera, size, { x0: 92, y0: 92, x1: 108, y1: 108 })).toEqual(["o1"]);
    expect(pickRegion(pickables(session.scene()), pointer(top, 0, 0).camera, size, { x0: 85, y0: 92, x1: 108, y1: 108 })).toEqual(["b1", "o1"]);
    expect(pickables(session.scene()).map((item) => item.id)).toEqual(["b1", "o1"]);
  });
});
