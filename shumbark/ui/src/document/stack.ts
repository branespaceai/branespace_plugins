/** Modifier stack edits: pure like every other edit, so each is one undo step. */
import { MODIFIERS, type ModifierKind } from "../geometry/modifiers/registry";
import { defaults, type ParamValue } from "../geometry/objects/params";
import { updateNode } from "./edits";
import { MAX_MODIFIERS, nextModifierId, type Modifier } from "./nodes";
import type { Scene } from "./scene";

/** Add a modifier at stack position `at` (0 is just above the object; the top by default). */
export function addModifier(scene: Scene, id: string, kind: ModifierKind, at?: number): { scene: Scene; modifierId: string | undefined } {
  let modifierId: string | undefined;
  const next = updateNode(scene, id, (node) => {
    if (node.modifiers.length >= MAX_MODIFIERS) return node;
    modifierId = nextModifierId(node.modifiers);
    const modifier: Modifier = { type: "modifier", id: modifierId, kind, enabled: true, params: defaults(MODIFIERS[kind].params), extraParams: {}, extra: {} };
    const modifiers = [...node.modifiers];
    modifiers.splice(Math.min(modifiers.length, Math.max(0, at ?? modifiers.length)), 0, modifier);
    return { ...node, modifiers };
  });
  return { scene: next, modifierId };
}

export function removeModifier(scene: Scene, id: string, modifierId: string): Scene {
  return updateNode(scene, id, (node) =>
    node.modifiers.some((entry) => entry.id === modifierId) ? { ...node, modifiers: node.modifiers.filter((entry) => entry.id !== modifierId) } : node);
}

/** Move a modifier up the stack (+1, applied later) or down it (-1). */
export function moveModifier(scene: Scene, id: string, modifierId: string, offset: 1 | -1): Scene {
  return updateNode(scene, id, (node) => {
    const index = node.modifiers.findIndex((entry) => entry.id === modifierId);
    const target = index + offset;
    if (index < 0 || target < 0 || target >= node.modifiers.length) return node;
    const modifiers = [...node.modifiers];
    [modifiers[index], modifiers[target]] = [modifiers[target]!, modifiers[index]!];
    return { ...node, modifiers };
  });
}

/** Change one known modifier; modifiers from a newer release are never edited. */
export function updateModifier(scene: Scene, id: string, modifierId: string, update: (modifier: Modifier) => Modifier): Scene {
  return updateNode(scene, id, (node) => {
    let changed = false;
    const modifiers = node.modifiers.map((entry) => {
      if (entry.id !== modifierId || entry.type !== "modifier") return entry;
      const next = update(entry);
      if (next !== entry) changed = true;
      return next;
    });
    return changed ? { ...node, modifiers } : node;
  });
}

export const setModifierParam = (scene: Scene, id: string, modifierId: string, key: string, value: ParamValue): Scene =>
  updateModifier(scene, id, modifierId, (modifier) => (modifier.params[key] === value ? modifier : { ...modifier, params: { ...modifier.params, [key]: value } }));

export const setModifierEnabled = (scene: Scene, id: string, modifierId: string, enabled: boolean): Scene =>
  updateModifier(scene, id, modifierId, (modifier) => (modifier.enabled === enabled ? modifier : { ...modifier, enabled }));

/** An Unwrap UVW's coordinates set, or cleared (Reset UVWs) so it passes on what it receives. */
export const setUnwrapUvs = (scene: Scene, id: string, modifierId: string, uvs: Float32Array | undefined): Scene =>
  updateModifier(scene, id, modifierId, (modifier) => {
    if (uvs) return { ...modifier, uvs };
    const { uvs: _, ...rest } = modifier;
    return rest;
  });
