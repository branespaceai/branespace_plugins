import { Button } from "@brane-uikit";
import { createEffect, createMemo, createSignal, For, on, onCleanup, onMount, Show, untrack } from "solid-js";
import type { DocumentSession, Gesture } from "../app/session";
import { evaluateNode, stackInput } from "../document/evaluate";
import { isGeometry, type GeometryNode, type Modifier } from "../document/nodes";
import { setUnwrapPins, setUnwrapUvs } from "../document/stack";
import { faceCount, type PolyMesh } from "../geometry/mesh/polymesh";
import { num } from "../geometry/objects/params";
import { MAX_RELAX_ITERATIONS, relaxVertices } from "../geometry/uv/relax";
import { breakEdges, stitchEdges, weldVertices } from "../geometry/uv/sewing";
import { faceStretch, stretchColor } from "../geometry/uv/stretch";
import { unfoldIslands } from "../geometry/uv/unfold";
import {
  convertSelection, cornersOf, edgeAt, edgesIn, isOpen, islandFaces, movingCorners, uvTopology, vertexAt, vertexPoint, verticesIn, verticesOf, type UvLevel, type UvTopology,
} from "../geometry/uv/topology";
import { aboutBox, cornersBox, faceAt, faceCorners, facesIn, fitsFaces, flattenMapping, planarMap, transformCorners, type UvBox } from "../geometry/uv/unwrap";
import { Spinner } from "../panel/Spinner";
import { pngOf } from "../render/render";
import { decodeImage } from "../textures/images";
import { bakeMap } from "../textures/procedural";
import { FloatingWindow } from "./FloatingWindow";
import { Choices, NumberField, ToolDialog } from "./ToolDialogs";
import { Tip } from "../chrome/Tip";

/** CSS pixels a side of the UV view as it opens and at the least (it grows with its window), and how near the pointer picks a vertex or an edge. */
const VIEW = 400;
const MIN_VIEW = 160;
const REACH = 6;
const LEVELS: readonly (readonly [UvLevel, string])[] = [["vertex", "Vertex"], ["edge", "Edge"], ["face", "Face"]];
const COLORS = { edge: "rgba(255, 255, 255, 0.75)", seam: "#5fd27a", chosen: "#ff5a3c", fill: "rgba(230, 60, 40, 0.35)", square: "#7fb2ff", pin: "#ffd23c" } as const;
/** The largest side of a template, about what a browser's canvas reliably holds. */
export const MAX_TEMPLATE = 8192;

/** Save Template's picture: its size in pixels, how its faces are filled, its lines' colour and its background. */
export interface TemplateSettings {
  readonly width: number; readonly height: number;
  readonly fill: "none" | "solid" | "stretch"; readonly lines: "white" | "black"; readonly background: "transparent" | "black" | "white";
}
type Place = (u: number, v: number) => [number, number];
type Context = Pick<CanvasRenderingContext2D, "clearRect" | "fillRect" | "beginPath" | "moveTo" | "lineTo" | "closePath" | "fill" | "stroke" | "fillStyle" | "strokeStyle" | "lineWidth">;

/** A face's outline as the current path, its corners placed by `place`. */
function facePath(context: Context, mesh: PolyMesh, coords: Float32Array, face: number, place: Place): void {
  context.beginPath();
  for (let corner = mesh.faceStarts[face]!; corner < mesh.faceStarts[face + 1]!; corner += 1) {
    const [x, y] = place(coords[corner * 2]!, coords[corner * 2 + 1]!);
    if (corner === mesh.faceStarts[face]) context.moveTo(x, y); else context.lineTo(x, y);
  }
  context.closePath();
}

/** Every UV edge once, as the ends of line segments: seams (open edges), the rest, and those `chosen` picks out. */
function edgeLines(shape: UvTopology, coords: Float32Array, place: Place, chosen?: (edge: UvTopology["edges"][number]) => boolean): Record<"edge" | "seam" | "chosen", number[]> {
  const lines: Record<"edge" | "seam" | "chosen", number[]> = { edge: [], seam: [], chosen: [] };
  for (const edge of shape.edges) lines[chosen?.(edge) ? "chosen" : isOpen(edge) ? "seam" : "edge"].push(...place(...vertexPoint(shape, coords, edge.a)), ...place(...vertexPoint(shape, coords, edge.b)));
  return lines;
}

function strokeLines(context: Context, line: readonly number[], style: string, width: number): void {
  context.strokeStyle = style;
  context.lineWidth = width;
  context.beginPath();
  for (let at = 0; at < line.length; at += 4) { context.moveTo(line[at]!, line[at + 1]!); context.lineTo(line[at + 2]!, line[at + 3]!); }
  context.stroke();
}

/**
 * The template: the 0-1 square of the coordinates as a picture `width` by `height`, v up as a texture lies on
 * them, every edge drawn in the lines' colour and the seams twice as thick, the faces filled as asked.
 */
export function drawTemplate(context: Context, mesh: PolyMesh, coords: Float32Array, settings: TemplateSettings): void {
  const { width, height } = settings;
  const place: Place = (u, v) => [u * width, (1 - v) * height];
  if (settings.background === "transparent") context.clearRect(0, 0, width, height);
  else {
    context.fillStyle = settings.background === "black" ? "#000000" : "#ffffff";
    context.fillRect(0, 0, width, height);
  }
  if (settings.fill !== "none") {
    const stretched = settings.fill === "stretch" ? faceStretch(mesh, coords) : undefined;
    for (let face = 0; face < faceCount(mesh); face += 1) {
      context.fillStyle = stretched ? stretchColor(stretched[face]!, 0.85) : "rgba(128, 128, 128, 0.6)";
      facePath(context, mesh, coords, face, place);
      context.fill();
    }
  }
  const lines = edgeLines(uvTopology(mesh, coords), coords, place), color = settings.lines === "white" ? "#ffffff" : "#000000";
  strokeLines(context, lines.edge, color, 1);
  strokeLines(context, lines.seam, color, 2);
}

/** The template's file name: the scene's, the object's and _uvw. */
export const templateFileName = (base: string, object: string) => `${base}_${object.replace(/[\\/:*?"<>|\u0000-\u001f]/g, "").trim() || "object"}_uvw.png`;

const FILLS = [["none", "None"], ["solid", "Solid"], ["stretch", "Stretch"]] as const;
const LINES = [["white", "White"], ["black", "Black"]] as const;
const BACKGROUNDS = [["transparent", "Transparent"], ["black", "Black"], ["white", "White"]] as const;

/** Save Template's choices; Save asks where the picture goes. */
function TemplateDialog(props: { initial: TemplateSettings; onSave(settings: TemplateSettings): void; onClose(): void }) {
  const [settings, setSettings] = createSignal(props.initial);
  const change = (next: Partial<TemplateSettings>) => setSettings({ ...settings(), ...next });
  return <ToolDialog title="Save UVW Template" ok="Save…" onApply={() => props.onSave(settings())} onClose={props.onClose}>
    <NumberField label="Width (pixels)" value={props.initial.width} min={16} max={MAX_TEMPLATE} whole onValue={(width) => change({ width })} />
    <NumberField label="Height (pixels)" value={props.initial.height} min={16} max={MAX_TEMPLATE} whole onValue={(height) => change({ height })} />
    <Choices label="Fill faces" options={FILLS} value={settings().fill} onChange={(fill) => change({ fill })} />
    <Choices label="Lines" options={LINES} value={settings().lines} onChange={(lines) => change({ lines })} />
    <Choices label="Background" options={BACKGROUNDS} value={settings().background} onChange={(background) => change({ background })} />
  </ToolDialog>;
}

/**
 * Edit UVWs: an Unwrap UVW's coordinates drawn over the object's Diffuse Color map (a grey checker without one),
 * the 0-1 square outlined and the seams (open edges) in green. Select vertices, edges or faces: click one (Shift
 * adds, Ctrl or Cmd takes away), or drag across empty space to select by area; drag what is selected to move it.
 * Vertices and edges carry every face that shares them; moved faces come away from the rest. The wheel zooms and a
 * middle or Alt drag pans. Break Selected cuts seams along shared edges and Unfold lays islands flat, keeping
 * their angles, so a closed surface opens along the cuts; pinned vertices (yellow) stay where they are when Unfold
 * or Relax runs. Each tool is one undo step. Checker shows the object checkered in the viewports meanwhile, Stretch
 * colours the faces by how far the mapping stretches them, and Save Template saves the 0-1 square as a picture to
 * paint a texture over.
 */
export function UnwrapEditor(props: {
  session: DocumentSession; nodeId: string; modifierId: string; checker: boolean; onChecker(on: boolean): void; onClose(): void;
}) {
  const { session } = props;
  const node = createMemo(() => {
    const found = session.scene().nodes.find((item) => item.id === props.nodeId);
    return found && isGeometry(found) ? found : undefined;
  });
  const modifier = createMemo(() => node()?.modifiers.find((entry): entry is Modifier => entry.id === props.modifierId && entry.type === "modifier" && entry.kind === "unwrap"));
  const input = createMemo(() => { const own = node(); return own && modifier() ? stackInput(own, props.modifierId) : undefined; });
  /** The coordinates shown: the modifier's own where they fit, else what it receives. */
  const uvs = createMemo(() => {
    const mesh = input(), own = modifier()?.uvs;
    if (!mesh) return undefined;
    return own && fitsFaces(mesh, own, modifier()?.uvsTopology) ? own : mesh.uvs ?? new Float32Array(mesh.faceVertices.length * 2);
  });
  /** The sub-objects while a drag moves some: they stay the same however the coordinates change meanwhile. */
  const [held, setHeld] = createSignal<UvTopology>();
  const topology = createMemo(() => { const kept = held(); if (kept) return kept; const mesh = input(), coords = uvs(); return mesh && coords ? uvTopology(mesh, coords) : undefined; });
  const [level, setLevel] = createSignal<UvLevel>("face");
  /** Faces, or corners for vertices, or corner edges for edges (see UvLevel). */
  const [selected, setSelected] = createSignal<ReadonlySet<number>>(new Set());
  const [message, setMessage] = createSignal<string>();
  const [angle, setAngle] = createSignal(66);
  const [spacing, setSpacing] = createSignal(0.02);
  const [relax, setRelax] = createSignal({ iterations: 100, amount: 0.5, keepBoundary: false });
  const [view, setView] = createSignal({ u: 0.5, v: 0.5, scale: VIEW / 1.25 });
  const [box, setBox] = createSignal<UvBox>();
  const [stretch, setStretch] = createSignal(false);
  const [template, setTemplate] = createSignal<TemplateSettings>({ width: 1024, height: 1024, fill: "none", lines: "white", background: "transparent" });
  const [templateOpen, setTemplateOpen] = createSignal(false);
  /** The pinned corners, while the coordinates shown are the modifier's own. */
  const pins = createMemo(() => { const own = modifier(); return new Set<number>(own?.pins && own.uvs === uvs() ? own.pins : []); });
  const stretches = createMemo(() => { const mesh = input(), coords = uvs(); return stretch() && mesh && coords ? faceStretch(mesh, coords) : undefined; });
  // A new mesh below (other faces) drops the selection, whose faces or corners may no longer exist.
  createEffect(() => {
    const mesh = input();
    const limit = level() === "face" ? (mesh ? faceCount(mesh) : 0) : (mesh?.faceVertices.length ?? 0);
    if ([...untrack(selected)].some((item) => item >= limit)) setSelected(new Set<number>());
  });
  const chooseLevel = (next: UvLevel) => {
    const mesh = input(), shape = topology();
    if (mesh && shape) setSelected(convertSelection(mesh, shape, level(), next, selected()));
    setLevel(next);
    setMessage(undefined);
  };
  onCleanup(() => props.onChecker(false));

  let canvas!: HTMLCanvasElement;
  let viewer!: HTMLDivElement;
  const pixels = Math.min(2, window.devicePixelRatio || 1);
  /** The view's side: its column's width, and once the window is resized the height it has too. */
  const [side, setSide] = createSignal(VIEW);
  const measure = () => {
    if (!viewer) return;
    const sized = viewer.closest(".sb-floating")?.hasAttribute("data-sized") ?? false;
    const legend = viewer.querySelector(".sb-stretch-legend")?.getBoundingClientRect().height ?? 0;
    // Less the view's border, a pixel each side.
    const width = viewer.clientWidth ? viewer.clientWidth - 2 : VIEW, height = sized ? viewer.clientHeight - legend - (legend ? 4 : 0) - 2 : Infinity;
    const next = Math.max(MIN_VIEW, Math.floor(Math.min(width, height)));
    const previous = untrack(side);
    if (next === previous) return;
    // The mapping keeps its place and its share of the view.
    setView((current) => ({ ...current, scale: (current.scale * next) / previous }));
    setSide(next);
  };
  onMount(() => {
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(viewer);
    onCleanup(() => observer.disconnect());
  });
  createEffect(on(stretch, () => queueMicrotask(measure), { defer: true }));
  const toScreen = (u: number, v: number): [number, number] => { const { u: cu, v: cv, scale } = view(), half = side() / 2; return [half + (u - cu) * scale, half - (v - cv) * scale]; };
  const toUv = (x: number, y: number): [number, number] => { const { u: cu, v: cv, scale } = view(), half = side() / 2; return [cu + (x - half) / scale, cv - (y - half) / scale]; };

  // The background: the material's Diffuse Color map as one tile, repeated as its tiling repeats it. The map is
  // decoded once (a memo of the map itself, which other edits leave alone), the picture it replaces closed.
  const diffuse = createMemo(() => {
    const own = node();
    return (own?.material === undefined ? undefined : session.scene().materials.find((item) => item.id === own.material))?.maps?.diffuse;
  });
  const [tile, setTile] = createSignal<{ image: CanvasImageSource; uTile: number; vTile: number }>();
  const close = (image: CanvasImageSource | undefined) => { if (image && "close" in image && typeof image.close === "function") image.close(); };
  const show = (next: ReturnType<typeof tile>) => setTile((previous) => { if (previous?.image !== next?.image) close(previous?.image); return next; });
  createEffect(() => {
    const map = diffuse();
    let live = true;
    onCleanup(() => { live = false; });
    if (!map) return show(undefined);
    const uTile = num(map.params, "u_tile") || 1, vTile = num(map.params, "v_tile") || 1;
    if (map.type === "bitmap") {
      if (!map.image) return show(undefined);
      void decodeImage(map.image).then((image) => { if (live) show({ image, uTile, vTile }); else close(image); }, () => { if (live) show(undefined); });
      return;
    }
    const size = 256, baked = document.createElement("canvas");
    baked.width = baked.height = size;
    baked.getContext("2d")?.putImageData(new ImageData(new Uint8ClampedArray(bakeMap(map, { size })), size, size), 0, 0);
    show({ image: baked, uTile, vTile });
  });
  onCleanup(() => close(untrack(tile)?.image));

  /** Whether a UV vertex or edge is selected: any of its corners, or corner edges, is. */
  const has = (items: readonly number[]) => items.some((item) => selected().has(item));
  const draw = () => {
    const context = canvas?.getContext("2d");
    const mesh = input(), coords = uvs(), shape = topology();
    if (!context || !mesh || !coords || !shape) return;
    const size = side();
    if (canvas.width !== size * pixels) canvas.width = canvas.height = size * pixels;
    context.setTransform(pixels, 0, 0, pixels, 0, 0);
    context.fillStyle = "#2b2b2b";
    context.fillRect(0, 0, size, size);
    const background = tile();
    const [left, top] = toScreen(0, 1), [right, bottom] = toScreen(1, 0);
    if (background) {
      // Tiles of the map across the whole view, v up as the renderer reads it.
      const width = (right - left) / background.uTile, height = (bottom - top) / background.vTile;
      context.globalAlpha = 0.85;
      const first = Math.floor(-left / width) - 1, firstRow = Math.floor(-top / height) - 1;
      for (let column = first; column * width + left < size; column += 1) {
        for (let row = firstRow; row * height + top < size; row += 1) {
          // Row 0 of a decoded picture or a baked map is v = 0, which stands at the bottom of its tile here.
          context.save();
          context.translate(left + column * width, top + (row + 1) * height);
          context.scale(1, -1);
          context.drawImage(background.image, 0, 0, width, height);
          context.restore();
        }
      }
      context.globalAlpha = 1;
    } else {
      const step = (right - left) / 8;
      for (let column = 0; column < 8; column += 1) {
        for (let row = 0; row < 8; row += 1) { context.fillStyle = (column + row) % 2 ? "#4a4a4a" : "#5c5c5c"; context.fillRect(left + column * step, top + row * step, step, step); }
      }
    }
    context.strokeStyle = COLORS.square;
    context.lineWidth = 1;
    context.strokeRect(left, top, right - left, bottom - top);
    const stretched = stretches();
    if (stretched) {
      for (let face = 0; face < faceCount(mesh); face += 1) {
        context.fillStyle = stretchColor(stretched[face]!, 0.55);
        facePath(context, mesh, coords, face, toScreen);
        context.fill();
      }
    }
    if (level() === "face") {
      context.fillStyle = COLORS.fill;
      for (const face of selected()) { facePath(context, mesh, coords, face, toScreen); context.fill(); }
    }
    // Edges once each, in one path per colour: seams green, the selection (edges, or the outline of selected faces) red.
    const faces = level() === "face" ? selected() : undefined;
    const lines = edgeLines(shape, coords, toScreen, (edge) => (level() === "edge" ? has(edge.sides) : faces ? edge.sides.some((side) => faces.has(shape.faceOf[side]!)) : false));
    for (const kind of ["edge", "seam", "chosen"] as const) strokeLines(context, lines[kind], COLORS[kind], kind === "chosen" ? 2 : 1);
    context.lineWidth = 1;
    const pinned = pins();
    if (pinned.size) {
      context.fillStyle = COLORS.pin;
      context.strokeStyle = "#000000";
      shape.corners.forEach((corners, vertex) => {
        if (!corners.some((corner) => pinned.has(corner))) return;
        const [x, y] = toScreen(...vertexPoint(shape, coords, vertex));
        context.fillRect(x - 3.5, y - 3.5, 7, 7);
        context.strokeRect(x - 3.5, y - 3.5, 7, 7);
      });
    }
    if (level() === "vertex") {
      shape.corners.forEach((corners, vertex) => {
        const [x, y] = toScreen(...vertexPoint(shape, coords, vertex));
        const chosen = has(corners);
        context.fillStyle = chosen ? COLORS.chosen : "#ffffff";
        const size = chosen ? 5 : 3;
        context.fillRect(x - size / 2, y - size / 2, size, size);
      });
    }
    const area = box();
    if (area) {
      const [x0, y0] = toScreen(area.minU, area.maxV), [x1, y1] = toScreen(area.maxU, area.minV);
      context.setLineDash([4, 3]);
      context.strokeStyle = "#ffffff";
      context.strokeRect(x0, y0, x1 - x0, y1 - y0);
      context.setLineDash([]);
    }
  };
  createEffect(draw);

  /** One undo step changing the coordinates; `next` gives undefined when there was nothing to do, and `nothing` says why. */
  const apply = (label: string, next: (mesh: PolyMesh, coords: Float32Array, shape: UvTopology) => Float32Array | undefined, nothing?: string) => {
    const mesh = input(), coords = uvs(), shape = topology();
    if (!mesh || !coords || !shape) return;
    const made = next(mesh, coords, shape);
    setMessage(made ? undefined : nothing);
    if (made) session.apply(`${label} (${node()!.name})`, (scene) => setUnwrapUvs(scene, props.nodeId, props.modifierId, made, mesh), undefined, { autoKey: false });
  };
  const moving = (mesh: PolyMesh, shape: UvTopology) => movingCorners(mesh, shape, level(), selected());
  const around = (kind: Parameters<typeof aboutBox>[1], amount?: number) => (mesh: PolyMesh, coords: Float32Array, shape: UvTopology) => {
    const corners = moving(mesh, shape);
    return corners.length ? transformCorners(coords, corners, aboutBox(cornersBox(coords, corners), kind, amount)) : undefined;
  };
  const selectAll = () => {
    const mesh = input();
    if (mesh) setSelected(new Set(Array.from({ length: level() === "face" ? faceCount(mesh) : mesh.faceVertices.length }, (_, item) => item)));
  };
  /** Select Element: the whole islands the selection touches, at the current level. */
  const selectElement = () => {
    const mesh = input(), shape = topology();
    if (!mesh || !shape) return;
    const touched = level() === "face" ? selected() : new Set([...selected()].map((corner) => shape.faceOf[corner]!));
    setSelected(convertSelection(mesh, shape, "face", level(), islandFaces(shape, touched)));
  };
  const relaxNow = (mesh: PolyMesh, coords: Float32Array, shape: UvTopology) =>
    relaxVertices(mesh, coords, { ...relax(), ...(selected().size ? { vertices: verticesOf(shape, "vertex", moving(mesh, shape)) } : {}), fixed: verticesOf(shape, "vertex", pins()) });
  /** Pin or unpin every UV vertex the selection holds (through all its corners): one undo step. */
  const pin = (on: boolean) => {
    const mesh = input(), coords = uvs(), shape = topology(), name = node()?.name;
    if (!mesh || !coords || !shape || name === undefined) return;
    const next = new Set(pins());
    for (const corner of cornersOf(shape, new Set(moving(mesh, shape).map((corner) => shape.vertexOf[corner]!)))) {
      if (on) next.add(corner); else next.delete(corner);
    }
    if (next.size === pins().size) { setMessage(on ? "The selected vertices are pinned already." : "None of the selected vertices is pinned."); return; }
    setMessage(undefined);
    session.apply(`${on ? "Pin" : "Unpin"} UVWs (${name})`, (scene) => setUnwrapPins(scene, props.nodeId, props.modifierId, coords, mesh, [...next]), undefined, { autoKey: false });
  };
  const saveTemplate = (settings: TemplateSettings) => {
    const mesh = input(), coords = uvs(), name = node()?.name;
    setTemplate(settings);
    setTemplateOpen(false);
    if (!mesh || !coords || name === undefined) return;
    void session.exportFile(templateFileName(session.exportName(""), name), "image/png", () => {
      const picture = document.createElement("canvas");
      picture.width = settings.width;
      picture.height = settings.height;
      const context = picture.getContext("2d");
      if (!context) throw new Error("The picture could not be drawn at that size.");
      drawTemplate(context, mesh, coords, settings);
      return pngOf(picture);
    });
  };
  /**
   * Unfold the islands the selection touches (every island without one). The note says when closed islands were
   * left as they were, or faces came out folded over (too few seams cut for the surface to open flat).
   */
  const unfold = () => {
    const shape = topology();
    if (!shape) return;
    const faces = selected().size === 0 ? undefined : level() === "face" ? selected() : new Set([...selected()].map((corner) => shape.faceOf[corner]!));
    let closed = 0, folded = 0, large = 0;
    apply("Unfold UVWs", (mesh, coords) => { const result = unfoldIslands(mesh, coords, faces, pins()); ({ closed, folded, large } = result); return result.uvs; },
      "An island with no open (green) edge cannot be laid flat: Break a seam across it first.");
    if (large > 0) return setMessage(`${large === 1 ? "One island is" : `${large} islands are`} too large to unfold at once and ${large === 1 ? "was" : "were"} left as ${large === 1 ? "it was" : "they were"}: Break ${large === 1 ? "it" : "them"} into smaller islands first.`);
    if (message() !== undefined) return;
    if (closed > 0) setMessage(`${closed === 1 ? "One closed island was" : `${closed} closed islands were`} left as they were: Break a seam across it first.`);
    else if (folded > 0) setMessage(`${folded} ${folded === 1 ? "face folds" : "faces fold"} over: Break more seams where the surface curves most, then Unfold again.`);
  };

  let drag: {
    pointer: number; kind: "move" | "box" | "pan"; from: [number, number]; screen: [number, number];
    /** For a move: the coordinates when it began, the corners it moves, its undo step, and whether it has moved yet. */
    start?: Float32Array; corners?: number[]; gesture?: Gesture; moved?: boolean;
    /** For an area: Shift adds what it holds to the selection, Ctrl or Cmd takes it away. */
    mode?: "replace" | "add" | "remove";
  } | undefined;
  const local = (event: PointerEvent): [number, number] => { const rect = canvas.getBoundingClientRect(); return [event.clientX - rect.left, event.clientY - rect.top]; };
  /** What a click at (`u`, `v`) picks at the current level, as selection items; undefined for nothing. */
  const pickAt = (mesh: PolyMesh, coords: Float32Array, shape: UvTopology, u: number, v: number): number[] | undefined => {
    const reach = REACH / view().scale;
    if (level() === "vertex") { const vertex = vertexAt(shape, coords, u, v, reach); return vertex === undefined ? undefined : [...shape.corners[vertex]!]; }
    if (level() === "edge") { const edge = edgeAt(shape, coords, u, v, reach); return edge === undefined ? undefined : [...shape.edges[edge]!.sides]; }
    const face = faceAt(mesh, coords, u, v);
    return face === undefined ? undefined : [face];
  };
  const down = (event: PointerEvent) => {
    const mesh = input(), coords = uvs(), shape = topology(), name = node()?.name;
    if (!mesh || !coords || !shape || name === undefined) return;
    try { canvas.setPointerCapture(event.pointerId); } catch { /* not capturable */ }
    const screen = local(event), at = toUv(...screen);
    if (event.button === 1 || event.altKey) { drag = { pointer: event.pointerId, kind: "pan", from: at, screen }; return; }
    if (event.button !== 0) return;
    setMessage(undefined);
    const picked = pickAt(mesh, coords, shape, at[0], at[1]);
    const removing = event.ctrlKey || event.metaKey;
    if (!picked) { drag = { pointer: event.pointerId, kind: "box", from: at, screen, mode: removing ? "remove" : event.shiftKey ? "add" : "replace" }; return; }
    if (removing) { const next = new Set(selected()); for (const item of picked) next.delete(item); setSelected(next); return; }
    const next = new Set(event.shiftKey || has(picked) ? selected() : []);
    for (const item of picked) next.add(item);
    setSelected(next);
    setHeld(shape);
    drag = { pointer: event.pointerId, kind: "move", from: at, screen, start: coords.slice(), corners: moving(mesh, shape), gesture: session.gesture(`Move UVWs (${name})`) };
  };
  const move = (event: PointerEvent) => {
    if (!drag || event.pointerId !== drag.pointer) return;
    const screen = local(event), at = toUv(...screen);
    if (drag.kind === "pan") {
      const { scale } = view();
      setView((current) => ({ ...current, u: current.u - (screen[0] - drag!.screen[0]) / scale, v: current.v + (screen[1] - drag!.screen[1]) / scale }));
      drag.screen = screen;
    } else if (drag.kind === "box") {
      setBox({ minU: Math.min(drag.from[0], at[0]), maxU: Math.max(drag.from[0], at[0]), minV: Math.min(drag.from[1], at[1]), maxV: Math.max(drag.from[1], at[1]) });
    } else {
      const mesh = input(), { start, corners } = drag;
      if (!mesh || !start || !corners) return;
      const shift = [1, 0, 0, 1, at[0] - drag.from[0], at[1] - drag.from[1]];
      drag.moved = true;
      drag.gesture?.update((scene) => setUnwrapUvs(scene, props.nodeId, props.modifierId, transformCorners(start, corners, shift), mesh));
    }
  };
  const up = (event: PointerEvent) => {
    if (!drag || event.pointerId !== drag.pointer) return;
    const area = box(), mesh = input(), coords = uvs(), shape = topology();
    if (drag.kind === "box") {
      const found = !area || !mesh || !coords || !shape ? [] : level() === "vertex" ? verticesIn(shape, coords, area).flatMap((vertex) => shape.corners[vertex]!)
        : level() === "edge" ? edgesIn(shape, coords, area).flatMap((edge) => shape.edges[edge]!.sides) : facesIn(mesh, coords, area);
      if (drag.mode === "remove") { const gone = new Set(found); setSelected(new Set([...selected()].filter((item) => !gone.has(item)))); }
      else setSelected(new Set([...(drag.mode === "add" ? selected() : []), ...found]));
    }
    if (drag.kind === "move") { if (drag.moved) drag.gesture?.commit(); else drag.gesture?.cancel(); }
    stop();
  };
  /** The end of a drag: a move that was cut off (the pointer lost, say) leaves the coordinates as they were. */
  const stop = () => { setHeld(undefined); setBox(undefined); drag = undefined; };
  const cancel = (event: PointerEvent) => {
    if (!drag || event.pointerId !== drag.pointer) return;
    drag.gesture?.cancel();
    stop();
  };
  const wheel = (event: WheelEvent) => {
    event.preventDefault();
    const screen: [number, number] = [event.offsetX, event.offsetY];
    const before = toUv(...screen);
    const factor = Math.exp(-event.deltaY * 0.0015);
    setView((current) => ({ ...current, scale: Math.min(1e5, Math.max(20, current.scale * factor)) }));
    const after = toUv(...screen);
    setView((current) => ({ ...current, u: current.u + before[0] - after[0], v: current.v + before[1] - after[1] }));
  };
  const zoomExtents = () => {
    const mesh = input(), coords = uvs(), shape = topology();
    if (!mesh || !coords || !shape) return;
    const corners = selected().size ? moving(mesh, shape) : faceCorners(mesh, Array.from({ length: faceCount(mesh) }, (_, face) => face));
    const all = cornersBox(coords, corners);
    const extent = { minU: Math.min(all.minU, 0), minV: Math.min(all.minV, 0), maxU: Math.max(all.maxU, 1), maxV: Math.max(all.maxV, 1) };
    setView({ u: (extent.minU + extent.maxU) / 2, v: (extent.minV + extent.maxV) / 2, scale: (side() * 0.9) / Math.max(1e-6, extent.maxU - extent.minU, extent.maxV - extent.minV) });
  };
  onCleanup(() => drag?.gesture?.cancel());
  const note = () => (node() && modifier() ? evaluateNode(node() as GeometryNode).notes.get(props.modifierId) : "The Unwrap UVW modifier is gone.");
  const status = () => {
    const mesh = input(), shape = topology();
    if (message()) return message()!;
    if (!mesh || !shape) return "";
    const pinned = pins().size ? `, ${verticesOf(shape, "vertex", pins()).size} pinned` : "";
    if (level() === "face") return `${selected().size} of ${faceCount(mesh)} faces selected${pinned}`;
    if (level() === "vertex") return `${verticesOf(shape, "vertex", selected()).size} of ${shape.corners.length} vertices selected${pinned}`;
    return `${new Set([...selected()].map((side) => shape.edgeOf[side])).size} of ${shape.edges.length} edges selected${pinned}`;
  };
  const none = () => selected().size === 0;
  const tool = (label: string, run: () => void, options: { disabled?: () => boolean; title?: string } = {}) =>
    <Tip as={Button} variant="secondary" size="small" disabled={options.disabled?.()} tip={options.title} onClick={run}>{label}</Tip>;

  return <FloatingWindow title={`Edit UVWs: ${node()?.name ?? ""}`} initial={{ x: 24, y: 40 }} class="sb-unwrap-editor" onClose={props.onClose}
    footer={<span class="sb-frame-note" role="status">{status()}</span>}>
    <Show when={note()}><p class="sb-panel-note" role="status">{note()}</p></Show>
    <div class="sb-unwrap-body">
      <div class="sb-unwrap-viewer" ref={viewer}>
        <canvas ref={(element) => { canvas = element; element.width = element.height = VIEW * pixels; }} class="sb-unwrap-view"
          style={{ width: `${side()}px`, height: `${side()}px` }} role="img" aria-label="Mapping coordinates"
          onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={cancel} onWheel={wheel} onContextMenu={(event) => event.preventDefault()} />
        <Show when={stretch()}>
          <div class="sb-stretch-legend" aria-hidden="true"><span>Even</span><span class="sb-stretch-ramp" /><span>Twice over</span></div>
        </Show>
      </div>
      <div class="sb-unwrap-tools" role="group" aria-label="Edit UVWs tools">
        <div class="sb-unwrap-levels" role="group" aria-label="Select">
          <For each={LEVELS}>{([id, label]) =>
            <Button variant="quiet" size="small" class="sb-category" aria-pressed={level() === id} data-active={level() === id ? "" : undefined}
              onClick={() => chooseLevel(id)}>{label}</Button>}
          </For>
          <Tip as={Button} variant="secondary" size="small" aria-pressed={props.checker} data-active={props.checker ? "" : undefined}
            tip="Show the object with a checker in the viewports, to judge the stretching" onClick={() => props.onChecker(!props.checker)}>Checker</Tip>
          <Tip as={Button} variant="secondary" size="small" aria-pressed={stretch()} data-active={stretch() ? "" : undefined}
            tip="Colour the faces by how far the mapping stretches them: blue even, red twice over or more" onClick={() => setStretch(!stretch())}>Stretch</Tip>
        </div>
        <div class="sb-unwrap-row">
          {tool("Select All", selectAll)}
          {tool("Select Element", selectElement, { disabled: none, title: "Grow the selection to the whole islands it touches" })}
          {tool("Zoom Extents", zoomExtents)}
          {tool("Rotate +90", () => apply("Rotate UVWs", around("rotate", 90)), { disabled: none })}
          {tool("Rotate -90", () => apply("Rotate UVWs", around("rotate", -90)), { disabled: none })}
          {tool("Mirror U", () => apply("Mirror UVWs", around("mirror_u")), { disabled: none })}
          {tool("Mirror V", () => apply("Mirror UVWs", around("mirror_v")), { disabled: none })}
          {tool("Scale +10%", () => apply("Scale UVWs", around("scale", 1.1)), { disabled: none })}
          {tool("Scale -10%", () => apply("Scale UVWs", around("scale", 1 / 1.1)), { disabled: none })}
          {tool("Weld Selected", () => apply("Weld UVWs", (mesh, coords, shape) => weldVertices(mesh, coords, verticesOf(shape, "vertex", moving(mesh, shape))),
            "Weld joins the selected vertices of one model vertex: select them on both sides of a seam."), { disabled: () => none() || level() === "face" })}
          {tool("Stitch Selected", () => apply("Stitch UVWs", (mesh, coords) => stitchEdges(mesh, coords, selected()),
            "Stitch brings the island across a seam to the selected open (green) edges."), { disabled: () => none() || level() !== "edge" })}
          {tool("Break Selected", () => apply("Break UVWs", (mesh, coords) => breakEdges(mesh, coords, selected()),
            "Break parts the faces along a run of shared edges that starts at an open (green) edge or crosses the island."),
            { disabled: () => none() || level() !== "edge", title: "Cut seams along the selected shared edges, for Unfold to open" })}
          {tool("Planar Map", () => apply("Planar Map UVWs", (mesh, coords) => planarMap(mesh, coords, selected())),
            { disabled: () => none() || level() !== "face", title: "Project the selected faces flat along their mean normal" })}
          {tool("Unfold", unfold, { title: "Lay the islands holding the selection (or every island) flat, keeping their angles" })}
          {tool("Pin Selected", () => pin(true), { disabled: none, title: "Keep the selected vertices where they are when Unfold or Relax runs" })}
          {tool("Unpin Selected", () => pin(false), { disabled: none })}
          {tool("Save Template…", () => setTemplateOpen(true), { title: "Save the 0-1 square of the mapping as a picture to paint a texture over" })}
        </div>
        <fieldset class="sb-unwrap-group">
          <legend class="br-label">Relax</legend>
          <Spinner label="Iterations:" value={relax().iterations} min={1} max={MAX_RELAX_ITERATIONS} integer rate={1} onCommit={(iterations) => setRelax({ ...relax(), iterations })} />
          <Spinner label="Amount:" value={relax().amount} min={0.01} max={1} rate={0.01} onCommit={(amount) => setRelax({ ...relax(), amount })} />
          <label class="sb-check"><input type="checkbox" checked={relax().keepBoundary}
            onChange={(event) => setRelax({ ...relax(), keepBoundary: event.currentTarget.checked })} /><span>Keep Boundary Fixed</span></label>
          {tool("Relax", () => apply("Relax UVWs", relaxNow), { title: "Even out stretching: the selection's edges (or every edge) take lengths in step with the model's" })}
        </fieldset>
        <fieldset class="sb-unwrap-group">
          <legend class="br-label">Flatten Mapping</legend>
          <Spinner label="Angle:" value={angle()} min={1} max={180} rate={0.5} onCommit={setAngle} />
          <Spinner label="Spacing:" value={spacing()} min={0} max={0.5} rate={0.001} onCommit={setSpacing} />
          {tool("Flatten Mapping", () => { setSelected(new Set<number>()); apply("Flatten Mapping", (mesh) => flattenMapping(mesh, angle(), spacing())); },
            { title: "Cut the mesh into charts of faces within Angle of each other and pack them into the 0-1 square" })}
          <Tip as={Button} variant="quiet" size="small" tip="Drop the edited coordinates and pass on what the modifier receives" disabled={!modifier()}
            onClick={() => {
              const name = node()?.name;
              if (name === undefined || !modifier()) return;
              setSelected(new Set<number>());
              session.apply(`Reset UVWs (${name})`, (scene) => setUnwrapUvs(scene, props.nodeId, props.modifierId, undefined), undefined, { autoKey: false });
            }}>
            Reset UVWs</Tip>
        </fieldset>
      </div>
    </div>
    <Show when={templateOpen()}><TemplateDialog initial={template()} onSave={saveTemplate} onClose={() => setTemplateOpen(false)} /></Show>
  </FloatingWindow>;
}
