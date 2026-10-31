/** Modifier stack edits: pure like every other edit, so each is one undo step. */
import type { Matrix4 } from "three";
import { topologyKey, type PolyMesh } from "../geometry/mesh/polymesh";
import { latticeBox, movedLattice } from "../geometry/modifiers/ffd";
import { channelKey, type MorphChannel } from "../geometry/modifiers/morph";
import { FFD_SIDES, MODIFIER_KINDS, MODIFIERS, type ModifierKind } from "../geometry/modifiers/registry";
import { defaults, type ParamValue } from "../geometry/objects/params";
import type { MaterialMap } from "../textures/maps";
import { geometry, updateNode } from "./edits";
import { evaluateNode, stackPoints } from "./evaluate";
import { isShapeNode, MAX_MODIFIERS, nextModifierId, type GeometryNode, type Modifier } from "./nodes";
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

/**
 * An Unwrap UVW's own coordinates, made for the faces of `made` (the mesh it receives), or none again (Reset UVWs).
 * Its pins name corners, so they stay while the new coordinates are for the same faces.
 */
export const setUnwrapUvs = (scene: Scene, id: string, modifierId: string, uvs: Float32Array | undefined, made?: PolyMesh): Scene =>
  updateModifier(scene, id, modifierId, (modifier) => {
    const { uvs: old, uvsTopology: was, pins, ...rest } = modifier;
    if (!uvs) return rest;
    const topology = made ? topologyKey(made) : undefined;
    const same = old !== undefined && old.length === uvs.length && (topology === undefined || was === undefined || was === topology);
    return { ...rest, uvs, ...(topology === undefined ? {} : { uvsTopology: topology }), ...(pins && same ? { pins } : {}) };
  });

/** An Unwrap UVW's pins, as corners of `uvs` (the coordinates shown, which become its own) on the faces of `made`. */
export const setUnwrapPins = (scene: Scene, id: string, modifierId: string, uvs: Float32Array, made: PolyMesh, pins: readonly number[]): Scene =>
  updateModifier(scene, id, modifierId, (modifier) => {
    const { uvs: _, uvsTopology: __, pins: ___, ...rest } = modifier;
    return { ...rest, uvs, uvsTopology: topologyKey(made), ...(pins.length ? { pins: [...new Set(pins)].sort((a, b) => a - b) } : {}) };
  });

/** A Morph's channel set into its slot (replacing the one there), its amount as it was. */
export const setMorphChannel = (scene: Scene, id: string, modifierId: string, channel: MorphChannel): Scene =>
  updateModifier(scene, id, modifierId, (modifier) => ({ ...modifier, channels: [...(modifier.channels ?? []).filter((own) => own.slot !== channel.slot), channel].sort((a, b) => a.slot - b.slot) }));

/** A Morph's channel taken out, its amount back to 0 and its keys gone, so a channel picked into its slot later starts afresh. */
export function removeMorphChannel(scene: Scene, id: string, modifierId: string, slot: number): Scene {
  const key = channelKey(slot);
  return updateNode(scene, id, (node) => {
    const entry = node.modifiers.find((item) => item.id === modifierId);
    if (entry?.type !== "modifier" || !entry.channels?.some((channel) => channel.slot === slot)) return node;
    const { channels: _, ...rest } = entry;
    const left = entry.channels.filter((channel) => channel.slot !== slot);
    const modifiers = node.modifiers.map((item) => (item === entry ? { ...rest, ...(left.length ? { channels: left } : {}), params: { ...entry.params, [key]: 0 } } : item));
    const { animation, ...bare } = node;
    const tracks = animation?.modifiers?.[modifierId];
    if (!animation || !tracks?.[key]) return { ...node, modifiers };
    const { [key]: __, ...kept } = tracks;
    const { [modifierId]: ___, ...others } = animation.modifiers!;
    const { modifiers: ____, ...still } = animation;
    const next = { ...still, ...(Object.keys(kept).length || Object.keys(others).length ? { modifiers: { ...others, ...(Object.keys(kept).length ? { [modifierId]: kept } : {}) } } : {}) };
    return { ...bare, modifiers, ...(Object.keys(next).length ? { animation: next } : {}) } as GeometryNode;
  });
}

/** An FFD's control points `indices` transformed by `matrix` in the object's own space, in the lattice fitted to what reaches it. */
export function moveLatticePoints(scene: Scene, id: string, modifierId: string, indices: readonly number[], matrix: Matrix4): Scene {
  const node = geometry(scene, id);
  if (!node) return scene;
  const box = latticeBox(stackPoints(node, modifierId));
  return updateModifier(scene, id, modifierId, (modifier) => {
    const sides = FFD_SIDES[modifier.kind];
    return sides ? { ...modifier, lattice: movedLattice(box, sides, modifier.lattice, indices, matrix) } : modifier;
  });
}

/** An FFD's control points back where its lattice puts them. */
export const resetLattice = (scene: Scene, id: string, modifierId: string): Scene =>
  updateModifier(scene, id, modifierId, (modifier) => { const { lattice, ...rest } = modifier; return lattice ? rest : modifier; });

/** A Displace's map, or none. */
export const setModifierMap = (scene: Scene, id: string, modifierId: string, map: MaterialMap | undefined): Scene =>
  updateModifier(scene, id, modifierId, (modifier) => { const { map: old, ...rest } = modifier; return old === map ? modifier : map ? { ...rest, map } : rest; });

export const setModifierMapParam = (scene: Scene, id: string, modifierId: string, key: string, value: ParamValue): Scene =>
  updateModifier(scene, id, modifierId, (modifier) =>
    (!modifier.map || modifier.map.params[key] === value ? modifier : { ...modifier, map: { ...modifier.map, params: { ...modifier.map.params, [key]: value } } }));

/** The stack entry that stands for the object itself, below every modifier. */
export const STACK_BASE = "base";

/** The current stack entry: the one chosen while it is still there, else the top of the stack. */
export function currentEntry(node: GeometryNode, chosen: string | undefined): string {
  if (chosen === STACK_BASE || node.modifiers.some((entry) => entry.id === chosen)) return chosen!;
  return node.modifiers.at(-1)?.id ?? STACK_BASE;
}

/** The modifiers that fit just above `current`: none on a particle system, whose particles come after its stack,
 * and shape modifiers only where the stack still carries a shape. */
export function offeredModifiers(node: GeometryNode, current: string): ModifierKind[] {
  if (node.type === "particles") return [];
  const shape = current === STACK_BASE ? isShapeNode(node) : evaluateNode(node).shapes[node.modifiers.findIndex((entry) => entry.id === current)] ?? false;
  return MODIFIER_KINDS.filter((kind) => shape || !MODIFIERS[kind].shapesOnly);
}

/** A new modifier just above `current`, or at the bottom when that is the object itself. */
export const addModifierAbove = (scene: Scene, node: GeometryNode, kind: ModifierKind, current: string) =>
  addModifier(scene, node.id, kind, current === STACK_BASE ? 0 : node.modifiers.findIndex((entry) => entry.id === current) + 1);
