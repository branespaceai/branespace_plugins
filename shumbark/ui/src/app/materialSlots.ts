/**
 * The Material Editor's sample slots. A slot holds a material that is either in the scene (worn by objects,
 * so editing it is an undo step and changes them at once) or only in the slot, as a draft that nothing wears
 * yet. A slot whose material leaves the scene keeps it as a draft. Slots belong to this window and are not saved.
 */
import { createEffect, createSignal, untrack } from "solid-js";
import { assignMaterial, geometry, removeMaterial, setMaterialName, setMaterialParam } from "../document/edits";
import { MATERIAL_PARAMS, nextMaterialId, nextMaterialName, type Material } from "../document/materials";
import { isGeometry, validName } from "../document/nodes";
import type { DocumentSession } from "../document/session";
import { defaults, type ParamValue } from "../geometry/objects/params";

export const SLOT_COUNT = 6;

export interface MaterialSlot {
  readonly material: Material;
  /** Whether the material is the scene's, by its id. */
  readonly inScene: boolean;
}

const draft = (name: string): MaterialSlot => ({ material: { id: "draft", name, params: defaults(MATERIAL_PARAMS), extraParams: {}, extra: {} }, inScene: false });

export function createMaterialSlots(session: DocumentSession, notify: (text: string) => void) {
  const [slots, setSlots] = createSignal<readonly MaterialSlot[]>(Array.from({ length: SLOT_COUNT }, (_, index) => draft(`Material #${index + 1}`)));
  const [active, setActive] = createSignal(0);

  // Scene slots follow the library, through undo too; one whose material is gone keeps it as a draft.
  createEffect(() => {
    const library = new Map(session.scene().materials.map((material) => [material.id, material]));
    const current = untrack(slots);
    let changed = false;
    const next = current.map((slot) => {
      if (!slot.inScene) return slot;
      const found = library.get(slot.material.id);
      if (found === slot.material) return slot;
      changed = true;
      return found ? { material: found, inScene: true } : { material: slot.material, inScene: false };
    });
    if (changed) setSlots(next);
  });

  const replace = (index: number, slot: MaterialSlot) => setSlots((list) => list.map((item, at) => (at === index ? slot : item)));
  const current = () => slots()[active()]!;
  const freshName = () => nextMaterialName([...session.scene().materials, ...slots().map((slot) => slot.material)].map((material) => material.name));
  const selectedGeometry = () => session.selection().filter((id) => geometry(session.scene(), id) !== undefined);

  return {
    slots, active, current,
    choose: (index: number) => { if (index >= 0 && index < SLOT_COUNT) setActive(index); },
    /** For the parameter controls: a scene material changes through undoable edits, a draft in place. */
    change: () => {
      const slot = current();
      return slot.inScene ? (scene: Parameters<typeof setMaterialParam>[0], key: string, value: ParamValue) => setMaterialParam(scene, slot.material.id, key, value) : undefined;
    },
    remember: (key: string, value: ParamValue) => {
      const slot = current();
      if (!slot.inScene) replace(active(), { material: { ...slot.material, params: { ...slot.material.params, [key]: value } }, inScene: false });
    },
    rename: (name: string): boolean => {
      const slot = current();
      const trimmed = name.trim();
      if (!validName(trimmed) || trimmed === slot.material.name) return false;
      if (slot.inScene) session.apply(`Rename ${slot.material.name}`, (scene) => setMaterialName(scene, slot.material.id, trimmed));
      else replace(active(), { material: { ...slot.material, name: trimmed }, inScene: false });
      return true;
    },
    /** Puts the slot's material on the selected objects; a draft joins the scene under a new id. */
    assign: () => {
      const ids = selectedGeometry();
      if (ids.length === 0) return notify("Select one or more objects to assign the material to.");
      const slot = current();
      const material = slot.inScene ? slot.material : { ...slot.material, id: nextMaterialId(session.scene().materials) };
      const what = ids.length === 1 ? geometry(session.scene(), ids[0])!.name : `${ids.length} Objects`;
      session.apply(`Assign ${material.name} to ${what}`, (scene) => assignMaterial(scene, ids, material));
      if (session.scene().materials.some((item) => item.id === material.id)) replace(active(), { material, inScene: true });
    },
    /** Takes the material of the one selected object into the slot. */
    pick: () => {
      const ids = session.selection();
      const node = ids.length === 1 ? session.scene().nodes.find((item) => item.id === ids[0]) : undefined;
      if (!node || !isGeometry(node)) return notify("Select one object to get its material.");
      const material = session.scene().materials.find((item) => item.id === node.material);
      if (!material) return notify(`${node.name} has no material.`);
      replace(active(), { material, inScene: true });
    },
    /** A fresh default material in the slot; a scene material it showed stays on its objects. */
    reset: () => replace(active(), draft(freshName())),
    /** The slot's scene material as a draft of its own, so editing it no longer changes the scene. */
    copy: () => {
      const slot = current();
      if (slot.inScene) replace(active(), { material: slot.material, inScene: false });
    },
    /** Takes the materials off the selected objects. */
    removeFromSelection: () => {
      const ids = selectedGeometry();
      if (ids.length === 0) return notify("Select the objects to take the material off.");
      session.apply("Remove Material", (scene) => removeMaterial(scene, ids));
    },
  };
}

export type MaterialSlots = ReturnType<typeof createMaterialSlots>;
