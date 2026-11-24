// @vitest-environment node
import { describe, expect, it } from "vitest";
import { readChangeSet, type ChangeSet } from "../../src/changes/format";
import { applyChanges } from "../../src/changes/operations";
import { LIGHT_PARAMS, type LightKind } from "../../src/document/lights";
import { MATERIAL_PARAMS, type Material } from "../../src/document/materials";
import { IDENTITY, type GroupNode, type LightNode, type ObjectNode, type PrimitiveNode, type SceneNode } from "../../src/document/nodes";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { defaults } from "../../src/geometry/objects/params";
import { PRIMITIVES } from "../../src/geometry/objects/primitives";
import { nodeById, worldMatrix } from "../../src/hierarchy/links";

const box = (id: string, name: string, extra: Partial<PrimitiveNode> = {}): PrimitiveNode => ({
  type: "primitive", id, name, kind: "box", params: defaults(PRIMITIVES.box.params), transform: IDENTITY, color: 0, hidden: false, frozen: false, modifiers: [], extraParams: {}, extra: {}, ...extra,
});
const light = (id: string, name: string, kind: LightKind = "omni", extra: Partial<LightNode> = {}): LightNode => ({
  type: "light", id, name, kind, params: defaults(LIGHT_PARAMS[kind]), transform: IDENTITY, hidden: false, frozen: false, extraParams: {}, extra: {}, ...extra,
});
const head = (id: string, name: string): GroupNode => ({ type: "group", id, name, open: false, transform: IDENTITY, hidden: false, frozen: false, extra: {} });
const material = (id: string, name: string): Material => ({ id, name, params: defaults(MATERIAL_PARAMS), extraParams: {}, extra: {} });
const scene = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const changes = (groups: readonly (readonly Record<string, unknown>[])[], objects: Record<string, string> = {}): ChangeSet =>
  readChangeSet(JSON.stringify({ format: "shumbark.changes", version: 1, title: "T", basis: { objects }, groups: groups.map((ops, index) => ({ title: `G${index}`, ops })) }));
const all = (set: ChangeSet) => new Set(set.groups.map((_, index) => index));
const run = (start: Scene, ...ops: Record<string, unknown>[]) => applyChanges(start, changes([ops]), all(changes([ops])));
const reason = (start: Scene, ...ops: Record<string, unknown>[]) => run(start, ...ops).groups[0]!.reason;
const object = (result: Scene, id: string) => nodeById(result, id) as ObjectNode;
const paramsOf = (result: Scene, id: string) => (object(result, id) as PrimitiveNode).params;
/** The file reader's view of a scene: what a save and an open would make of it. */
const reopened = (start: Scene) => sceneFromJson(JSON.parse(JSON.stringify(sceneToJson(start))));

describe("carrying out a change set", () => {
  it("changes parameters, and nothing when a group is left unticked", () => {
    const start = scene(box("n1", "Box"));
    const set = changes([[{ op: "set", target: "n1", params: { length: 80 } }]]);
    expect(paramsOf(applyChanges(start, set, all(set)).scene, "n1").length).toBe(80);
    const off = applyChanges(start, set, new Set());
    expect(off.scene).toBe(start);
    expect(off.groups[0]!.applied).toBe(false);
    expect(off.groups[0]!.lines).toEqual(["Box: Length 50 to 80"]);
  });

  it("gives the same result however the JSON orders a light's units and intensity", () => {
    const start = scene(light("n1", "Lamp", "omni", { params: { ...defaults(LIGHT_PARAMS.omni), units: "candela", intensity: 100 } }));
    const one = run(start, { op: "set", target: "n1", params: { units: "lumens", intensity: 1200 } });
    const other = run(start, { op: "set", target: "n1", params: { intensity: 1200, units: "lumens" } });
    expect(paramsOf(one.scene, "n1")).toEqual(paramsOf(other.scene, "n1"));
    expect(paramsOf(one.scene, "n1")).toMatchObject({ units: "lumens", intensity: 1200 });
  });

  it("keeps changes to two instances of one object", () => {
    const shared = { instance: { group: "n1" } };
    const start = scene(box("n1", "A", shared), box("n2", "B", shared));
    const { scene: result } = run(start, { op: "set", target: "n1", params: { length: 10 } }, { op: "set", target: "n2", params: { width: 20 } });
    for (const id of ["n1", "n2"]) expect(paramsOf(result, id)).toMatchObject({ length: 10, width: 20 });
  });

  it("lets a group's head stand for its members", () => {
    const members = { parent: "n3" };
    const start = { ...scene(box("n1", "A", members), box("n2", "B", members), head("n3", "G")), materials: [material("mat1", "Steel")] };
    expect(run(start, { op: "delete", targets: ["n3"] }).scene.nodes).toEqual([]);
    const hidden = run(start, { op: "hide", targets: ["n3"] }).scene;
    expect(["n1", "n2", "n3"].map((id) => object(hidden, id).hidden)).toEqual([true, true, true]);
    const worn = run(start, { op: "material.assign", targets: ["n3"], material: "mat1" }).scene;
    expect((object(worn, "n2") as PrimitiveNode).material).toBe("mat1");
    const copied = run(start, { op: "copy", targets: ["n3"] }).scene;
    expect(copied.nodes.filter((node) => node.type === "group")).toHaveLength(2);
    expect(copied.nodes).toHaveLength(6);
  });

  it("leaves a frozen object alone, and only flags a hidden one", () => {
    const start = scene(box("n1", "Cold", { frozen: true }), box("n2", "Away", { hidden: true }));
    expect(reason(start, { op: "set", target: "n1", params: { length: 1 } })).toMatch(/Cold is frozen/);
    expect(object(run(start, { op: "freeze", targets: ["n1"], value: false }).scene, "n1").frozen).toBe(false);
    expect(run(start, { op: "set", target: "n2", params: { length: 1 } }).groups[0]!.flags).toContain("Away is hidden.");
    const members = scene(box("n1", "Cold", { frozen: true, parent: "n3" }), box("n2", "Warm", { parent: "n3" }), head("n3", "G"));
    const shown = run(members, { op: "hide", targets: ["n3"] });
    expect(object(shown.scene, "n1").hidden).toBe(false);
    expect(shown.groups[0]!.flags).toContain("Cold is frozen and stays as it is.");
  });

  it("treats an id whose object has another name now as missing", () => {
    const start = scene(box("n1", "New"), box("n2", "Other"));
    const set = changes([[{ op: "delete", targets: ["n1"] }], [{ op: "delete", targets: ["n2"] }]], { n1: "Old", n2: "Other" });
    const outcome = applyChanges(start, set, all(set));
    expect(outcome.groups[0]!.reason).toMatch(/n1 was Old .* is New/);
    expect(outcome.groups[1]!.applied).toBe(true);
    expect(outcome.scene.nodes.map((node) => node.id)).toEqual(["n1"]);
  });

  it("flags ids it has no name for, but does not stop them", () => {
    expect(run(scene(box("n1", "Box")), { op: "set", target: "n1", params: { length: 1 } }).groups[0]!.flags.join()).toMatch(/does not say .*Box/);
  });

  it("lets two objects swap materials, though the library drops what nothing wears", () => {
    const start = { ...scene(box("n1", "A", { material: "mat1" }), box("n2", "B", { material: "mat2" })), materials: [material("mat1", "Steel"), material("mat2", "Oak")] };
    const { scene: result } = run(start, { op: "material.assign", targets: ["n1"], material: "mat2" }, { op: "material.assign", targets: ["n2"], material: "mat1" });
    expect([(object(result, "n1") as PrimitiveNode).material, (object(result, "n2") as PrimitiveNode).material]).toEqual(["mat2", "mat1"]);
    expect(result.materials.map((item) => item.id).sort()).toEqual(["mat1", "mat2"]);
  });

  it("wants a new material worn by the end of its group", () => {
    const start = scene(box("n1", "A"));
    expect(reason(start, { op: "material.new", as: "c", preset: "Copper" })).toMatch(/no object wears it/);
    const { scene: result } = run(start, { op: "material.new", as: "c", preset: "copper", params: { glossiness: 12 } }, { op: "material.assign", targets: ["n1"], material: "c" });
    expect(result.materials[0]).toMatchObject({ id: "mat1", name: "Copper" });
    expect(result.materials[0]!.params.glossiness).toBe(12);
  });

  it("says who else wears a material it changes", () => {
    const start = { ...scene(box("n1", "A", { material: "mat1" }), box("n2", "B", { material: "mat1" })), materials: [material("mat1", "Steel")] };
    expect(run(start, { op: "material.set", material: "mat1", params: { glossiness: 77 } }).groups[0]!.lines.join()).toMatch(/Material Steel: Glossiness .* to 77 \(worn by A, B\)/);
  });

  it("will not change what has keys or what a controller sets", () => {
    const keyed = box("n1", "Keyed", { animation: { position: [{ frame: 0, value: [0, 0, 0] }], params: { length: [{ frame: 0, value: 5 }] } } as never });
    const start = scene(keyed, light("n2", "Spot", "spot", { motion: { rotation: { node: "n1", params: {}, extraParams: {}, extra: {} } } }));
    expect(reason(start, { op: "transform", target: "n1", position: [1, 2, 3] })).toMatch(/animated/);
    expect(reason(start, { op: "set", target: "n1", params: { length: 9 } })).toMatch(/animated/);
    expect(reason(start, { op: "link", targets: ["n1"], parent: "n2" })).toMatch(/animated/);
    expect(reason(start, { op: "transform", target: "n2", rotation: [1, 2, 3] })).toMatch(/looks at a target/);
    expect(run(start, { op: "set", target: "n1", params: { width: 9 } }).groups[0]!.applied).toBe(true);
  });

  it("takes a transform relative to the parent or in the world", () => {
    const start = scene(box("n1", "Parent", { transform: { ...IDENTITY, position: [10, 0, 0] } }), box("n2", "Child", { parent: "n1" }));
    expect(object(run(start, { op: "transform", target: "n2", position: [1, 0, 0] }).scene, "n2").transform.position).toEqual([1, 0, 0]);
    const { scene: world } = run(start, { op: "transform", target: "n2", position: [15, 0, 0], space: "world" });
    expect(object(world, "n2").transform.position).toEqual([5, 0, 0]);
    expect(worldMatrix(world, "n2").elements[12]).toBe(15);
    expect(reason(start, { op: "transform", target: "n2", position: [1e10, 0, 0] })).toMatch(/out of range/);
    expect(reason(start, { op: "transform", target: "n2", scale: [0, 1, 1] })).toMatch(/out of range/);
    expect(reason(start, { op: "transform", target: "n2", position: [1, 2] })).toMatch(/three numbers/);
    expect(reason(start, { op: "transform", target: "n2" })).toMatch(/names no/);
  });

  it("creates objects, by a name later groups can use", () => {
    const set = changes([
      [{ op: "create", as: "b", node: "box", name: "Table", position: [1, 2, 3], params: { height: 75 } }],
      [{ op: "set", target: "b", params: { width: 120 } }, { op: "colour", targets: ["b"], colour: "#112233" }],
    ]);
    const { scene: result, groups } = applyChanges(newScene(), set, all(set));
    expect(groups.map((group) => group.reason)).toEqual([undefined, undefined]);
    expect(result.nodes).toHaveLength(1);
    expect(result.nodes[0]).toMatchObject({ id: "n1", name: "Table", color: 0x112233, transform: { position: [1, 2, 3] } });
    expect(paramsOf(result, "n1")).toMatchObject({ height: 75, width: 120, length: 50 });
    expect(groups[0]!.lines[0]).toMatch(/Create Table \(box\) at 1, 2, 3, Height 75/);
    expect(() => reopened(result)).not.toThrow();
  });

  it("stops a group that uses what an unticked group makes, and carries on when it is ticked", () => {
    const set = changes([[{ op: "create", as: "b", node: "box" }], [{ op: "set", target: "b", params: { width: 1 } }]]);
    const off = applyChanges(newScene(), set, new Set([1]));
    expect(off.groups[1]!.reason).toMatch(/no object b here: if another group makes it/);
    expect(applyChanges(newScene(), set, all(set)).groups[1]!.applied).toBe(true);
  });

  it("aims lights and cameras at a point, with a target to move", () => {
    const { scene: result } = run(newScene(), { op: "create", as: "c", node: "camera", position: [0, -100, 50], aim: [0, 0, 20] });
    expect(result.nodes.map((node) => node.type).sort()).toEqual(["camera", "target"]);
    const camera = result.nodes.find((node) => node.type === "camera") as ObjectNode, target = result.nodes.find((node) => node.type === "target") as ObjectNode;
    expect(camera.motion?.rotation?.node).toBe(target.id);
    expect(target).toMatchObject({ name: `${camera.name}.Target`, transform: { position: [0, 0, 20] } });
    expect(() => reopened(result)).not.toThrow();
    expect(reason(newScene(), { op: "create", node: "omni", aim: [0, 0, 0] })).toMatch(/cannot be aimed/);
  });

  it("makes a first Daylight expose for daylight, as the interface does", () => {
    const { scene: result, groups } = run(newScene(), { op: "create", node: "sun", params: { hour: 16.5 } });
    expect(result.render).toMatchObject({ physicalCamera: true, ev: 15, toneMapping: "agx" });
    expect(groups[0]!.lines.join()).toMatch(/Render Setup: .*Physical camera off to on/);
  });

  it("builds splines from points, and only splines", () => {
    const { scene: result } = run(newScene(), { op: "create", node: "spline", points: [[0, 0, 0], [10, 0, 0], [10, 10, 0]], closed: true, smooth: true });
    expect(result.nodes[0]).toMatchObject({ type: "spline", shape: { splines: [{ closed: true, knots: [{ type: "smooth" }, {}, {}] }] } });
    expect(() => reopened(result)).not.toThrow();
    expect(reason(newScene(), { op: "create", node: "spline", points: [[0, 0, 0]] })).toMatch(/2 to/);
    expect(reason(newScene(), { op: "create", node: "box", points: [[0, 0, 0]] })).toMatch(/Only a spline/);
  });

  it("stands copies in a pattern, about a centre if given", () => {
    const start = scene(box("n1", "Step"));
    const { scene: result } = run(start, { op: "array", targets: ["n1"], counts: [4, 1, 1], move: [0, 0, 18], rotate: [0, 0, 90], center: [0, 0, 0] });
    expect(result.nodes).toHaveLength(4);
    expect(object(result, "n4").transform.position[2]).toBeCloseTo(54);
    expect(reason(start, { op: "array", targets: ["n1"], counts: [5000, 1, 1] })).toMatch(/at most/);
    expect(reason(start, { op: "array", targets: ["n1"], counts: [1, 1, 1] })).toMatch(/no copies/);
  });

  it("names the copy of the first target, and shares what instances share", () => {
    const start = scene(box("n1", "A"));
    const { scene: result } = run(start, { op: "copy", targets: ["n1"], mode: "instance", as: "twin" }, { op: "set", target: "twin", params: { length: 7 } });
    expect(result.nodes).toHaveLength(2);
    expect(paramsOf(result, "n1").length).toBe(7);
  });

  it("works a modifier stack", () => {
    const start = scene(box("n1", "A"));
    const { scene: result } = run(start, { op: "modifier.add", target: "n1", kind: "taper", as: "t", params: { amount: 0.5 } }, { op: "modifier.add", target: "n1", kind: "bend" }, { op: "modifier.move", target: "n1", modifier: "t", by: 1 }, { op: "modifier.enable", target: "n1", modifier: "t", value: false });
    const stack = (object(result, "n1") as PrimitiveNode).modifiers;
    expect(stack.map((entry) => entry.kind)).toEqual(["bend", "taper"]);
    expect(stack[1]).toMatchObject({ enabled: false, params: { amount: 0.5 } });
    expect(reason(start, { op: "modifier.add", target: "n1", kind: "nope" })).toMatch(/no modifier nope/);
    expect(reason(start, { op: "modifier.add", target: "n1", kind: "morph" })).toMatch(/only the interface/);
    expect(reason(start, { op: "modifier.add", target: "n1", kind: "extrude" })).toMatch(/does not fit/);
    expect(reason(start, { op: "modifier.set", target: "n1", modifier: "m9", params: {} })).toMatch(/no modifier m9/);
    expect(reason(start, { op: "modifier.add", target: "n1", kind: "bend", params: { nope: 1 } })).toMatch(/no parameter nope/);
  });

  it("changes only the Render Setup values it names, within their ranges", () => {
    const { scene: result, groups } = run(newScene(), { op: "render", settings: { ev: 13, tone_mapping: "agx" } });
    expect(result.render).toMatchObject({ ev: 13, toneMapping: "agx", width: newScene().render.width });
    expect(groups[0]!.lines[0]).toMatch(/Render Setup: .*EV 15 to 13/);
    expect(reason(newScene(), { op: "render", settings: { ev: 99 } })).toMatch(/EV must be from/);
    expect(reason(newScene(), { op: "render", settings: { nope: 1 } })).toMatch(/no setting nope/);
    expect(reason(newScene(), { op: "render", settings: { ev: null } })).toMatch(/needs a value/);
    expect(run(newScene(), { op: "render", settings: { ev: 12 }, was: { ev: 10 } }).groups[0]!.flags.join()).toMatch(/ev is not the value/);
  });

  it("changes only the environment it names, and keeps what it cannot name", () => {
    const hdri = { image: { name: "a.hdr", sha256: "0".repeat(64) }, rotation: 0, strength: 1 } as never;
    const start: Scene = { ...newScene(), environment: { ...newScene().environment, hdri } };
    const { scene: result } = run(start, { op: "environment", background: "#102030", sky: { light: 50 } });
    expect(result.environment).toMatchObject({ background: 0x102030, sky: { light: 50, zenith: 0x3a6db4 }, hdri });
    expect(run({ ...result }, { op: "environment", sky: null }).scene.environment.sky).toBeUndefined();
    expect(reason(newScene(), { op: "environment", fog: { near: 10, far: 5 } })).toMatch(/farther/);
    expect(reason(newScene(), { op: "environment", sky: { nope: 1 } })).toMatch(/no setting nope/);
    expect(reason(newScene(), { op: "environment", background: "red" })).toMatch(/colour is invalid/);
  });

  it("selects, or keeps a named selection", () => {
    const start = scene(box("n1", "A"));
    expect(run(start, { op: "selection", targets: ["n1"] }).selection).toEqual(["n1"]);
    expect(run(start, { op: "selection", targets: ["n1"], name: "Set" }).scene.selectionSets).toEqual([{ name: "Set", nodes: ["n1"] }]);
  });

  it("reports values it limits and what one value does to another", () => {
    const start = scene(light("n1", "Spot", "spot"));
    const limited = run(start, { op: "set", target: "n1", params: { multiplier: 1000 } });
    expect(paramsOf(limited.scene, "n1").multiplier).toBe(100);
    expect(limited.groups[0]!.flags.join()).toMatch(/Multiplier is 100; the change set asked for 1000/);
    const moved = run(start, { op: "set", target: "n1", params: { hotspot: 90 } });
    expect(moved.groups[0]!.lines[0]).toMatch(/Hotspot .* Falloff/);
    const close = run(start, { op: "set", target: "n1", params: { hotspot: 40, falloff: 40.2 } });
    expect(close.groups[0]!.flags.join()).toMatch(/Hotspot .* comes out as 39\.7, not the 40/);
  });

  it("compares what the agent read with the scene it read, not with what the change set has done so far", () => {
    const outcome = run(newScene(), { op: "create", node: "sun" }, { op: "render", settings: { ev: 13 }, was: { physical_camera: false, ev: 15, tone_mapping: "none" } });
    expect(outcome.groups[0]!.flags.join()).not.toMatch(/not the value/);
    const start = scene(box("n1", "A"));
    const set = run(start, { op: "set", target: "n1", params: { length: 80 } }, { op: "set", target: "n1", params: { length: 90 }, was: { length: 50 } });
    expect(set.groups[0]!.flags.join()).not.toMatch(/not the value/);
  });

  it("says how a new object is turned, what it is modified by and what it wears", () => {
    const line = run(newScene(), { op: "create", as: "b", node: "box", name: "Shelf", rotation: [0, 0, 18], scale: [1, 2, 1] }, { op: "modifier.add", target: "b", kind: "taper", params: { amount: 0.5 } }, { op: "material.new", as: "m", preset: "Copper" }, { op: "material.assign", targets: ["b"], material: "m" }).groups[0]!.lines[0];
    expect(line).toMatch(/Create Shelf \(box\) at 0, 0, 0, Rotation 0, 0, 18, Scale 1, 2, 1, taper Amount 0\.5, Material Copper/);
  });

  it("flags a value that is not what the agent read, rounding allowed for", () => {
    const start = scene(box("n1", "A"));
    expect(run(start, { op: "set", target: "n1", params: { length: 1 }, was: { length: 49 } }).groups[0]!.flags.join()).toMatch(/not the value the agent read/);
    expect(run(start, { op: "set", target: "n1", params: { length: 1 }, was: { length: 50.00001 } }).groups[0]!.flags.join()).not.toMatch(/not the value/);
  });

  it("refuses what it cannot do, with the reason, and goes on to the next group", () => {
    const start = scene(box("n1", "A"));
    expect(reason(start, { op: "note.add", text: "x" })).toMatch(/cannot do note\.add/);
    expect(reason(start, { op: "__proto__" })).toMatch(/cannot do/);
    expect(reason(start, { op: "constructor" })).toMatch(/cannot do/);
    expect(reason(start, { op: "set", target: "n1", params: { length: 1 }, extra: 1 })).toMatch(/does not know: extra/);
    expect(reason(start, { op: "set", target: "n1", params: { nope: 1 } })).toMatch(/no parameter nope/);
    expect(reason(start, { op: "set", target: "n1", params: { length: "long" } })).toMatch(/must be a number/);
    expect(reason(start, { op: "set", target: "n9", params: {} })).toMatch(/no object n9/);
    expect(reason(start, { op: "create", node: "bone" })).toMatch(/cannot create bone/);
    expect(reason(start, { op: "rename", target: "n1", name: "a\u0001" })).toMatch(/printable/);
    const set = changes([[{ op: "nope" }], [{ op: "set", target: "n1", params: { length: 1 } }]]);
    expect(applyChanges(start, set, all(set)).applied).toBe(1);
  });

  it("will not delete the parent of an object from a newer release", () => {
    const foreign: SceneNode = { type: "foreign", id: "n2", name: "Future", kind: "hologram", raw: { id: "n2", name: "Future", kind: "hologram", parent: "n1" } };
    const start = scene(box("n1", "A"), foreign);
    expect(reason(start, { op: "delete", targets: ["n1"] })).toMatch(/Future comes from a newer release/);
    expect(reason(start, { op: "set", target: "n2", params: {} })).toMatch(/Future comes from a newer release/);
  });

  it("shows what a delete takes with it, and keeps the scene one that can be opened", () => {
    const start = scene(box("n1", "A", { transform: { ...IDENTITY, position: [5, 0, 0] } }), box("n2", "B", { parent: "n1" }));
    const outcome = run(start, { op: "delete", targets: ["n1"] });
    expect(outcome.groups[0]!.lines.join("|")).toMatch(/B: Position 0, 0, 0 to 5, 0, 0, unlinked\|Delete A/);
    expect(() => reopened(outcome.scene)).not.toThrow();
  });

  it("says when a group changes nothing", () => {
    expect(run(scene(box("n1", "A")), { op: "set", target: "n1", params: { length: 50 } }).groups[0]!.lines).toEqual(["This changes nothing."]);
  });
});

describe("every problem at once, for an agent", () => {
  const problems = (start: Scene, groups: readonly (readonly Record<string, unknown>[])[]) => {
    const set = changes(groups);
    return applyChanges(start, set, all(set), { problems: true }).groups.map((group) => group.problems);
  };

  it("names every unknown parameter together with the ones the node has", () => {
    const [found] = problems(newScene(), [[{ op: "create", node: "sun", name: "Sun", params: { elevation: 10, intensity: 2, color: "#ffaa55" } }]]);
    expect(found).toEqual([expect.stringMatching(/^Sun has no parameters elevation, intensity, color; its parameters are on, multiplier, .*\bhour\b/)]);
    expect(reason(newScene(), { op: "create", node: "box", color: "#ff0000" })).toMatch(/does not know: color; its fields are .*\bcolour\b/);
  });

  it("goes on past a refused operation to the independent ones, leaving out what follows from it", () => {
    const [found] = problems(scene(box("n1", "Table")), [[
      { op: "create", as: "c0", node: "box", name: "Chair", params: { colour: "red" } },
      { op: "transform", target: "c0", position: [1, 2, 3] },
      { op: "set", target: "n1", params: { length: "long" } },
      { op: "create", node: "omni", name: "Pendant", position: [0, 0, 160] },
      { op: "create", node: "omni", name: "Lamp", color: "#ffffff" },
    ]]);
    expect(found).toEqual([
      expect.stringMatching(/^Chair has no parameter colour; its parameters are length, width, height/),
      expect.stringMatching(/^Table: Length must be a number/),
      expect.stringMatching(/^The create operation has a field this release does not know: color/),
    ]);
  });

  it("counts a name made again after a refused operation as made", () => {
    const [found] = problems(newScene(), [[
      { op: "create", as: "c0", node: "box", name: "Chair", params: { size: 1 } },
      { op: "create", as: "c0", node: "box", name: "Chair" },
      { op: "set", target: "c0", params: { nope: 1 } },
    ]]);
    expect(found).toEqual([expect.stringMatching(/no parameter size/), expect.stringMatching(/no parameter nope/)]);
  });

  it("leaves out what follows from an earlier group that cannot apply, and finds what does not", () => {
    expect(problems(newScene(), [
      [{ op: "create", as: "c0", node: "box", name: "Chair", params: { size: 1 } }],
      [{ op: "transform", target: "c0", position: [1, 0, 0] }],
      [{ op: "create", node: "box", name: "Shelf", params: { depth: 1 } }],
    ])).toEqual([[expect.stringMatching(/^Chair has no parameter size/)], [], [expect.stringMatching(/^Shelf has no parameter depth/)]]);
  });

  it("keeps a name given twice naming what it first named, so what uses it is still checked", () => {
    expect(problems(newScene(), [
      [{ op: "create", as: "c0", node: "box", name: "Chair" }],
      [{ op: "create", as: "c0", node: "box", name: "Chair 2" }],
      [{ op: "set", target: "c0", params: { nope: 1 } }],
    ])).toEqual([undefined, [expect.stringMatching(/uses the name c0 twice/)], [expect.stringMatching(/^Chair has no parameter nope/)]]);
    expect(problems(newScene(), [[
      { op: "create", as: "c0", node: "box", name: "Chair" },
      { op: "create", as: "c0", node: "box", name: "Chair 2" },
      { op: "set", target: "c0", params: { nope: 1 } },
    ]])).toEqual([[expect.stringMatching(/uses the name c0 twice/), expect.stringMatching(/^Chair has no parameter nope/)]]);
  });

  it("names the operations there are when a change set asks for one there is not", () => {
    expect(reason(newScene(), { op: "set_material", targets: ["n1"] })).toMatch(/^This release cannot do set_material; it can do create, .*\bmaterial\.new, material\.set, material\.assign\b.*\.$/);
  });

  it("says an operation is one it cannot do even when what it names was not made", () => {
    expect(problems(newScene(), [[
      { op: "create", as: "c0", node: "box", name: "Chair", params: { size: 1 } },
      { op: "set_material", target: "c0", material: "wood" },
      { op: "transform", target: "c0", position: [1, 0, 0] },
    ]])).toEqual([[expect.stringMatching(/^Chair has no parameter size/), expect.stringMatching(/^This release cannot do set_material; it can do create, /)]]);
    expect(problems(newScene(), [
      [{ op: "create", as: "c0", node: "box", name: "Chair", params: { size: 1 } }],
      [{ op: "update", targets: ["c0"] }],
    ])).toEqual([[expect.stringMatching(/^Chair has no parameter size/)], [expect.stringMatching(/^This release cannot do update; it can do /)]]);
  });

  it("keeps each of an operation's parameter problems a problem of its own", () => {
    const [found] = problems(newScene(), [[{ op: "create", node: "box", name: "Chair", params: { width: "wide", length: "long", nope: 1 } }]]);
    expect(found).toEqual([expect.stringMatching(/^Chair has no parameter nope;/), expect.stringMatching(/^Chair: \w+ must be a number\.$/), expect.stringMatching(/^Chair: \w+ must be a number\.$/)]);
    expect(reason(newScene(), { op: "create", node: "box", name: "Chair", params: { width: "wide", nope: 1 } })).toMatch(/^Chair has no parameter nope; .*\. Chair: \w+ must be a number\.$/);
  });

  it("names every unknown setting with the ones there are, and keeps a long list of keys short", () => {
    expect(reason(newScene(), { op: "render", settings: { samples_typo: 4, width_typo: 800 } })).toMatch(/^Render Setup has no settings samples_typo, width_typo; its settings are width, height, .*\bsamples\b.* and \d+ more\.$/);
    expect(reason(newScene(), { op: "environment", sky: { zenit: "#ffffff", horizont: "#000000" } })).toBe("The sky has no settings zenit, horizont; its settings are zenith, horizon, ground, light.");
    const [found] = problems(newScene(), [[{ op: "material.new", as: "m", params: { roughness: 0.5 } }]]);
    expect(found).toEqual([expect.stringMatching(/has no parameter roughness; its parameters are diffuse, .* and \d+ more\.$/)]);
    expect(found![0]!.length).toBeLessThan(300);
  });

  it("runs a group's own checks only once every operation was tried", () => {
    expect(problems(newScene(), [[
      { op: "create", as: "c0", node: "box", name: "Chair", params: { size: 1 } },
      { op: "material.new", as: "wood", preset: "Varnished Wood" },
      { op: "material.assign", targets: ["c0"], material: "wood" },
    ]])).toEqual([[expect.stringMatching(/no parameter size/)]]);
    expect(problems(newScene(), [[{ op: "material.new", as: "wood", preset: "Varnished Wood" }]])).toEqual([[expect.stringMatching(/no object wears it/)]]);
  });

  it("looks for further problems only when asked, and changes nothing that applies", () => {
    const start = scene(box("n1", "A"));
    const bad = changes([[{ op: "set", target: "n1", params: { nope: 1, nada: 2 } }]]);
    const plain = applyChanges(start, bad, all(bad));
    expect(plain.groups[0]!.problems).toBeUndefined();
    expect(plain.groups[0]!.reason).toMatch(/^A has no parameters nope, nada; its parameters are /);
    const good = changes([[{ op: "set", target: "n1", params: { length: 80 } }]]);
    expect(applyChanges(start, good, all(good), { problems: true })).toEqual(applyChanges(start, good, all(good)));
  });
});
