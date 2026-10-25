/** Home-grid line geometry for the three principal planes. */
import type { GridSettings } from "../document/scene";
import type { ViewType } from "./views";

export type GridPlane = "xy" | "xz" | "yz";
export const GRID_PLANES: readonly GridPlane[] = ["xy", "xz", "yz"];
/** Minor lines closer than this on screen are hidden, as a dense grid only adds noise. */
export const MIN_MINOR_SPACING_PX = 6;
const MAX_LINES_PER_SIDE = 500;

export function gridPlaneFor(type: ViewType): GridPlane {
  if (type === "front" || type === "back") return "xz";
  if (type === "left" || type === "right") return "yz";
  return "xy";
}

export interface GridLines {
  /** Line-segment endpoints as (x, y, z) triples. */
  readonly minor: Float32Array;
  readonly major: Float32Array;
  readonly axes: Float32Array;
  /** Half the side length of the grid square, in scene units. */
  readonly extent: number;
}

/** Lines every `spacing`, every `majorEvery`-th one major, the two centre lines as axes. */
export function gridLines(grid: GridSettings, plane: GridPlane): GridLines {
  const perSide = Math.min(MAX_LINES_PER_SIDE, Math.max(50, grid.majorEvery * 5));
  const extent = perSide * grid.spacing;
  const minor: number[] = [];
  const major: number[] = [];
  const axes: number[] = [];
  const point = (u: number, v: number): [number, number, number] =>
    plane === "xy" ? [u, v, 0] : plane === "xz" ? [u, 0, v] : [0, u, v];
  for (let index = -perSide; index <= perSide; index += 1) {
    const offset = index * grid.spacing;
    const target = index === 0 ? axes : index % grid.majorEvery === 0 ? major : minor;
    target.push(...point(offset, -extent), ...point(offset, extent));
    target.push(...point(-extent, offset), ...point(extent, offset));
  }
  return { minor: new Float32Array(minor), major: new Float32Array(major), axes: new Float32Array(axes), extent };
}
