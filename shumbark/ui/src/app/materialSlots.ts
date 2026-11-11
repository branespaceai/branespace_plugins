/**
 * The Material Editor's sample slots. A slot holds a material that is either in the scene (worn by objects,
 * so editing it is an undo step and changes them at once) or only in the slot, as a draft that nothing wears
 * yet. A slot whose material leaves the scene keeps it as a draft. Slots belong to this window and are not saved.
 */
import { createEffect, createSignal, untrack } from "solid-js";
import { assignMaterial, geometry, removeMaterial, setMaterialName, setMaterialParam, updateMaterial } from "../document/edits";
import { DEFAULT_SUB_COUNT, MATERIAL_PARAMS, nextMaterialId, nextMaterialName, withMap, withMapParam, withSub, withSubCount, type Material } from "../document/materials";
import { isGeometry, validName } from "../document/nodes";
import { presetMaterial, type MaterialPreset } from "../document/presets";
import type { Scene } from "../document/scene";
import type { DocumentSession } from "./session";
import { defaults, type ParamValue } from "../geometry/objects/params";
import { ImageError, readImage } from "../textures/images";
import { MAP_LABELS, newMap, SLOT_LABELS, type MapSlot, type MapType } from "../textures/maps";

const PICTURE_PROMPTS = { prompt: "Choose a picture in the Branespace dialog…", cancelled: "Choosing a picture cancelled." } as const;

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
  /** Changes a slot's material: a scene material through one undoable edit, a draft in place. */
  const update = (index: number, label: string, change: (material: Material) => Material) => {
    const slot = slots()[index]!;
    if (slot.inScene) session.apply(label, (scene) => updateMaterial(scene, slot.material.id, change));
    else replace(index, { material: change(slot.material), inScene: false });
  };
  const freshName = () => nextMaterialName([...session.scene().materials, ...slots().map((slot) => slot.material)].map((material) => material.name));
  /** An id for a material joining the scene that nothing there or in the slots uses, their sub-materials' included:
   * a Multi/Sub-Object then never comes to name itself, nor a draft's sub-material a stranger. */
  const freshId = () => nextMaterialId([...session.scene().materials, ...slots().map((slot) => slot.material)]
    .flatMap((material) => [{ id: material.id }, ...(material.subs ?? []).flatMap((sub) => (sub.material ? [{ id: sub.material }] : []))]));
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
    /** The parameter controls of a channel's map, as `change` and `remember` are for the material's own. */
    mapChange: (channel: MapSlot) => {
      const slot = current();
      return slot.inScene ? (scene: Scene, key: string, value: ParamValue) => updateMaterial(scene, slot.material.id, (material) => withMapParam(material, channel, key, value)) : undefined;
    },
    mapRemember: (channel: MapSlot) => (key: string, value: ParamValue) => {
      const slot = current();
      if (!slot.inScene) replace(active(), { material: withMapParam(slot.material, channel, key, value), inScene: false });
    },
    /** Puts a new map of `type` in a channel, or empties it. */
    setMap: (channel: MapSlot, type: MapType | undefined) => {
      const map = current().material.maps?.[channel];
      if (map?.type === type) return;
      update(active(), type ? `${SLOT_LABELS[channel]} Map: ${MAP_LABELS[type]}` : `Clear ${SLOT_LABELS[channel]} Map`,
        (material) => withMap(material, channel, type ? newMap(type) : undefined));
    },
    /** Asks for a picture for a channel's bitmap; it goes to the slot it was chosen for. */
    chooseImage: async (channel: MapSlot) => {
      const index = active();
      const file = await session.chooseFile(PICTURE_PROMPTS);
      if (!file) return;
      let image;
      try {
        image = await readImage(file.name, file.blob);
      } catch (error) {
        return notify(`Could not use ${file.name}. ${error instanceof ImageError ? error.message : "The picture could not be read."}`);
      }
      if (slots()[index]!.material.maps?.[channel]?.type !== "bitmap") return notify(`The ${SLOT_LABELS[channel]} channel no longer holds a bitmap.`);
      update(index, `Choose ${image.name}`, (material) => {
        const map = material.maps?.[channel];
        return map?.type === "bitmap" ? withMap(material, channel, { ...map, image }) : material;
      });
      notify(`The ${SLOT_LABELS[channel]} bitmap shows ${image.name}.`);
    },
    rename: (name: string): boolean => {
      const slot = current();
      const trimmed = name.trim();
      if (!validName(trimmed) || trimmed === slot.material.name) return false;
      if (slot.inScene) session.apply(`Rename ${slot.material.name}`, (scene) => setMaterialName(scene, slot.material.id, trimmed));
      else replace(active(), { material: { ...slot.material, name: trimmed }, inScene: false });
      return true;
    },
    /**
     * Puts the slot's material on the selected objects. A draft joins the scene under a new id, a Multi/Sub-Object
     * bringing the sub-materials it names that only the slots still hold; one gone from both shows as none.
     */
    assign: () => {
      const ids = selectedGeometry();
      if (ids.length === 0) return notify("Select one or more objects to assign the material to.");
      const slot = current();
      const library = new Set(session.scene().materials.map((item) => item.id));
      const brought = new Map<string, Material>();
      if (!slot.inScene) for (const sub of slot.material.subs ?? []) {
        if (!sub.material || library.has(sub.material) || brought.has(sub.material)) continue;
        const held = slots().find((item) => item.material.id === sub.material && !item.material.subs)?.material;
        if (held) brought.set(held.id, held);
      }
      const material = slot.inScene ? slot.material : {
        ...slot.material, id: freshId(),
        ...(slot.material.subs ? { subs: slot.material.subs.map((sub) => (sub.material && !library.has(sub.material) && !brought.has(sub.material) ? { name: sub.name } : sub)) } : {}),
      };
      const what = ids.length === 1 ? geometry(session.scene(), ids[0])!.name : `${ids.length} Objects`;
      session.apply(`Assign ${material.name} to ${what}`, (scene) => assignMaterial({ ...scene, materials: [...scene.materials, ...brought.values()] }, ids, material));
      if (session.scene().materials.some((item) => item.id === material.id)) replace(active(), { material, inScene: true });
      // The slots holding the sub-materials it brought show the scene's again.
      slots().forEach((item, index) => { if (!item.inScene && brought.has(item.material.id) && session.scene().materials.some((known) => known.id === item.material.id)) replace(index, { material: item.material, inScene: true }); });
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
    /**
     * Fills the slot's material with a preset, as one step: the preset's values over the defaults and its maps in
     * place of the material's. A material still named "Material #n" takes the preset's name; one named otherwise keeps its own.
     */
    applyPreset: (preset: MaterialPreset) => {
      update(active(), `Material Preset: ${preset.name}`, (material) => {
        const filled = presetMaterial(preset, material.id, /^Material #\d+$/.test(material.name) ? preset.name : material.name);
        return { ...filled, extraParams: material.extraParams, extra: material.extra };
      });
    },
    /** A fresh default material in the slot; a scene material it showed stays on its objects. */
    reset: () => replace(active(), draft(freshName())),
    /** The slot's scene material as a draft of its own, so editing it no longer changes the scene. */
    copy: () => {
      const slot = current();
      if (slot.inScene) replace(active(), { material: slot.material, inScene: false });
    },
    /** Makes the slot's material a Multi/Sub-Object (with `count` sub-materials), or a Standard one again. */
    setSubCount: (count: number | undefined) => {
      const material = current().material;
      if (count === undefined ? !material.subs : material.subs?.length === count) return;
      update(active(), count === undefined ? `${material.name}: Standard` : material.subs ? `${material.name}: Set Number ${count}` : `${material.name}: Multi/Sub-Object`,
        (item) => withSubCount(item, count ?? (item.subs ? undefined : DEFAULT_SUB_COUNT)));
    },
    /**
     * Sub-material `index` of the slot's Multi/Sub-Object: none, a scene material, or another slot's material,
     * which joins the scene to be named (a draft gets a new id, its slot then showing the scene's).
     */
    setSub: (index: number, choice: { readonly scene: string } | { readonly slot: number } | undefined) => {
      const target = current();
      let id: string | undefined, added: Material | undefined, from: number | undefined;
      if (choice && "scene" in choice) id = choice.scene;
      else if (choice) {
        const slot = slots()[choice.slot];
        if (!slot || slot.material.subs || choice.slot === active()) return;
        if (slot.inScene) id = slot.material.id;
        else { added = { ...slot.material, id: freshId() }; id = added.id; from = choice.slot; }
      }
      const label = `${target.material.name}: ID ${index + 1} ${id ? "Material" : "None"}`;
      const library = (scene: Scene) => (added ? { ...scene, materials: [...scene.materials, added] } : scene);
      if (target.inScene) session.apply(label, (scene) => updateMaterial(library(scene), target.material.id, (material) => withSub(material, index, id)));
      else {
        if (added) session.apply(`Add ${added.name} to the Scene`, library);
        replace(active(), { material: withSub(target.material, index, id), inScene: false });
      }
      if (added && from !== undefined) replace(from, { material: added, inScene: true });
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
