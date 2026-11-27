import { DirectionalLight, LineSegments, Mesh, Vector3, type Light, type Object3D, type Scene as ThreeScene } from "three";
import { describe, expect, it } from "vitest";
import { nodeFromJson } from "../../src/document/nodeJson";
import { type CameraNode } from "../../src/document/nodes";
import { newScene, type Scene } from "../../src/document/scene";
import { encodeSceneFile } from "../../src/files/scene/sceneFile";
import { ComputeClient } from "../../src/platform/compute/client";
import { CardPreview, fitted, initialView, previewGesture, type CardPreviewOptions, type PreviewRenderer } from "../../src/render/cardPreview";
import { viewCamera } from "../../src/viewports/camera";
import { cameraView } from "../../src/viewports/cameraViews";
import { sceneBounds, zoomExtents } from "../../src/viewports/extents";
import { homeView, type PerspectiveState, type ViewState } from "../../src/viewports/views";

function fakeRenderer() {
  const renders: ThreeScene[] = [];
  const calls = { disposed: 0, lost: 0, ratio: 0, sizes: [] as (readonly [number, number])[] };
  const renderer = {
    capabilities: { getMaxAnisotropy: () => 16 },
    shadowMap: { enabled: false, type: 0 },
    toneMapping: 0,
    toneMappingExposure: 1,
    setPixelRatio(ratio: number) { calls.ratio = ratio; },
    setSize(width: number, height: number) { calls.sizes.push([width, height]); },
    render(scene: ThreeScene) { renders.push(scene); },
    dispose() { calls.disposed += 1; },
    forceContextLoss() { calls.lost += 1; },
  } as unknown as PreviewRenderer;
  return { renderer, renders, calls };
}

const table = (extra: Partial<Scene> = {}): Scene => ({
  ...newScene(),
  nodes: [
    nodeFromJson({ id: "n1", kind: "box", name: "Table", color: "#8a5a2b", params: { length: 80, width: 120, height: 4 }, transform: { position: [0, 0, 70] } }),
    nodeFromJson({ id: "n2", kind: "sphere", name: "Ball", color: "#3c73c8", params: { radius: 8 }, transform: { position: [0, 0, 82] } }),
  ],
  ...extra,
});

async function previewOf(scene: Scene, options: CardPreviewOptions = {}) {
  const host = document.createElement("div");
  document.body.append(host);
  const fake = fakeRenderer();
  const preview = new CardPreview(host, { createRenderer: () => fake.renderer, schedule: (draw) => draw(), ...options });
  await preview.show(await encodeSceneFile(scene, [], new ComputeClient()), "t1.shumbark");
  return { preview, host, ...fake };
}

const kinds = (scene: ThreeScene) => {
  const found = { meshes: 0, outlines: 0 };
  scene.traverse((object: Object3D) => {
    if (object instanceof Mesh) found.meshes += 1;
    if (object instanceof LineSegments) found.outlines += 1;
  });
  return found;
};
const press = (button: number, keys: Partial<Record<"altKey" | "ctrlKey" | "metaKey" | "shiftKey", boolean>> = {}) =>
  ({ button, altKey: false, ctrlKey: false, metaKey: false, shiftKey: false, ...keys });

describe("a scene in a card", () => {
  it("draws the saved scene once, then only when the view changes", async () => {
    const { preview, renders } = await previewOf(table());
    expect(preview.status).toBe("");
    expect(preview.draws).toBe(1);
    expect(kinds(renders[0]!)).toEqual({ meshes: 2, outlines: 0 });
    const before = preview.view as PerspectiveState;
    preview.canvas.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    expect(preview.draws).toBe(2);
    expect((preview.view as PerspectiveState).yaw).not.toBe(before.yaw);
    preview.canvas.dispatchEvent(new KeyboardEvent("keydown", { key: "q", bubbles: true }));
    expect(preview.draws).toBe(2);
  });

  it("asks for one draw however often something changes before the next paint", async () => {
    const queue: (() => void)[] = [];
    const { preview } = await previewOf(table(), { schedule: (draw) => queue.push(draw) });
    expect(queue).toHaveLength(1);
    preview.requestDraw();
    preview.requestDraw();
    expect(queue).toHaveLength(1);
    queue.shift()!();
    expect(preview.draws).toBe(1);
  });

  it("starts at the scene's first camera, else at the Perspective view fitted to the objects", () => {
    const camera = nodeFromJson({ id: "c1", kind: "camera", name: "Camera001", params: { fov: 50, target_distance: 120 }, transform: { position: [0, -100, 40], rotation: [70, 0, 0] } }) as CameraNode;
    const withCamera = table();
    expect(initialView({ ...withCamera, nodes: [...withCamera.nodes, camera] }, 1.5)).toEqual(cameraView(camera, 1.5));
    const fittedView = initialView(table(), 1.5) as PerspectiveState;
    expect(fittedView.kind).toBe("perspective");
    expect(fittedView.target[2]).toBeGreaterThan(60);
    expect(fittedView.target[2]).toBeLessThan(95);
  });

  it("fits the objects' box snugly: every corner shows, closer to the edge than the Studio's Zoom Extents puts them", () => {
    const wide = table({ nodes: [...table().nodes,
      nodeFromJson({ id: "n3", kind: "box", name: "Rug", color: "#cccccc", params: { length: 300, width: 400, height: 1 }, transform: { position: [0, 0, 0] } })] });
    const bounds = sceneBounds(wide)!;
    const reach = (view: ViewState, aspect: number) => {
      const { camera } = viewCamera(view, aspect);
      let furthest = 0;
      for (let index = 0; index < 8; index += 1) {
        const { min, max } = bounds;
        const point = new Vector3(index & 1 ? max[0] : min[0], index & 2 ? max[1] : min[1], index & 4 ? max[2] : min[2]).project(camera);
        furthest = Math.max(furthest, Math.abs(point.x), Math.abs(point.y));
      }
      return furthest;
    };
    for (const aspect of [0.75, 1.2, 2]) {
      const home = homeView("perspective", wide.grid);
      const snug = reach(fitted(wide, home, aspect), aspect);
      expect(snug).toBeLessThanOrEqual(1);
      expect(snug).toBeGreaterThan(0.85);
      expect(snug).toBeGreaterThan(reach(zoomExtents(home, bounds, aspect), aspect));
    }
  });

  it("shows each object as its box past the face budget, and says so", async () => {
    const { preview, renders } = await previewOf(table(), { faceBudget: 1 });
    expect(preview.status).toMatch(/^Simplified preview: \d+ faces$/);
    expect(kinds(renders[0]!)).toEqual({ meshes: 0, outlines: 2 });
  });

  it("keeps one shadow map, and points the default lights from the view as it turns", async () => {
    const lit = table({
      render: { ...newScene().render, shadows: true },
      nodes: [...table().nodes,
        nodeFromJson({ id: "l1", kind: "omni_light", name: "Omni001", params: { shadows: true }, transform: { position: [50, -50, 150] } }),
        nodeFromJson({ id: "l2", kind: "omni_light", name: "Omni002", params: { shadows: true }, transform: { position: [-50, 50, 150] } })],
    });
    const { renders } = await previewOf(lit);
    const casters: Light[] = [];
    renders[0]!.traverse((object) => { if ((object as Light).isLight && (object as Light).castShadow) casters.push(object as Light); });
    expect(casters).toHaveLength(1);

    const { preview, renders: unlit } = await previewOf(table());
    const key = () => unlit.at(-1)!.children.find((child): child is DirectionalLight => child instanceof DirectionalLight)!.position.clone();
    const first = key();
    preview.canvas.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
    expect(key().distanceTo(first)).toBeGreaterThan(0.01);
  });

  it("turns on a plain drag, moves with Shift and zooms with the right button, keeping the Studio's Alt gestures", () => {
    expect(previewGesture(press(0))).toBe("orbit");
    expect(previewGesture(press(0, { shiftKey: true }))).toBe("pan");
    expect(previewGesture(press(0, { shiftKey: true, altKey: true }))).toBe("pan");
    expect(previewGesture(press(0, { altKey: true }))).toBe("orbit");
    expect(previewGesture(press(1))).toBe("pan");
    expect(previewGesture(press(2))).toBe("zoom");
    expect(previewGesture(press(3))).toBeUndefined();
  });

  it("leaves the wheel to the list of cards until a click puts the preview in focus", async () => {
    const { preview } = await previewOf(table());
    const distance = () => (preview.view as PerspectiveState).distance;
    const start = distance();
    const idle = new WheelEvent("wheel", { deltaY: 100, bubbles: true, cancelable: true });
    preview.canvas.dispatchEvent(idle);
    expect(idle.defaultPrevented).toBe(false);
    expect(distance()).toBe(start);
    preview.canvas.focus();
    const focused = new WheelEvent("wheel", { deltaY: 100, bubbles: true, cancelable: true });
    preview.canvas.dispatchEvent(focused);
    expect(focused.defaultPrevented).toBe(document.hasFocus());
    if (document.hasFocus()) expect(distance()).toBeGreaterThan(start);
  });

  it("leaves the reason in the card when a file is too large or is not a scene", async () => {
    const { preview } = await previewOf(table());
    const big = new (class extends Blob { override get size() { return 16 * 1024 * 1024 + 1; } })();
    await preview.show(big, "huge.shumbark");
    expect(preview.status).toBe("The file is larger than a card previews (16 MiB).");
    const host = document.createElement("div");
    const fake = fakeRenderer();
    const other = new CardPreview(host, { createRenderer: () => fake.renderer, schedule: (draw) => draw() });
    await other.show(new Blob([new TextEncoder().encode("not a scene at all, just text")]), "notes.shumbark");
    expect(other.status).not.toBe("");
    expect(fake.renders).toHaveLength(0);
  });

  it("stops drawing and says so when the graphics card takes the context away", async () => {
    const { preview, renders } = await previewOf(table());
    preview.canvas.dispatchEvent(new Event("webglcontextlost"));
    expect(preview.status).toMatch(/^3D is unavailable/);
    preview.requestDraw();
    expect(renders).toHaveLength(1);
  });

  it("lets the GPU context go once when the card closes", async () => {
    const { preview, host, calls } = await previewOf(table());
    preview.dispose();
    preview.dispose();
    expect(calls).toMatchObject({ disposed: 1, lost: 1 });
    expect(host.childElementCount).toBe(0);
  });
});
