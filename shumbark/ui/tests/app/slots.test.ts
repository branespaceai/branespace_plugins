import { createRoot, createSignal } from "solid-js";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createCameraSlots, WHEEL_SETTLE_MS } from "../../src/app/cameraSlots";
import { createMaterialSlots } from "../../src/app/materialSlots";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode, removeNodes } from "../../src/document/edits";
import { type CameraNode, type GeometryNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { MATERIAL_PRESETS } from "../../src/document/presets";
import { sceneFromJson, sceneToJson } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { fakeView } from "../support/support";
import { cameraView } from "../../src/viewports/cameraViews";
import { orbitView, panView, zoomView } from "../../src/viewports/navigation";
import { DEFAULT_SLOTS, homeView, type PerspectiveState, type ViewState } from "../../src/viewports/views";

let disposers: (() => void)[] = [];
afterEach(() => { vi.useRealTimers(); for (const dispose of disposers) dispose(); disposers = []; });
/** Effects start once the root is made, so the tests act outside it. */
const rooted = <T,>(make: () => T): T => createRoot((dispose) => { disposers.push(dispose); return make(); });

const sessionWith = (...nodes: ReturnType<typeof nodeFromJson>[]) => {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Setup", (scene) => nodes.reduce(addNode, scene));
  return session;
};
const cameraNode = nodeFromJson({ id: "c1", kind: "camera", name: "Camera001", transform: { position: [0, -100, 40], rotation: [70, 0, 0] } }) as CameraNode;
const current = (session: DocumentSession) => session.scene().nodes.find((node) => node.id === "c1") as CameraNode;

describe("camera viewports", () => {
  const setup = (session: DocumentSession) => rooted(() => {
    const [views] = createSignal<readonly ViewState[]>(DEFAULT_SLOTS.map((type) => homeView(type, session.scene().grid)));
    const [aspects] = createSignal<readonly number[]>([1, 1, 1, 1.5]);
    const kept: [number, PerspectiveState][] = [];
    return { slots: createCameraSlots(session, views, aspects, (slot, state) => kept.push([slot, state])), kept };
  });

  it("show what the camera sees, and move it as one undo step per drag", () => {
    const session = sessionWith(cameraNode);
    const { slots } = setup(session);
    slots.show(3, "c1");
    expect(slots.shown()[3]).toEqual(cameraView(cameraNode, 1.5));
    expect(slots.navigate(0, slots.shown()[0]!, false)).toBe(false);
    expect(slots.navigate(3, panView(slots.shown()[3]!, 20, 0, 300), false)).toBe(true);
    expect(slots.navigate(3, orbitView(slots.shown()[3]!, 30, 10), false)).toBe(true);
    slots.done(3);
    expect(session.undoLabel()).toBe("Move Camera001");
    expect(current(session).transform).not.toEqual(cameraNode.transform);
    session.undo();
    expect([current(session).transform, session.undoLabel()]).toEqual([cameraNode.transform, "Setup"]);
  });

  it("record each burst of wheel turns as one step once it settles", () => {
    vi.useFakeTimers();
    const session = sessionWith(cameraNode);
    const { slots } = setup(session);
    slots.show(3, "c1");
    const burst = (turns: number) => {
      for (let turn = 0; turn < turns; turn += 1) slots.navigate(3, zoomView(slots.shown()[3]!, 0.9, { x: 0, y: 0 }, 1.5), true);
      vi.advanceTimersByTime(WHEEL_SETTLE_MS);
    };
    burst(3);
    burst(2);
    expect(current(session).params.target_distance).toBeCloseTo(160 * 0.9 ** 5, 6);
    session.undo();
    expect(current(session).params.target_distance).toBeCloseTo(160 * 0.9 ** 3, 6);
    session.undo();
    expect([current(session).params.target_distance, session.undoLabel()]).toEqual([160, "Setup"]);
  });

  it("leave a Perspective view of the camera's last sight when the camera goes", () => {
    const session = sessionWith(cameraNode);
    const { slots, kept } = setup(session);
    slots.show(3, "c1");
    const last = slots.shown()[3] as PerspectiveState;
    session.apply("Delete Camera001", (scene) => removeNodes(scene, new Set(["c1"])), []);
    expect(slots.slots()[3]).toBeUndefined();
    expect(kept).toEqual([[3, { kind: "perspective", target: last.target, distance: last.distance, yaw: last.yaw, pitch: last.pitch, fov: last.fov }]]);
  });
});

describe("Material Editor slots", () => {
  const box = (id: string) => nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70" });
  const wornBy = (session: DocumentSession, id: string) => (session.scene().nodes.find((node) => node.id === id) as GeometryNode).material;
  const setup = () => {
    const session = sessionWith(box("n1"), box("n2"));
    const notes: string[] = [];
    return { session, notes, slots: rooted(() => createMaterialSlots(session, (text) => notes.push(text))) };
  };

  it("edit drafts in place and scene materials as undo steps", () => {
    const { session, notes, slots } = setup();
    slots.assign();
    expect(notes).toEqual(["Select one or more objects to assign the material to."]);
    slots.remember("diffuse", "#ff0000");
    expect([slots.current().material.params.diffuse, session.undoLabel(), slots.change()]).toEqual(["#ff0000", "Setup", undefined]);
    session.select(["n1"]);
    slots.assign();
    expect([session.undoLabel(), wornBy(session, "n1"), slots.current().inScene]).toEqual(["Assign Material #1 to Box n1", "mat1", true]);
    const change = slots.change()!;
    session.apply("Change Glossiness", (scene) => change(scene, "glossiness", 80));
    expect([slots.current().material.params.glossiness, session.scene().materials[0]!.params.glossiness]).toEqual([80, 80]);
    expect(slots.rename("Lacquer")).toBe(true);
    expect([session.scene().materials[0]!.name, session.undoLabel()]).toEqual(["Lacquer", "Rename Material #1"]);
    session.undo();
    expect(slots.current().material.name).toBe("Material #1");
  });

  it("fill a slot with a preset as one step, a default name taking the preset's and a name of one's own staying", () => {
    const { session, slots } = setup();
    const preset = (name: string) => MATERIAL_PRESETS.find((item) => item.name === name)!;
    slots.applyPreset(preset("Clear Glass"));
    expect([slots.current().material.name, slots.current().material.params.refraction, session.undoLabel()]).toEqual(["Clear Glass", 100, "Setup"]);
    session.select(["n1"]);
    slots.assign();
    expect(slots.rename("Facade")).toBe(true);
    slots.applyPreset(preset("Brick"));
    const worn = session.scene().materials[0]!;
    expect([worn.name, worn.params.refraction, worn.maps?.bump?.type, session.undoLabel()]).toEqual(["Facade", 0, "bricks", "Material Preset: Brick"]);
    session.undo();
    expect([session.scene().materials[0]!.params.refraction, slots.current().material.maps]).toEqual([100, undefined]);
  });

  it("put maps in channels as undo steps, edit their parameters, and refuse files that are not pictures", async () => {
    const host = fakeView();
    const session = new DocumentSession(new ComputeClient(), host.view);
    session.apply("Setup", (scene) => addNode(scene, box("n1")));
    const notes: string[] = [];
    const slots = rooted(() => createMaterialSlots(session, (text) => notes.push(text)));
    const maps = () => slots.current().material.maps;
    slots.setMap("diffuse", "checker");
    slots.mapRemember("diffuse")("u_tile", 8);
    expect([maps()?.diffuse?.type, maps()?.diffuse?.params.u_tile, session.undoLabel()]).toEqual(["checker", 8, "Setup"]);
    session.select(["n1"]);
    slots.assign();
    slots.setMap("bump", "noise");
    expect(session.undoLabel()).toBe("Bump Map: Noise");
    const change = slots.mapChange("bump")!;
    session.apply("Change Size", (scene) => change(scene, "size", 60));
    expect(session.scene().materials[0]!.maps?.bump?.params.size).toBe(60);
    slots.setMap("bump", undefined);
    expect([session.undoLabel(), session.scene().materials[0]!.maps?.bump]).toEqual(["Clear Bump Map", undefined]);
    session.undo();
    expect(maps()?.bump?.type).toBe("noise");
    slots.setMap("diffuse", "bitmap");
    host.push({ outcome: "opened", name: "notes.txt", mediaType: "text/plain", blob: new Blob(["plain text"]) });
    await slots.chooseImage("diffuse");
    expect(notes.at(-1)).toMatch(/^Could not use notes\.txt\. It is not a PNG/);
    expect(maps()?.diffuse).toMatchObject({ type: "bitmap" });
    expect(maps()?.diffuse?.image).toBeUndefined();
  });

  it("keep a material whose objects lost it as a draft, and pick materials from objects", () => {
    const { session, notes, slots } = setup();
    session.select(["n1"]);
    slots.assign();
    slots.removeFromSelection();
    expect([session.scene().materials, slots.current().inScene, slots.current().material.name]).toEqual([[], false, "Material #1"]);
    session.undo();
    slots.choose(1);
    slots.pick();
    expect([slots.current().inScene, slots.current().material.id, slots.active()]).toEqual([true, "mat1", 1]);
    slots.copy();
    expect(slots.current().inScene).toBe(false);
    slots.reset();
    expect(slots.current().material.name).toBe("Material #7");
    session.select(["n2"]);
    slots.pick();
    expect(notes).toEqual(["Box n2 has no material."]);
  });

  it("bring a draft Multi/Sub-Object's sub-materials along when it is assigned, never naming itself", () => {
    const { session, slots } = setup();
    // Slot 2's material goes on Box n2; slot 1 becomes a Multi/Sub-Object naming it, then Box n2 loses it.
    slots.choose(1); session.select(["n2"]); slots.assign();
    slots.choose(0); slots.setSubCount(2); slots.setSub(0, { slot: 1 });
    session.select(["n2"]); slots.removeFromSelection();
    expect([session.scene().materials, slots.slots()[1]!.inScene]).toEqual([[], false]);
    session.select(["n1"]); slots.assign();
    const multi = session.scene().materials.find((item) => item.subs)!;
    expect([multi.id, multi.subs![0]!.material, session.scene().materials.length, slots.slots()[1]!.inScene]).toEqual(["mat2", "mat1", 2, true]);
    expect(sceneFromJson(sceneToJson(session.scene())).materials).toEqual(session.scene().materials);
  });
});
