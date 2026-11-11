// @vitest-environment node
import { describe, expect, it } from "vitest";
import { assignMaterial, removeMaterial } from "../../src/document/edits";
import { collapseNodes } from "../../src/document/editmesh";
import { evaluateNode } from "../../src/document/evaluate";
import { lookSlot, MATERIAL_PARAMS, materialFromJson, materialLooks, materialToJson, withSub, withSubCount, type Material } from "../../src/document/materials";
import { type GeometryNode, type MeshNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { gatherExport } from "../../src/files/exchange/formats";
import { extrudeFaces, facesWithId, setFaceIds } from "../../src/geometry/mesh/editing";
import { faceCount, materialId } from "../../src/geometry/mesh/polymesh";
import { MODIFIERS } from "../../src/geometry/modifiers/registry";
import { defaults } from "../../src/geometry/objects/params";
import { shadedGeometry } from "../../src/viewports/objects";

const material = (id: string, name: string): Material => ({ id, name, params: defaults(MATERIAL_PARAMS), extraParams: {}, extra: {} });
const box = () => nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" }) as GeometryNode;
const ids = (mesh: Parameters<typeof materialId>[0]) => Array.from({ length: faceCount(mesh) }, (_, face) => materialId(mesh, face));
/** A Multi/Sub-Object of three: red, none and blue. */
const multi = withSub(withSub(withSubCount(material("mat3", "Multi"), 3), 0, "mat1"), 2, "mat2");

describe("material IDs", () => {
  it("number a box's sides 1 to 6 and follow its faces through edits and modifiers", () => {
    const own = evaluateNode(box()).mesh;
    expect(ids(own)).toEqual([1, 2, 3, 5, 6, 4]);
    const set = setFaceIds(own, new Set([0, 1]), 7);
    expect([...facesWithId(set, 7)]).toEqual([0, 1]);
    // An extrusion's new sides take the ID of the polygon they rise from.
    expect(ids(extrudeFaces(set, new Set([1]), 5, false)).slice(6)).toEqual([7, 7, 7, 7]);
    expect(ids(MODIFIERS.meshsmooth.apply(set, defaults(MODIFIERS.meshsmooth.params)).mesh).slice(0, 8)).toEqual([7, 7, 7, 7, 7, 7, 7, 7]);
    expect(new Set(ids(MODIFIERS.material.apply(own, { material_id: 3 }).mesh))).toEqual(new Set([3]));
  });

  it("stay with an editable mesh in its node, and come back from a file", () => {
    let scene: Scene = { ...newScene(), nodes: [box()] };
    scene = collapseNodes(scene, ["n1"], true);
    const mesh = (scene.nodes[0] as MeshNode).mesh;
    const json = nodeToJson(scene.nodes[0]!, () => "m1");
    expect(json.face_ids).toEqual([[1, 1], [2, 1], [3, 1], [5, 1], [6, 1], [4, 1]]);
    const { materialIds: _, ...stored } = mesh;
    const back = nodeFromJson(json, new Map([["m1", stored]])) as MeshNode;
    expect(ids(back.mesh)).toEqual(ids(mesh));
    // Runs that do not cover the faces (an older release edited the mesh) are dropped; malformed ones refused.
    expect((nodeFromJson({ ...json, face_ids: [[2, 3]] }, new Map([["m1", stored]])) as MeshNode).mesh.materialIds).toBeUndefined();
    expect(() => nodeFromJson({ ...json, face_ids: [[0, 6]] }, new Map([["m1", stored]]))).toThrow(/material IDs of Box001/);
  });
});

describe("Multi/Sub-Object materials", () => {
  it("show a sub-material per ID, wrapping round, kept with their Multi/Sub-Object in the library and the file", () => {
    const library = new Map([["mat1", material("mat1", "Red")], ["mat2", material("mat2", "Blue")], ["mat3", multi]]);
    expect(materialLooks(multi, library).map((look) => look?.name)).toEqual(["Red", undefined, "Blue"]);
    expect([1, 2, 3, 4, 7].map((id) => lookSlot(id, 3))).toEqual([0, 1, 2, 0, 0]);
    expect(materialFromJson(materialToJson(multi))).toEqual(multi);
    // A sub-material naming its own Multi/Sub-Object reads as none.
    expect(materialFromJson({ ...materialToJson(multi), subs: [{ name: "x", material: "mat3" }] }).subs).toEqual([{ name: "x" }]);
    // Sub-materials no object wears stay while their Multi/Sub-Object is worn, and go with it.
    let scene: Scene = { ...newScene(), nodes: [box()], materials: [material("mat1", "Red"), material("mat2", "Blue")] };
    scene = assignMaterial(scene, ["n1"], multi);
    expect(scene.materials.map((item) => item.id)).toEqual(["mat1", "mat2", "mat3"]);
    expect(removeMaterial(scene, ["n1"]).materials).toEqual([]);
  });

  it("draw each slot's faces as a group of their own, and export a part per sub-material", () => {
    const own = evaluateNode(box()).mesh;
    // IDs 1, 2, 3, 5, 6, 4 fall in slots 0, 1, 2, 1, 2, 0: two quads (12 indices) each.
    expect(shadedGeometry(own, 3).groups.map((group) => [group.start, group.count, group.materialIndex])).toEqual([[0, 12, 0], [12, 12, 1], [24, 12, 2]]);
    expect(shadedGeometry(own).groups).toEqual([{ start: 0, count: 36, materialIndex: 0 }]);
    const scene: Scene = assignMaterial({ ...newScene(), nodes: [box()], materials: [material("mat1", "Red"), material("mat2", "Blue")] }, ["n1"], multi);
    const exported = gatherExport(scene, { generator: "test" });
    expect(exported.meshes.map((part) => [part.name, faceCount(part.mesh), part.material?.name])).toEqual([["Box001", 2, "Red"], ["Box001 2", 2, undefined], ["Box001 3", 2, "Blue"]]);
    expect(exported.nodes.map((node) => node.parent)).toEqual([undefined, 0, 0]);
  });
});
