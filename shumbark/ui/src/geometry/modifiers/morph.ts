/**
 * Morph: the mesh blended towards other shapes of it, one per channel. A channel keeps how far its target moves
 * each vertex at 100% (the target's vertices less the mesh's, each in its object's own space, when it was picked),
 * so the target may go once picked. How much of each channel applies is the modifier's Channel parameter of that
 * number, in percent, keyed like any other; channels add up. A channel made for a mesh with other vertices is left
 * out, with a note.
 */
import type { PolyMesh } from "../mesh/polymesh";
import { amount, num, type ParamSpec, type ParamValues } from "../objects/params";

/** How many channels a Morph has. */
export const MORPH_CHANNELS = 100;

export interface MorphChannel {
  /** 1 to MORPH_CHANNELS: the parameter channel_<slot> holds how much of it applies, in percent. */
  readonly slot: number;
  readonly name: string;
  /** How far the target moves each vertex at 100%: x, y and z of each. */
  readonly deltas: Float32Array;
}

export const channelKey = (slot: number) => `channel_${slot}`;
export const MORPH_PARAMS: readonly ParamSpec[] = Array.from({ length: MORPH_CHANNELS }, (_, at) => amount(channelKey(at + 1), `Channel ${at + 1}`, 0, -100, 200));

/** The channel parameters, those in use named after their targets. */
export function morphSpecs(channels: readonly MorphChannel[] | undefined): readonly ParamSpec[] {
  if (!channels?.length) return MORPH_PARAMS;
  const names = new Map(channels.map((channel) => [channel.slot, channel.name]));
  return MORPH_PARAMS.map((spec, at) => (names.has(at + 1) ? { ...spec, label: `${at + 1}: ${names.get(at + 1)}` } : spec));
}

/** The first channel number no channel holds; undefined when every one is taken. */
export function freeSlot(channels: readonly MorphChannel[] | undefined): number | undefined {
  const taken = new Set(channels?.map((channel) => channel.slot));
  for (let slot = 1; slot <= MORPH_CHANNELS; slot += 1) if (!taken.has(slot)) return slot;
  return undefined;
}

/** The mesh with each channel's moves added at its amount; the same mesh when none applies. */
export function morphMesh(mesh: PolyMesh, channels: readonly MorphChannel[] | undefined, params: ParamValues): { mesh: PolyMesh; note?: string } {
  if (!channels?.length) return { mesh };
  const count = mesh.positions.length;
  const left: string[] = [];
  let positions: Float32Array | undefined;
  for (const channel of channels) {
    if (channel.deltas.length !== count) {
      left.push(`${channel.slot} (${channel.name})`);
      continue;
    }
    const share = num(params, channelKey(channel.slot)) / 100;
    if (share === 0) continue;
    positions ??= mesh.positions.slice();
    for (let at = 0; at < count; at += 1) positions[at] = positions[at]! + share * channel.deltas[at]!;
  }
  const out = positions ? { ...mesh, positions } : mesh;
  if (left.length === 0) return { mesh: out };
  const many = left.length > 1;
  return { mesh: out, note: `Channel${many ? "s" : ""} ${left.join(", ")} ${many ? "were" : "was"} made for a mesh with ${many ? "other" : "another"} vertex count, so ${many ? "they are" : "it is"} left out.` };
}
