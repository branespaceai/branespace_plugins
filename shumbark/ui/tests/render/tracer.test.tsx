import { Color, MeshPhysicalMaterial } from "three";
import { createSignal } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { FrameBuffer, RenderSetupDialog } from "../../src/dialogs/RenderDialogs";
import { setEnvironment } from "../../src/document/edits";
import { LIGHT_PARAMS } from "../../src/document/lights";
import { MATERIAL_PARAMS, type Material } from "../../src/document/materials";
import { nodeFromJson } from "../../src/document/nodeJson";
import { DEFAULT_RENDER, DEFAULT_SKY, newScene, type RenderSettings, type Scene } from "../../src/document/scene";
import { defaults } from "../../src/geometry/objects/params";
import { ComputeClient } from "../../src/platform/compute/client";
import { buildBvh, closestHit, intersect, MAX_DEPTH, NODE_FLOATS } from "../../src/render/bvh";
import { surfaceFor } from "../../src/render/renderScene";
import type { TraceProgress } from "../../src/render/trace";
import { LIGHT_KINDS, surfaceValues, traceScene } from "../../src/render/traceScene";
import { homeView } from "../../src/viewports/views";

let disposers: (() => void)[] = [];
afterEach(() => { for (const dispose of disposers) dispose(); disposers = []; document.body.textContent = ""; });
const mount = (make: () => ReturnType<typeof FrameBuffer>) => {
  const root = document.body.appendChild(document.createElement("div"));
  disposers.push(render(make, root));
};
/** A repeatable stream of numbers from 0 to 1. */
const stream = (seed: number) => () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;
const round = (value: number) => Math.round(value * 1e4) / 1e4;
const material = (params: Record<string, unknown>): Material =>
  ({ id: "mat1", name: "M", params: { ...defaults(MATERIAL_PARAMS), ...params } as Material["params"], extraParams: {}, extra: {} });
const box = () => nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" });
const trace = (scene: Scene) => traceScene(scene, homeView("perspective", scene.grid), 4 / 3, { width: 640, height: 480, transparent: false });

describe("the Path Tracer's hierarchy of triangles", () => {
  it("holds every triangle once, in leaves inside their nodes' boxes, and finds the nearest triangle as testing them all does", () => {
    const random = stream(7);
    const count = 600;
    const positions = new Float32Array(count * 9);
    for (let triangle = 0; triangle < count; triangle += 1) {
      const centre = [random() * 100 - 50, random() * 100 - 50, random() * 100 - 50];
      for (let k = 0; k < 9; k += 1) positions[triangle * 9 + k] = centre[k % 3]! + (random() - 0.5) * 6;
    }
    const bvh = buildBvh(positions);
    expect([...bvh.order].sort((a, b) => a - b)).toEqual(Array.from({ length: count }, (_, index) => index));
    const held: number[] = [];
    let deepest = 0;
    const walk = (node: number, depth: number, outer: number[]) => {
      const at = node * NODE_FLOATS, box = [...bvh.nodes.slice(at, at + 3), ...bvh.nodes.slice(at + 4, at + 7)];
      deepest = Math.max(deepest, depth);
      for (let axis = 0; axis < 3; axis += 1) expect([box[axis]! >= outer[axis]!, box[axis + 3]! <= outer[axis + 3]!]).toEqual([true, true]);
      const kind = bvh.nodes[at + 7]!;
      if (kind < 0) return void (walk(node + 1, depth + 1, box), walk(bvh.nodes[at + 3]!, depth + 1, box));
      for (let index = 0; index < kind; index += 1) {
        const triangle = bvh.order[bvh.nodes[at + 3]! + index]!;
        held.push(triangle);
        for (let k = 0; k < 9; k += 1) expect(positions[triangle * 9 + k]! >= box[k % 3]! && positions[triangle * 9 + k]! <= box[(k % 3) + 3]!).toBe(true);
      }
    };
    walk(0, 0, [-Infinity, -Infinity, -Infinity, Infinity, Infinity, Infinity]);
    expect([held.length, new Set(held).size, deepest <= MAX_DEPTH, bvh.nodes.length / NODE_FLOATS < 2 * count]).toEqual([count, count, true, true]);
    for (let ray = 0; ray < 300; ray += 1) {
      const origin = [random() * 160 - 80, random() * 160 - 80, random() * 160 - 80] as const;
      const toward = [random() * 40 - 20 - origin[0], random() * 40 - 20 - origin[1], random() * 40 - 20 - origin[2]];
      const length = Math.hypot(...toward);
      const direction = [toward[0]! / length, toward[1]! / length, toward[2]! / length] as const;
      let nearest = Infinity, found = -1;
      for (let triangle = 0; triangle < count; triangle += 1) {
        const t = intersect(positions, triangle, origin, direction);
        if (t > 0 && t < nearest) { nearest = t; found = triangle; }
      }
      expect(closestHit(bvh, positions, origin, direction)?.triangle ?? -1).toBe(found);
    }
  });

  it("is one empty leaf no ray enters for no triangles, and comes out the same from the compute seam", async () => {
    const empty = buildBvh(new Float32Array(0));
    expect([empty.nodes.length, empty.nodes[7], closestHit(empty, new Float32Array(0), [0, 0, 0], [0, 0, 1])]).toEqual([NODE_FLOATS, 0, undefined]);
    const positions = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0, 5, 5, 5, 6, 5, 5, 5, 6, 5]);
    expect(await new ComputeClient().run("bvh.build", { positions: positions.slice() })).toEqual(buildBvh(positions));
  });
});

describe("the scene as the Path Tracer reads it", () => {
  it("works out surfaces as three.js's physical material does: plastic, metal and glass, a pane being thin", () => {
    const plastic = surfaceValues(new MeshPhysicalMaterial({ color: 0xffffff, metalness: 0, specularIntensity: 0.5, ior: 1.5, roughness: 0.4 }));
    expect(plastic.map(round)).toEqual([1, 1, 1, 1, 0.02, 0.02, 0.02, 0.5, 0, 0, 0, 0.4, 0, 1.5, 0, 0]);
    const metal = surfaceValues(new MeshPhysicalMaterial({ color: 0xff0000, metalness: 1 }));
    expect(metal.slice(0, 8).map(round)).toEqual([0, 0, 0, 1, 1, 0, 0, 1]);
    const glass = (thickness: number) => surfaceValues(surfaceFor(material({ refraction: 100, ior: 1.5 }), 0, { thickness })).slice(12);
    expect([glass(0), glass(2)]).toEqual([[1, 1.5, 1, 0], [1, 1.5, 0, 0]]);
  });

  it("holds the triangles in world space, one surface for one material, and each light with its size and cone", () => {
    const scene: Scene = {
      ...newScene(),
      nodes: [
        box(),
        nodeFromJson({ id: "n2", kind: "omni_light", name: "Omni001", params: { light_radius: 5, decay: "inverse_square", decay_start: 10 }, transform: { position: [0, 0, 100] } }),
        nodeFromJson({ id: "n3", kind: "directional_light", name: "FDirect001", params: { spread: 2 }, transform: { position: [0, 0, 50] } }),
        nodeFromJson({ id: "n4", kind: "spot_light", name: "FSpot001", params: { hotspot: 30, falloff: 40 }, transform: { position: [0, 0, 80] } }),
      ],
    };
    const traced = trace(scene);
    expect([traced.positions.length / 9, traced.normals.length / 9, traced.surfaces.length / 16, traced.lights.length / 16]).toEqual([12, 12, 1, 3]);
    expect([...traced.surfaceOf]).toEqual(new Array(12).fill(0));
    const normals = [...traced.normals];
    expect(Array.from({ length: 36 }, (_, corner) => round(Math.hypot(normals[corner * 3]!, normals[corner * 3 + 1]!, normals[corner * 3 + 2]!)))).toEqual(new Array(36).fill(1));
    const lights = Array.from({ length: 3 }, (_, index) => [...traced.lights.slice(index * 16, index * 16 + 16)].map(round));
    const byKind = (kind: number) => lights.find((light) => light[3] === kind)!;
    // An inverse-square omni at Decay Start shines at its multiplier: π times 10² before it falls with the distance squared.
    expect(byKind(LIGHT_KINDS.point)).toEqual([0, 0, 100, 0, ...new Array(3).fill(round(Math.PI * 100)), 5, 0, 0, 0, 2, -1, -1, 0, 0]);
    expect(byKind(LIGHT_KINDS.directional).slice(0, 8)).toEqual([0, 0, 1, 2, round(Math.PI), round(Math.PI), round(Math.PI), round(Math.PI / 180)]);
    expect(byKind(LIGHT_KINDS.spot).slice(8, 14)).toEqual([0, 0, -1, 0, round(Math.cos(Math.PI / 9)), round(Math.cos(Math.PI / 12))]);
    expect([traced.sky, traced.ambient, traced.epsilon > 0]).toEqual([undefined, [0, 0, 0], true]);
    expect([LIGHT_PARAMS.omni.some((spec) => spec.key === "light_radius"), LIGHT_PARAMS.directional.some((spec) => spec.key === "spread")]).toEqual([true, true]);
  });

  it("lights a scene without lights from the camera's side with a glow from everywhere, and a sky that lights it from the sky", () => {
    const unlit = trace({ ...newScene(), nodes: [box()] });
    expect([unlit.lights.length / 16, unlit.lights[3], unlit.lights[19], unlit.ambient.map(round)]).toEqual([2, LIGHT_KINDS.directional, LIGHT_KINDS.directional, new Array(3).fill(round(0.75 / Math.PI))]);
    const sky = { ...DEFAULT_SKY, light: 50 };
    const lit = trace(setEnvironment({ ...newScene(), nodes: [box()] }, { background: 0x102030, ambient: 0x404040, sky }));
    const ambient = new Color(0x404040);
    expect([lit.lights.length, lit.sky?.light, lit.sky?.zenith.map(round), lit.ambient.map(round), lit.background.map(round)]).toEqual([
      0, 0.5, [((sky.zenith >> 16) & 255) / 255, ((sky.zenith >> 8) & 255) / 255, (sky.zenith & 255) / 255].map(round), [ambient.r, ambient.g, ambient.b].map(round),
      [new Color(0x102030).r, new Color(0x102030).g, new Color(0x102030).b].map(round),
    ]);
  });
});

describe("Path Tracer settings and progress", () => {
  const press = (target: Element, type: string) => target.dispatchEvent(new PointerEvent(type, { bubbles: true, button: 0, pointerType: "mouse" }));
  const button = (label: string) => [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label)!;
  const field = (label: string) => [...document.querySelectorAll<HTMLLabelElement>("label.sb-field")].find((item) => item.querySelector(".br-label")?.textContent === label)?.querySelector("input");
  const type = (input: HTMLInputElement, value: string) => { input.value = value; input.dispatchEvent(new InputEvent("input", { bubbles: true })); };
  const checks = () => [...document.querySelectorAll("label.sb-check")].map((item) => item.textContent);

  it("choose the Path Tracer in Render Setup with its samples, time limit and bounces, in place of the scanline renderer's options", () => {
    const applied: Omit<RenderSettings, "extra">[] = [];
    const { extra: _, ...initial } = DEFAULT_RENDER;
    mount(() => <RenderSetupDialog initial={initial} time={{ start: 0, end: 100 }} viewLabel="Perspective" onApply={(settings) => applied.push(settings)} onClose={() => undefined} />);
    expect([checks().includes("Antialiasing"), checks().includes("Ambient occlusion"), field("Samples per pixel")]).toEqual([true, true, undefined]);
    const trigger = document.querySelector<HTMLButtonElement>("[aria-label='Renderer']")!;
    press(trigger, "pointerdown");
    const option = [...document.querySelectorAll('[role="option"]')].find((item) => item.textContent === "Path Tracer")!;
    press(option, "pointerdown");
    press(option, "pointerup");
    expect([trigger.textContent, checks().includes("Antialiasing"), checks().includes("Ambient occlusion"), checks().includes("Transparent background")]).toEqual(["Path Tracer", false, false, true]);
    type(field("Samples per pixel")!, "512");
    type(field("Time limit (seconds)")!, "30");
    type(field("Bounces")!, "4");
    button("Apply").click();
    expect(applied[0]).toMatchObject({ renderer: "path_tracer", samples: 512, timeLimit: 30, bounces: 4, antialias: true, occlusion: true });
    type(field("Bounces")!, "40");
    button("Apply").click();
    expect([applied.length, document.querySelector(".sb-form-error")?.textContent]).toEqual([1, "Bounces must be a whole number from 1 to 32."]);
  });

  it("show the samples coming in with Stop, and then how many the picture took", () => {
    const canvas = document.createElement("canvas");
    const [progress, setProgress] = createSignal<TraceProgress>({ phase: "preparing", samples: 0, target: 64, seconds: 0 });
    let stops = 0;
    mount(() => <FrameBuffer result={{ canvas, width: 320, height: 240, milliseconds: 0, supersample: 1, transparent: false }} viewLabel="Perspective" canSave
      onSave={() => undefined} onClose={() => undefined} trace={{ ...progress(), onStop: () => { stops += 1; } }} />);
    const status = () => document.querySelector('.sb-frame-buffer [role="status"]')?.textContent;
    expect([status(), document.querySelector(".sb-frame canvas")]).toEqual(["Preparing the scene…", canvas]);
    setProgress({ phase: "tracing", samples: 12, target: 64, seconds: 3.4 });
    expect(status()).toBe("Path tracing: 12 of 64 samples, 3 s");
    button("Stop").click();
    setProgress({ phase: "done", samples: 20, target: 64, seconds: 5.25 });
    expect([stops, status(), document.querySelector(".sb-frame-note")?.textContent]).toEqual([1, undefined, "320 × 240 pixels, 20 samples a pixel in 5.3 s"]);
  });
});
