// @vitest-environment node
import { Vector2, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { createSpecs } from "../../src/app/editing";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { type BoneNode, type CameraNode, type LightNode, type TargetNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { worldMatrix } from "../../src/hierarchy/links";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { defaults } from "../../src/geometry/objects/params";
import { pickables, pickRegion } from "../../src/interaction/picking";
import { aimPrompt, aimTool, boneTool, placePrompt, placeTool } from "../../src/interaction/placing";
import { pickAt, transformTool, type ToolContext, type ViewportPointer } from "../../src/interaction/tools";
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

  it("expose renders for daylight when the first Daylight comes, in its one undo step, and leave a camera set so alone", () => {
    const { session, context } = setup();
    placeTool(context, "sun").down(pointer(top, 120, 80));
    const render = () => session.scene().render;
    expect([(session.scene().nodes[0] as LightNode).kind, render().physicalCamera, render().ev, render().toneMapping, session.undoLabel()])
      .toEqual(["sun", true, 15, "agx", "Create Daylight001"]);
    session.undo();
    expect([session.scene().nodes.length, render().physicalCamera, render().toneMapping]).toEqual([0, false, "none"]);
    session.apply("Camera", (scene) => ({ ...scene, render: { ...scene.render, physicalCamera: true, ev: 12, toneMapping: "neutral" } }));
    placeTool(context, "sun").down(pointer(top, 120, 80));
    expect([render().ev, render().toneMapping]).toEqual([12, "neutral"]);
  });

  it("snap to the grid when snapping is on", () => {
    const { session, context } = setup(true);
    placeTool(context, "omni").down(pointer(top, 113, 86));
    expect((session.scene().nodes[0] as LightNode).transform.position).toEqual([10, 10, 100]);
  });
  it("make a target camera and its target in one drag: the camera where the press was, the target where the button came up", () => {
    const { session, context, created } = setup();
    const tool = aimTool(context, "target_camera");
    expect(tool.down(pointer(top, 100, 100))).toBe(true);
    tool.move(pointer(top, 150, 100));
    tool.up(pointer(top, 160, 100));
    const [target, camera] = session.scene().nodes as [TargetNode, CameraNode];
    expect(target).toMatchObject({ type: "target", id: "n2", name: "Camera001.Target", transform: { position: [60, 0, 0] } });
    expect(camera).toMatchObject({
      type: "camera", id: "n1", name: "Camera001", transform: { position: [0, 0, 100] }, params: { fov: 45, target_distance: 160 },
      motion: { rotation: { node: "n2", params: { roll: 0, axis: "z", flip: true } } },
    });
    expect([session.selection(), session.undoLabel(), created]).toEqual([["n1"], "Create Camera001", ["n1"]]);
    // It looks along its -Z, straight at the target.
    const forward = new Vector3(0, 0, -1).transformDirection(worldMatrix(session.scene(), "n1"));
    expect(forward.distanceTo(new Vector3(60, 0, -100).normalize())).toBeCloseTo(0, 9);
    session.undo();
    expect(session.scene().nodes).toEqual([]);
    const spot = aimTool(context, "target_spot");
    spot.down(pointer(top, 100, 100));
    spot.up(pointer(top, 100, 140));
    expect(session.scene().nodes.map((node) => [node.type, node.name])).toEqual([["target", "Spot001.Target"], ["light", "Spot001"]]);
    expect(aimPrompt("target_spot")).toBe("Drag in a viewport from where a Target Spot stands to its target.");
    // Right-click while dragging drops the pair.
    const panel = aimTool(context, "target_area");
    panel.down(pointer(top, 60, 60));
    panel.up(pointer(top, 60, 20));
    expect(session.scene().nodes.slice(2).map((node) => [node.type, node.name, node.type === "light" ? node.kind : undefined]))
      .toEqual([["target", "Area001.Target", undefined], ["light", "Area001", "area"]]);
    session.undo();
    const dropped = aimTool(context, "target_direct");
    dropped.down(pointer(top, 120, 120));
    expect([dropped.cancel(), session.scene().nodes.length]).toEqual([true, 2]);
  });
});

describe("bones", () => {
  it("make a chain a joint per click, each bone linked to the one before and turned along it, ended by a right-click", () => {
    const { session, context, created } = setup();
    const tool = boneTool(context);
    tool.down(pointer(top, 100, 100));
    tool.move(pointer(top, 130, 100));
    tool.down(pointer(top, 120, 100));
    tool.down(pointer(top, 120, 80));
    expect(tool.cancel()).toBe(true);
    const bones = session.scene().nodes as BoneNode[];
    expect(bones.map((bone) => [bone.name, bone.parent, bone.params.length])).toEqual([["Bone001", undefined, 20], ["Bone002", "n1", 20], ["Bone003", "n2", 4]]);
    expect([session.undoLabel(), session.selection(), created]).toEqual(["Create Bones", ["n1", "n2", "n3"], ["n1"]]);
    // The second bone runs up the Top view: its X along world Y, its parent's along world X.
    const x = (id: string) => new Vector3(1, 0, 0).transformDirection(worldMatrix(session.scene(), id)).toArray().map((value) => Math.round(value * 1e6) / 1e6 || 0);
    expect([x("n1"), x("n2"), new Vector3().setFromMatrixPosition(worldMatrix(session.scene(), "n3")).toArray().map(Math.round)]).toEqual([[1, 0, 0], [0, 1, 0], [20, 20, 0]]);
    // One joint makes no bones.
    tool.down(pointer(top, 50, 50));
    expect([tool.cancel(), session.scene().nodes.length]).toEqual([true, 3]);
  });

  it("drag the end of a chain with IK on, its joints turning after it", () => {
    const { session, context } = setup();
    // A wide nub, to press on it clear of the bone before it, whose fin ends where the nub starts.
    const wide: ToolContext = { ...context, creationParams: (kind) => (kind === "bone" ? { length: 10, width: 10 } : defaults(createSpecs(kind))) };
    const tool = boneTool(wide);
    for (const [x, y] of [[100, 100], [120, 100], [140, 100]] as const) tool.down(pointer(top, x, y));
    tool.cancel();
    session.select(["n3"]);
    const move = transformTool({ ...wide, ik: () => true }, "move");
    // The end joint stands at (40, 0), out of reach once dragged 20 up the Top view: the arm points at the goal.
    expect(move.down(pointer(top, 147, 100))).toBe(true);
    move.move(pointer(top, 147, 90));
    move.move(pointer(top, 147, 80));
    move.up(pointer(top, 147, 80));
    const end = new Vector3().setFromMatrixPosition(worldMatrix(session.scene(), "n3"));
    expect(end.distanceTo(new Vector3(40, 20, 0).setLength(40))).toBeLessThan(0.5);
    expect([session.undoLabel(), (session.scene().nodes[2] as BoneNode).transform.position]).toEqual(["Move Bone003", [20, 0, 0]]);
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
