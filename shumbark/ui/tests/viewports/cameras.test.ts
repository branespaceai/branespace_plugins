// @vitest-environment node
import { Group, HemisphereLight, LineBasicMaterial, LineSegments, MeshPhongMaterial, OrthographicCamera, PerspectiveCamera, PointLight, SpotLight, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { assignMaterial, setEnvironment, setMaterialParam, setParam } from "../../src/document/edits";
import { MATERIAL_PARAMS } from "../../src/document/materials";
import { type CameraNode, type LightNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { DEFAULT_SKY, newScene, type Scene } from "../../src/document/scene";
import { rotationQuaternion } from "../../src/document/transforms";
import { defaults } from "../../src/geometry/objects/params";
import { renderCamera } from "../../src/render/render";
import { cameraParamsFor, cameraPlacement, cameraView, horizontalFov, verticalFov, viewedCamera } from "../../src/viewports/cameraViews";
import { coneLines, iconLines, SceneIcons, CAMERA_ICON_COLOR, LIGHT_ICON_COLOR } from "../../src/viewports/icons";
import { SceneLights, threeLight } from "../../src/render/lighting";
import { SceneObjects, SELECTION_COLOR } from "../../src/viewports/objects";
import { cameraFrame, homeView, type PerspectiveState } from "../../src/viewports/views";

const camera = (transform: object, params: Record<string, unknown> = {}) =>
  nodeFromJson({ id: "c1", kind: "camera", name: "Camera001", transform, params }) as CameraNode;
const close = (a: readonly number[], b: readonly number[], digits = 6) => a.forEach((value, index) => expect(value).toBeCloseTo(b[index]!, digits));
const forward = (node: CameraNode) => new Vector3(0, 0, -1).applyQuaternion(rotationQuaternion(node.transform.rotation));

describe("camera views", () => {
  it("turn a view into a camera and back, the field of view going horizontal and returning vertical", () => {
    const view = homeView("perspective", newScene().grid) as PerspectiveState;
    const node = camera(cameraPlacement(view), cameraParamsFor(view, 4 / 3));
    expect(node.params.fov).toBeCloseTo(horizontalFov(45, 4 / 3), 6);
    expect(node.transform.rotation).toEqual([60, 0, 45]);
    const back = cameraView(node, 4 / 3);
    close([...back.target, back.distance, back.yaw, back.pitch, back.fov], [...view.target, view.distance, view.yaw, view.pitch, view.fov], 4);
    expect(back.roll).toBeUndefined();
    expect(verticalFov(horizontalFov(30, 2), 2)).toBeCloseTo(30, 9);
  });

  it("keep a camera's roll, and a camera looking straight down keeps its heading", () => {
    const rolled = camera({ position: [0, -100, 0], rotation: [90, 0, 0] });
    const turned = { ...rolled, transform: { ...rolled.transform, rotation: [90, 20, 0] as const } };
    const view = cameraView(turned, 1);
    // Looking along +Y with its up tipped towards +X: the right side dips, a positive roll about the view.
    expect(view.roll).toBeCloseTo((20 * Math.PI) / 180, 6);
    close(cameraFrame(view).right, [Math.cos((20 * Math.PI) / 180), 0, -Math.sin((20 * Math.PI) / 180)], 6);
    close(cameraPlacement(view).rotation, [90, 20, 0], 4);
    const down = camera({ position: [5, 5, 100], rotation: [0, 0, 30] }, { target_distance: 100 });
    const seen = cameraView(down, 1);
    expect(seen.pitch).toBeCloseTo(Math.PI / 2, 9);
    close(seen.target, [5, 5, 0], 6);
    const frame = cameraFrame(seen);
    close(frame.right, new Vector3(1, 0, 0).applyQuaternion(rotationQuaternion(down.transform.rotation)).toArray(), 6);
    close(frame.forward, forward(down).toArray(), 6);
  });

  it("move the camera to a navigated view, keeping its field of view and scale", () => {
    const node = camera({ position: [0, -100, 50], rotation: [70, 0, 0], scale: [2, 2, 2] }, { fov: 50, target_distance: 120 });
    const view = { ...cameraView(node, 1.5), distance: 60 };
    const moved = viewedCamera(node, view);
    expect([moved.params.fov, moved.params.target_distance, moved.transform.scale]).toEqual([50, 60, [2, 2, 2]]);
    close(forward(moved).toArray(), forward(node).toArray(), 6);
    close(cameraView(moved, 1.5).target, cameraView(node, 1.5).target, 4);
  });

  it("frame renders as wide as the viewport shows, whatever the output shape", () => {
    const ortho = renderCamera({ kind: "ortho", type: "top", target: [0, 0, 0], halfHeight: 50 }, 2, 1, 0) as OrthographicCamera;
    expect([ortho.right, ortho.top]).toEqual([100, 100]);
    const view = homeView("perspective", newScene().grid) as PerspectiveState;
    const lens = renderCamera(view, 4 / 3, 16 / 9, 0) as PerspectiveCamera;
    expect(horizontalFov(lens.fov, 16 / 9)).toBeCloseTo(horizontalFov(45, 4 / 3), 6);
  });
});

describe("light and camera icons", () => {
  const spot = nodeFromJson({ id: "l1", kind: "spot_light", name: "FSpot001", transform: { position: [0, 0, 100], scale: [2, 2, 2] } }) as LightNode;
  it("draw each kind sized from the grid with the object's scale, and the cones apart", () => {
    for (const kind of ["omni_light", "spot_light", "directional_light", "camera"]) {
      const node = nodeFromJson({ id: "x", kind, name: "X" }) as LightNode | CameraNode;
      expect(iconLines(node, 10).length % 6).toBe(0);
      expect(iconLines(node, 10).length).toBeGreaterThan(0);
    }
    const reach = (lines: Float32Array) => Math.max(...Array.from(lines, Math.abs));
    expect(reach(iconLines(spot, 10))).toBeCloseTo(2 * reach(iconLines({ ...spot, transform: { ...spot.transform, scale: [1, 1, 1] } }, 10)), 5);
    expect(reach(coneLines(spot, 10))).toBeCloseTo(60, 5);
    expect(coneLines(nodeFromJson({ id: "o", kind: "omni_light", name: "Omni001" }) as LightNode, 10).length).toBe(0);
  });

  it("show the cones of the selection only, white while selected", () => {
    const icons = new SceneIcons();
    const scene: Scene = { ...newScene(), nodes: [spot, camera({ position: [0, -50, 0], rotation: [90, 0, 0] })] };
    expect(icons.sync(scene, [])).toBe(true);
    const [lightGroup, cameraGroup] = icons.root.children as Group[];
    const [body, cone] = lightGroup!.children as LineSegments<never, LineBasicMaterial>[];
    expect([body!.material.color.getHex(), cone!.visible]).toEqual([LIGHT_ICON_COLOR, false]);
    expect((cameraGroup!.children[0] as LineSegments<never, LineBasicMaterial>).material.color.getHex()).toBe(CAMERA_ICON_COLOR);
    expect(icons.sync(scene, ["l1"])).toBe(true);
    expect([body!.material.color.getHex(), cone!.visible]).toEqual([SELECTION_COLOR, true]);
    expect(icons.sync(scene, ["l1"])).toBe(false);
    // The camera's field of view reaches its target distance beyond it; the spot's cone six icon sizes.
    expect(icons.reach).toBeCloseTo(50 + 160, 5);
  });
});

describe("scene lighting", () => {
  const omni = nodeFromJson({ id: "l1", kind: "omni_light", name: "Omni001", params: { multiplier: 2 } }) as LightNode;
  it("replace default lighting once the scene has lights, even ones that are off", () => {
    const lights = new SceneLights();
    expect([lights.sync(newScene()), lights.active]).toEqual([true, false]);
    const off = { ...omni, params: { ...omni.params, on: false } };
    expect([lights.sync({ ...newScene(), nodes: [off] }), lights.active, lights.root.children.length]).toEqual([true, true, 1]);
    const scene = { ...newScene(), nodes: [omni] };
    expect(lights.sync(scene)).toBe(true);
    expect(lights.sync(scene)).toBe(false);
    const light = lights.root.children.find((child) => child instanceof PointLight) as PointLight;
    expect([light.intensity, light.decay, light.distance]).toEqual([2 * Math.PI, 0, 0]);
  });

  it("fade by their Decay beyond Decay Start, and give way to a sky that lights the scene", () => {
    const decaying = nodeFromJson({ id: "l3", kind: "omni_light", name: "Omni002", params: { multiplier: 2, decay: "inverse_square", decay_start: 50 } }) as LightNode;
    const point = threeLight(decaying) as PointLight;
    expect([point.decay, point.intensity]).toEqual([2, 2 * Math.PI * 2500]);
    const spot = threeLight(nodeFromJson({ id: "l4", kind: "spot_light", name: "FSpot002", params: { decay: "inverse", decay_start: 10 } }) as LightNode) as SpotLight;
    expect([spot.decay, spot.intensity]).toEqual([1, 10 * Math.PI]);
    const lights = new SceneLights();
    const lit = setEnvironment(newScene(), { background: 0, ambient: 0, sky: { ...DEFAULT_SKY, light: 50 } });
    expect([lights.sync(lit), lights.active]).toEqual([true, true]);
    const hemisphere = lights.root.children.find((child) => child instanceof HemisphereLight) as HemisphereLight;
    expect([hemisphere.intensity, hemisphere.position.toArray()]).toEqual([0.5 * Math.PI, [0, 0, 1]]);
    expect([lights.sync(setEnvironment(lit, { background: 0, ambient: 0, sky: { ...DEFAULT_SKY, light: 0 } })), lights.active]).toEqual([true, false]);
  });

  it("aim spot lights along their local -Z with the cone the hotspot and falloff give", () => {
    const spot = nodeFromJson({ id: "l2", kind: "spot_light", name: "FSpot001", params: { hotspot: 30, falloff: 40 }, transform: { position: [0, 0, 100], rotation: [90, 0, 0] } }) as LightNode;
    const light = threeLight(spot) as SpotLight;
    expect(light.angle).toBeCloseTo((20 * Math.PI) / 180, 9);
    expect(light.penumbra).toBeCloseTo(0.25, 9);
    close(light.target.position.clone().sub(light.position).toArray(), [0, 1, 0], 9);
  });
});

describe("materials in viewports", () => {
  it("shade objects in their material, and follow its changes", () => {
    const objects = new SceneObjects();
    const red = { id: "mat1", name: "Red", params: { ...defaults(MATERIAL_PARAMS), diffuse: "#ff0000", opacity: 50 }, extraParams: {}, extra: {} };
    let scene: Scene = assignMaterial({ ...newScene(), nodes: [nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" })] }, ["n1"], red);
    objects.sync(scene, []);
    const smooth = { get material() { return ((objects.root.children[0] as Group).children[0] as unknown as { material: MeshPhongMaterial[] }).material[0]!; } };
    expect([smooth.material.color.getHexString(), smooth.material.transparent, smooth.material.opacity]).toEqual(["ff0000", true, 0.5]);
    scene = setMaterialParam(scene, "mat1", "opacity", 100);
    expect(objects.sync(scene, [])).toBe(true);
    expect([smooth.material.transparent, smooth.material.depthWrite]).toEqual([false, true]);
    scene = setParam(scene, "n1", "height", 40);
    expect(objects.sync(scene, [])).toBe(true);
  });
});
