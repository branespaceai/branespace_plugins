import { Button } from "@brane-uikit";
import { createEffect, createMemo, createSignal, onCleanup, Show } from "solid-js";
import { evaluateNode, stackInput } from "../document/evaluate";
import { isGeometry, type GeometryNode, type Modifier } from "../document/nodes";
import type { DocumentSession, Gesture } from "../document/session";
import { setUnwrapUvs } from "../document/stack";
import { faceCount, type PolyMesh } from "../geometry/mesh/polymesh";
import { aboutBox, faceAt, facesBox, facesIn, flattenMapping, planarMap, transformFaces, type UvBox } from "../geometry/mesh/unwrap";
import { num } from "../geometry/objects/params";
import { Spinner } from "../panel/Spinner";
import { decodeImage } from "../textures/images";
import { bakeMap } from "../textures/procedural";
import { FloatingWindow } from "./FloatingWindow";

/** CSS pixels a side of the UV view. */
const VIEW = 400;

/**
 * Edit UVWs: an Unwrap UVW's coordinates drawn over the object's Diffuse Color map (a grey checker without one),
 * the 0-1 square outlined. Click a face to select it (Shift adds, Ctrl or Cmd takes away), drag across empty space
 * to select by area, and drag selected faces to move them; the wheel zooms and a middle or Alt drag pans. The
 * tools turn, mirror, scale, planar map and flatten, each one undo step.
 */
export function UnwrapEditor(props: { session: DocumentSession; nodeId: string; modifierId: string; onClose(): void }) {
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
    return own && own.length === mesh.faceVertices.length * 2 ? own : mesh.uvs ?? new Float32Array(mesh.faceVertices.length * 2);
  });
  const [selected, setSelected] = createSignal<ReadonlySet<number>>(new Set());
  const [angle, setAngle] = createSignal(66);
  const [spacing, setSpacing] = createSignal(0.02);
  const [view, setView] = createSignal({ u: 0.5, v: 0.5, scale: VIEW / 1.25 });
  const [box, setBox] = createSignal<UvBox>();
  // A new mesh below (other faces) drops the selection, whose faces may no longer exist.
  createEffect(() => { const mesh = input(); if (mesh && [...selected()].some((face) => face >= faceCount(mesh))) setSelected(new Set<number>()); });

  let canvas!: HTMLCanvasElement;
  const pixels = Math.min(2, window.devicePixelRatio || 1);
  const toScreen = (u: number, v: number): [number, number] => { const { u: cu, v: cv, scale } = view(); return [VIEW / 2 + (u - cu) * scale, VIEW / 2 - (v - cv) * scale]; };
  const toUv = (x: number, y: number): [number, number] => { const { u: cu, v: cv, scale } = view(); return [cu + (x - VIEW / 2) / scale, cv - (y - VIEW / 2) / scale]; };

  // The background: the material's Diffuse Color map as one tile, repeated as its tiling repeats it.
  const [tile, setTile] = createSignal<{ image: CanvasImageSource; uTile: number; vTile: number }>();
  createEffect(() => {
    const own = node();
    const material = own?.material === undefined ? undefined : session.scene().materials.find((item) => item.id === own.material);
    const map = material?.maps?.diffuse;
    if (!map) return setTile(undefined);
    const uTile = num(map.params, "u_tile") || 1, vTile = num(map.params, "v_tile") || 1;
    if (map.type === "bitmap") {
      if (!map.image) return setTile(undefined);
      void decodeImage(map.image).then((image) => setTile({ image, uTile, vTile }), () => setTile(undefined));
      return;
    }
    const size = 256, baked = document.createElement("canvas");
    baked.width = baked.height = size;
    baked.getContext("2d")?.putImageData(new ImageData(new Uint8ClampedArray(bakeMap(map, { size })), size, size), 0, 0);
    setTile({ image: baked, uTile, vTile });
  });

  const draw = () => {
    const context = canvas?.getContext("2d");
    const mesh = input(), coords = uvs();
    if (!context || !mesh || !coords) return;
    context.setTransform(pixels, 0, 0, pixels, 0, 0);
    context.fillStyle = "#2b2b2b";
    context.fillRect(0, 0, VIEW, VIEW);
    const background = tile();
    const [left, top] = toScreen(0, 1), [right, bottom] = toScreen(1, 0);
    if (background) {
      // Tiles of the map across the whole view, v up as the renderer reads it.
      const width = (right - left) / background.uTile, height = (bottom - top) / background.vTile;
      context.globalAlpha = 0.85;
      const first = Math.floor(-left / width) - 1, firstRow = Math.floor(-top / height) - 1;
      for (let column = first; column * width + left < VIEW; column += 1) {
        for (let row = firstRow; row * height + top < VIEW; row += 1) context.drawImage(background.image, left + column * width, top + row * height, width, height);
      }
      context.globalAlpha = 1;
    } else {
      const step = (right - left) / 8;
      for (let column = 0; column < 8; column += 1) {
        for (let row = 0; row < 8; row += 1) { context.fillStyle = (column + row) % 2 ? "#4a4a4a" : "#5c5c5c"; context.fillRect(left + column * step, top + row * step, step, step); }
      }
    }
    context.strokeStyle = "#7fb2ff";
    context.lineWidth = 1;
    context.strokeRect(left, top, right - left, bottom - top);
    const chosen = selected();
    const outline = (face: number) => {
      const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
      context.beginPath();
      for (let corner = start; corner < end; corner += 1) {
        const [x, y] = toScreen(coords[corner * 2]!, coords[corner * 2 + 1]!);
        if (corner === start) context.moveTo(x, y); else context.lineTo(x, y);
      }
      context.closePath();
    };
    context.strokeStyle = "rgba(255, 255, 255, 0.75)";
    for (let face = 0; face < faceCount(mesh); face += 1) { if (!chosen.has(face)) { outline(face); context.stroke(); } }
    context.fillStyle = "rgba(230, 60, 40, 0.35)";
    context.strokeStyle = "#ff5a3c";
    for (const face of chosen) { outline(face); context.fill(); context.stroke(); }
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

  const apply = (label: string, next: (mesh: PolyMesh, coords: Float32Array) => Float32Array | undefined) => {
    const mesh = input(), coords = uvs();
    if (!mesh || !coords) return;
    session.apply(`${label} (${node()!.name})`, (scene) => setUnwrapUvs(scene, props.nodeId, props.modifierId, next(mesh, coords)), undefined, { autoKey: false });
  };
  const onSelection = (label: string, change: (mesh: PolyMesh, coords: Float32Array, faces: ReadonlySet<number>) => Float32Array) =>
    apply(label, (mesh, coords) => (selected().size ? change(mesh, coords, selected()) : coords));
  const around = (kind: Parameters<typeof aboutBox>[1], amount?: number) => (mesh: PolyMesh, coords: Float32Array, faces: ReadonlySet<number>) =>
    transformFaces(mesh, coords, faces, aboutBox(facesBox(mesh, coords, faces), kind, amount));

  let drag: {
    pointer: number; kind: "move" | "box" | "pan"; from: [number, number]; screen: [number, number];
    /** For a move: the coordinates when it began, its undo step, and whether it has moved yet. */
    start?: Float32Array; gesture?: Gesture; moved?: boolean; additive?: boolean;
  } | undefined;
  const local = (event: PointerEvent): [number, number] => { const rect = canvas.getBoundingClientRect(); return [event.clientX - rect.left, event.clientY - rect.top]; };
  const down = (event: PointerEvent) => {
    const mesh = input(), coords = uvs();
    if (!mesh || !coords) return;
    canvas.setPointerCapture(event.pointerId);
    const screen = local(event), at = toUv(...screen);
    if (event.button === 1 || event.altKey) { drag = { pointer: event.pointerId, kind: "pan", from: at, screen }; return; }
    if (event.button !== 0) return;
    const face = faceAt(mesh, coords, at[0], at[1]);
    if (face === undefined) { drag = { pointer: event.pointerId, kind: "box", from: at, screen, additive: event.shiftKey }; return; }
    const next = new Set(event.shiftKey || event.ctrlKey || event.metaKey ? selected() : selected().has(face) ? selected() : []);
    if ((event.ctrlKey || event.metaKey) && next.has(face)) { next.delete(face); setSelected(next); return; }
    next.add(face);
    setSelected(next);
    drag = { pointer: event.pointerId, kind: "move", from: at, screen, start: coords.slice(), gesture: session.gesture(`Move UVWs (${node()!.name})`) };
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
      const mesh = input(), start = drag.start, faces = selected();
      if (!mesh || !start) return;
      const shift = [1, 0, 0, 1, at[0] - drag.from[0], at[1] - drag.from[1]];
      drag.moved = true;
      drag.gesture?.update((scene) => setUnwrapUvs(scene, props.nodeId, props.modifierId, transformFaces(mesh, start, faces, shift)));
    }
  };
  const up = (event: PointerEvent) => {
    if (!drag || event.pointerId !== drag.pointer) return;
    const area = box(), mesh = input(), coords = uvs();
    if (drag.kind === "box" && area && mesh && coords) setSelected(new Set([...(drag.additive ? selected() : []), ...facesIn(mesh, coords, area)]));
    else if (drag.kind === "box") setSelected(new Set<number>());
    if (drag.kind === "move") { if (drag.moved) drag.gesture?.commit(); else drag.gesture?.cancel(); }
    setBox(undefined);
    drag = undefined;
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
    const mesh = input(), coords = uvs();
    if (!mesh || !coords) return;
    const all = facesBox(mesh, coords, selected().size ? selected() : undefined);
    const extent = { minU: Math.min(all.minU, 0), minV: Math.min(all.minV, 0), maxU: Math.max(all.maxU, 1), maxV: Math.max(all.maxV, 1) };
    setView({ u: (extent.minU + extent.maxU) / 2, v: (extent.minV + extent.maxV) / 2, scale: (VIEW * 0.9) / Math.max(1e-6, extent.maxU - extent.minU, extent.maxV - extent.minV) });
  };
  onCleanup(() => drag?.gesture?.cancel());
  const note = () => (node() && modifier() ? evaluateNode(node() as GeometryNode).notes.get(props.modifierId) : "The Unwrap UVW modifier is gone.");

  return <FloatingWindow title={`Edit UVWs: ${node()?.name ?? ""}`} initial={{ x: 120, y: 64 }} class="sb-unwrap-editor" onClose={props.onClose}
    footer={<span class="sb-frame-note">{`${selected().size} of ${input() ? faceCount(input()!) : 0} faces selected`}</span>}>
    <Show when={note()}><p class="sb-panel-note" role="status">{note()}</p></Show>
    <canvas ref={(element) => { canvas = element; element.width = VIEW * pixels; element.height = VIEW * pixels; }} class="sb-unwrap-view"
      style={{ width: `${VIEW}px`, height: `${VIEW}px` }} role="img" aria-label="Mapping coordinates"
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onWheel={wheel} onContextMenu={(event) => event.preventDefault()} />
    <div class="sb-unwrap-tools" role="toolbar" aria-label="Edit UVWs tools">
      <Button variant="secondary" size="small" onClick={() => { const mesh = input(); if (mesh) setSelected(new Set(Array.from({ length: faceCount(mesh) }, (_, face) => face))); }}>Select All</Button>
      <Button variant="secondary" size="small" onClick={zoomExtents}>Zoom Extents</Button>
      <Button variant="secondary" size="small" disabled={!selected().size} onClick={() => onSelection("Rotate UVWs", around("rotate", 90))}>Rotate +90</Button>
      <Button variant="secondary" size="small" disabled={!selected().size} onClick={() => onSelection("Rotate UVWs", around("rotate", -90))}>Rotate -90</Button>
      <Button variant="secondary" size="small" disabled={!selected().size} onClick={() => onSelection("Mirror UVWs", around("mirror_u"))}>Mirror U</Button>
      <Button variant="secondary" size="small" disabled={!selected().size} onClick={() => onSelection("Mirror UVWs", around("mirror_v"))}>Mirror V</Button>
      <Button variant="secondary" size="small" disabled={!selected().size} onClick={() => onSelection("Scale UVWs", around("scale", 1.1))}>Scale +10%</Button>
      <Button variant="secondary" size="small" disabled={!selected().size} onClick={() => onSelection("Scale UVWs", around("scale", 1 / 1.1))}>Scale -10%</Button>
      <Button variant="secondary" size="small" disabled={!selected().size} title="Project the selected faces flat along their mean normal"
        onClick={() => onSelection("Planar Map UVWs", (mesh, coords, faces) => planarMap(mesh, coords, faces))}>Planar Map</Button>
    </div>
    <div class="sb-unwrap-flatten">
      <Spinner label="Angle:" value={angle()} min={1} max={180} rate={0.5} onCommit={setAngle} />
      <Spinner label="Spacing:" value={spacing()} min={0} max={0.5} rate={0.001} onCommit={setSpacing} />
      <Button variant="secondary" size="small" title="Cut the mesh into charts of faces within Angle of each other and pack them into the 0-1 square"
        onClick={() => { setSelected(new Set<number>()); apply("Flatten Mapping", (mesh) => flattenMapping(mesh, angle(), spacing())); }}>Flatten Mapping</Button>
      <Button variant="quiet" size="small" title="Drop the edited coordinates and pass on what the modifier receives"
        onClick={() => apply("Reset UVWs", () => undefined)}>Reset UVWs</Button>
    </div>
  </FloatingWindow>;
}
