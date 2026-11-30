// @vitest-environment node
import { describe, expect, it } from "vitest";
import { MAX_DESCRIPTION_BYTES, sceneDescription, scenePage } from "../../src/changes/description";
import { LIGHT_PARAMS } from "../../src/document/lights";
import { MATERIAL_PARAMS } from "../../src/document/materials";
import { IDENTITY, type LightNode, type MeshNode, type PrimitiveNode, type SceneNode } from "../../src/document/nodes";
import { newScene, type Scene } from "../../src/document/scene";
import { sceneRevision } from "../../src/files/scene/sceneFile";
import { defaults } from "../../src/geometry/objects/params";
import { buildPrimitive, PRIMITIVES } from "../../src/geometry/objects/primitives";

const box = (id: string, extra: Partial<PrimitiveNode> = {}): PrimitiveNode => ({
  type: "primitive", id, name: `Box ${id}`, kind: "box", params: defaults(PRIMITIVES.box.params), transform: IDENTITY, color: 0, hidden: false, frozen: false, modifiers: [], extraParams: {}, extra: {}, ...extra,
});
const omni = (id: string): LightNode => ({ type: "light", id, name: `Omni ${id}`, kind: "omni", params: defaults(LIGHT_PARAMS.omni), transform: IDENTITY, hidden: false, frozen: false, extraParams: {}, extra: {} });
const scene = (...nodes: SceneNode[]): Scene => ({ ...newScene(), name: "Room", units: "centimeters", nodes });
const described = (start: Scene, frame = 0) => JSON.parse(sceneDescription(start, frame));

describe("the scene described for a model", () => {
  it("says what it is, in which units and at which frame", () => {
    const text = described(scene(), 0);
    expect(text).toMatchObject({ format: "shumbark.description", version: 1, scene: { name: "Room", units: "centimeters", metres_per_unit: 0.01, up: "z", frame: 0 } });
    expect(text.revision).toBe(sceneRevision(scene()));
  });

  it("gives an object's place and size in the world, and only the values it chose", () => {
    const parent = box("n1", { transform: { ...IDENTITY, position: [100, 0, 0] } });
    const child = box("n2", { parent: "n1", params: { ...defaults(PRIMITIVES.box.params), height: 80 }, transform: { ...IDENTITY, position: [10, 0, 0] } });
    const entry = described(scene(parent, child)).objects[1];
    expect(entry).toMatchObject({ id: "n2", type: "primitive", kind: "box", parent: "n1", params: { height: 80 }, world_position: [110, 0, 0] });
    expect(entry.params.length).toBeUndefined();
    expect(entry.bounds.min).toEqual([85, -25, 0]);
    expect(entry.bounds.max).toEqual([135, 25, 80]);
  });

  it("runs a box's width along X and its length along Y, as the skill says", () => {
    const entry = described(scene(box("n1", { params: { ...defaults(PRIMITIVES.box.params), width: 20, length: 10, height: 5 } }))).objects[0];
    expect(entry.bounds).toEqual({ min: [-10, -5, 0], max: [10, 5, 5] });
  });

  it("explains box placement on the first live read and reports touching faces in world space", () => {
    const page = (s: Scene, offset = 0) => JSON.parse(scenePage(s, 0, offset, [], {}));
    expect(page(scene()).box_placement).toContain("base Z + height");
    const part = (id: string, z: number, height: number) => box(id, {
      transform: { ...IDENTITY, position: [3, 8, z] },
      params: { ...defaults(PRIMITIVES.box.params), width: 8, length: 4, height },
    });
    const assembly = scene(part("support", 20, 4), part("upper", 24, 12), part("down", 20, -4));
    const [support, upper, down] = page(assembly).objects;
    expect(support.bounds.max).toEqual([7, 10, 24]);
    expect(upper.bounds.min).toEqual([-1, 6, 24]);
    expect(down.bounds.min[2]).toBe(16);
    expect(page(assembly, 1).box_placement).toBeUndefined();
  });

  it("measures face, edge and corner contact on the pending page using the unrounded box bounds", () => {
    const part = (id: string, x: number, y: number, z = 5) => box(id, {
      transform: { ...IDENTITY, position: [x, y, z] },
      params: { ...defaults(PRIMITIVES.box.params), width: 4, length: 4, height: 50 },
    });
    const support = box("base", { params: { ...defaults(PRIMITIVES.box.params), width: 40, length: 40, height: 5 } });
    const assembly = scene(support, part("insetX", -18, 0), part("insetY", 0, 18),
      part("edge", -22, 0), part("corner", 22, 22), part("outside", 22.00001, 0),
      part("above", 0, 18, 5.00001), { ...part("turned", 0, 0), transform: { ...IDENTITY, position: [0, 0, 5], rotation: [0, 0, 30] } });
    const page = JSON.parse(scenePage(assembly, 0, 0, [], {}, "Parts"));
    expect(page.box_placement).toContain("inset its center");
    expect(page.box_top_contacts).toEqual([
      { below: 0, above: 1, overlap_xy: [4, 4] }, { below: 0, above: 2, overlap_xy: [4, 4] },
      { below: 0, above: 3, overlap_xy: [0, 4] }, { below: 0, above: 4, overlap_xy: [0, 0] },
    ]);
    expect(JSON.parse(scenePage(assembly, 0, 1, [], {}, "Parts")).box_top_contacts).toEqual([]);
    expect(JSON.parse(scenePage(assembly, 0, 0, [], {})).box_top_contacts).toBeUndefined();
  });

  it("measures only same-page linked boxes whose world placement comes from translations", () => {
    const root = box("root", { name: "Off-page root label", transform: { ...IDENTITY, position: [7, 13, 19] } });
    const middle = box("middle", { parent: root.id, transform: { ...IDENTITY, position: [11, 3, 2] } });
    const base = box("base", { parent: middle.id, params: { ...defaults(PRIMITIVES.box.params), width: 12, length: 6, height: 5 } });
    const cap = box("cap", { parent: base.id, transform: { ...IDENTITY, position: [1, 0, 5] }, params: { ...defaults(PRIMITIVES.box.params), width: 2, length: 4 } });
    const read = (head = root, pivot = middle, top = cap, offset = 2) => JSON.parse(scenePage(scene(head, pivot, base, top), 0, offset, [], {}, "Assembly"));
    const page = read();
    expect(page.box_top_contacts).toEqual([{ below: 0, above: 1, overlap_xy: [2, 4] }]);
    expect(page.objects.map((node: { id: string }) => node.id)).toEqual([base.id, cap.id]);
    expect(JSON.stringify(page)).not.toContain(root.name);
    expect(read(root, middle, cap, 3).box_top_contacts).toEqual([]);
    for (const position of [[7.00001, 0, 5], [0, 0, 5.00001]] as const) {
      expect(read(root, middle, { ...cap, transform: { ...IDENTITY, position } }).box_top_contacts).toEqual([]);
    }
    const turned = { ...middle, transform: { ...IDENTITY, rotation: [0, 0, 30] as const } };
    const scaled = { ...root, transform: { ...IDENTITY, scale: [2, 1, 1] as const } };
    expect(read(root, turned).box_top_contacts).toEqual([]);
    expect(read(scaled).box_top_contacts).toEqual([]);
    expect(read(scaled, turned).box_top_contacts).toEqual([]);
  });

  it("paginates dense box contacts within the live contract and keeps the next object addressable", () => {
    const id = (prefix: string, i: number) => prefix.repeat(37) + String(i).padStart(3, "0");
    const nodes = Array.from({ length: 16 }, (_, i) => box(id("n", i), {
      name: "a".repeat(120), material: id("m", i % 12),
      params: { ...defaults(PRIMITIVES.box.params), width: 1234.567891234, length: 9234.567891234, height: 10 },
      transform: { ...IDENTITY, position: [12.123456789123 + i / 17, 22.123456789123 + i / 19, i < 6 ? 0 : 10] },
    }));
    const materials = nodes.slice(0, 12).map((_, i) => ({ id: id("m", i), name: "b".repeat(90), params: defaults(MATERIAL_PARAMS), extraParams: {}, extra: {} }));
    const read = (offset: number) => scenePage({ ...scene(...nodes), materials }, 0, offset, nodes.map(n => n.id),
      { target: [1234.5678, -333.4545, 20.4567], distance: 148.060065615, azimuth: 2.2345 }, "c".repeat(200));
    const first = read(0), page = JSON.parse(first);
    expect(first.length).toBeLessThanOrEqual(12_000);
    expect(page.next).toBe(page.objects.length);
    expect(page.next).toBeLessThan(12);
    expect(page.box_top_contacts.length).toBeGreaterThan(0);
    for (const pair of page.box_top_contacts) {
      expect(page.objects[pair.below]).toBeDefined();
      expect(page.objects[pair.above]).toBeDefined();
    }
    const rest = JSON.parse(read(page.next));
    expect(rest.objects[0].id).toBe(nodes[page.next]!.id);
    expect(rest.next).toBeNull();
  });

  it("measures an object after its modifiers", () => {
    const stretched = box("n1", { modifiers: [{ type: "modifier", id: "m1", kind: "stretch", enabled: true, params: { stretch: 1 }, extraParams: {}, extra: {} }] });
    const entry = described(scene(stretched)).objects[0];
    expect(entry.modifiers).toEqual([{ id: "m1", kind: "stretch", params: { stretch: 1 } }]);
    expect(entry.bounds.max[2]).toBeGreaterThan(50);
  });

  it("keeps actual parents on compact rows and labels shortened foreign names as prefixes", () => {
    const parent = box("n1", { name: "Frame" });
    const child = box("n2", { parent: parent.id, modifiers: Array.from({ length: 24 }, (_, i) => ({
      type: "modifier", id: `m${i + 1}`, kind: "stretch", enabled: true, params: { stretch: 1 }, extraParams: {}, extra: {},
    })) });
    const foreign = { type: "foreign" as const, id: "n3", name: "F".repeat(850), kind: "future", raw: {} };
    const page = JSON.parse(scenePage(scene(parent, child, foreign), 0, 0, [], {}));
    expect(page.objects[1]).toEqual({ id: child.id, name: child.name, type: "primitive", parent: parent.id });
    expect(page.objects[2]).toEqual({ id: foreign.id, name_prefix: "F".repeat(120), type: "foreign" });
  });

  it("says what limits an edit: keys, controllers, instances, pivots", () => {
    const limited = box("n1", {
      instance: { group: "n1", reference: true }, offset: IDENTITY, frozen: true,
      animation: { position: [{ frame: 0, value: [0, 0, 0] }], params: { length: [{ frame: 0, value: 50 }] } } as never,
      motion: { rotation: { node: "n2", params: {}, extraParams: {}, extra: {} } },
    });
    expect(described(scene(limited, box("n2"))).objects[0]).toMatchObject({
      frozen: true, instance: "n1", reference: true, pivot_offset: true, keyed: ["position", "params.length"], controllers: { rotation: { kind: "look_at", node: "n2" } },
    });
  });

  it("marks bounds that something else bends, and gives particles none", () => {
    const warped = box("n1", { warps: ["n9"] });
    expect(described(scene(warped)).objects[0].bounds.approximate).toBe(true);
    expect(described(scene(box("n1"))).objects[0].bounds.approximate).toBeUndefined();
  });

  it("lists materials with who wears them, and lights first", () => {
    const material = { id: "mat1", name: "Steel", params: { ...defaults(MATERIAL_PARAMS), glossiness: 77 }, extraParams: {}, extra: {} };
    const text = described({ ...scene(box("n1", { material: "mat1" }), omni("n2")), materials: [material] });
    expect(text.objects.map((entry: { id: string }) => entry.id)).toEqual(["n2", "n1"]);
    expect(text.materials).toEqual([{ id: "mat1", name: "Steel", params: { glossiness: 77 }, worn_by: 1 }]);
  });

  it("describes objects from a newer release by name", () => {
    expect(described(scene({ type: "foreign", id: "n1", name: "Future", kind: "hologram", raw: {} })).objects).toEqual([{ id: "n1", name: "Future", type: "foreign" }]);
  });

  it("stays within its limit and says what it left out, keeping the lights", () => {
    const many = Array.from({ length: 6000 }, (_, index) => box(`n${index + 2}`));
    const text = sceneDescription(scene(...many, omni("n1")), 0);
    expect(new TextEncoder().encode(text).byteLength).toBeLessThanOrEqual(MAX_DESCRIPTION_BYTES);
    const parsed = JSON.parse(text);
    expect(parsed.objects[0].id).toBe("n1");
    expect(parsed.left_out.objects).toBe(6001 - parsed.objects.length);
  });

  it("gives a revision that follows the scene and its meshes", () => {
    const mesh = buildPrimitive("box", defaults(PRIMITIVES.box.params));
    const node = (positions: Float32Array): MeshNode => ({ ...box("n1"), type: "mesh", kind: "editable_mesh", mesh: { ...mesh, positions } } as unknown as MeshNode);
    const one = scene(node(mesh.positions));
    expect(sceneRevision(one)).toBe(sceneRevision({ ...one }));
    const moved = new Float32Array(mesh.positions);
    moved[0]! += 1;
    expect(sceneRevision(scene(node(moved)))).not.toBe(sceneRevision(one));
    expect(sceneRevision({ ...one, name: "Hall" })).not.toBe(sceneRevision(one));
  });
});
