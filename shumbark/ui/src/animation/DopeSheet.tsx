import { createSignal, For, Show } from "solid-js";
import type { DocumentSession, Gesture } from "../document/session";
import { keyId, moveKeyTimes, scaleKeyTimes, type KeyRef, type TrackRow } from "../document/tracks";
import { along, at, type Span } from "./editGeometry";

export type KeyTool = "move" | "scale";
export type SelectMode = "replace" | "add" | "toggle";

export interface DopeSheetProps {
  readonly session: DocumentSession;
  readonly rows: readonly TrackRow[];
  readonly span: Span;
  readonly width: number;
  readonly rowHeight: number;
  readonly selected: readonly KeyRef[];
  readonly tool: KeyTool;
  onSelect(refs: readonly KeyRef[], mode: SelectMode): void;
  onZoom(centre: number, factor: number): void;
}

/** The keys a mark stands for: a track's key, or every key an object has at that frame. */
function refsOf(rows: readonly TrackRow[], row: TrackRow, frame: number): KeyRef[] {
  if (row.path) return [{ path: row.path, frame }];
  return rows.flatMap((item) => (item.path && item.node === row.node && item.frames.includes(frame) ? [{ path: item.path, frame }] : []));
}

/**
 * The dope sheet: a lane per row with the keys as marks, an object's row summing up its tracks. Click a mark
 * to select it (Ctrl or ⌘ adds or takes away), drag a mark to move the selected keys or, with Shift, copy
 * them; with Scale Keys, a drag scales their times about the current frame. Drag across the lanes to select
 * the keys inside; the wheel zooms in time.
 */
export function DopeSheet(props: DopeSheetProps) {
  const { session } = props;
  const [region, setRegion] = createSignal<{ x0: number; y0: number; x1: number; y1: number }>();
  let sheet!: SVGSVGElement;
  const selectedIds = () => new Set(props.selected.map(keyId));
  const pointer = (event: PointerEvent) => {
    const box = sheet.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  };
  const frameAt = (x: number) => at(x, props.span, props.width);
  const capture = (event: PointerEvent) => { try { sheet.setPointerCapture(event.pointerId); } catch { /* not capturable */ } };

  let drag: { pointerId: number; x0: number; base: readonly KeyRef[]; copy: boolean; gesture: Gesture } | undefined;
  let selecting: { pointerId: number; add: boolean } | undefined;

  const onMarkDown = (row: TrackRow, frame: number) => (event: PointerEvent) => {
    if (event.button !== 0) return;
    event.stopPropagation();
    event.preventDefault();
    const refs = refsOf(props.rows, row, frame);
    if (event.ctrlKey || event.metaKey) return props.onSelect(refs, "toggle");
    const ids = selectedIds();
    const base = refs.every((ref) => ids.has(keyId(ref))) ? props.selected : refs;
    if (base !== props.selected) props.onSelect(refs, "replace");
    const copy = event.shiftKey;
    const label = props.tool === "scale" ? "Scale Keys" : copy ? "Copy Keys" : "Move Keys";
    drag = { pointerId: event.pointerId, x0: pointer(event).x, base, copy, gesture: session.gesture(label) };
    capture(event);
  };
  const placed = (x: number) => {
    const current = drag!;
    const frame = session.frame();
    if (props.tool === "move") return (scene: Parameters<typeof moveKeyTimes>[0]) => moveKeyTimes(scene, current.base, frameAt(x) - frameAt(current.x0), current.copy, frame);
    const origin = frame, from = frameAt(current.x0) - origin;
    const factor = Math.abs(from) < 0.5 ? 1 : (frameAt(x) - origin) / from;
    return (scene: Parameters<typeof scaleKeyTimes>[0]) => scaleKeyTimes(scene, current.base, origin, Math.max(0, factor), frame);
  };
  const onBackgroundDown = (event: PointerEvent) => {
    if (event.button !== 0) return;
    const { x, y } = pointer(event);
    selecting = { pointerId: event.pointerId, add: event.ctrlKey || event.metaKey };
    setRegion({ x0: x, y0: y, x1: x, y1: y });
    capture(event);
  };
  const onMove = (event: PointerEvent) => {
    if (drag?.pointerId === event.pointerId) {
      const edit = placed(pointer(event).x);
      drag.gesture.update((scene) => edit(scene).scene);
    } else if (selecting?.pointerId === event.pointerId) {
      const { x, y } = pointer(event);
      setRegion((box) => box && { ...box, x1: x, y1: y });
    }
  };
  const onUp = (event: PointerEvent) => {
    if (drag?.pointerId === event.pointerId) {
      const moved = placed(pointer(event).x)(session.scene()).refs;
      drag.gesture.commit();
      drag = undefined;
      props.onSelect(moved, "replace");
    } else if (selecting?.pointerId === event.pointerId) {
      const box = region()!;
      const [x0, x1] = [Math.min(box.x0, box.x1), Math.max(box.x0, box.x1)], [y0, y1] = [Math.min(box.y0, box.y1), Math.max(box.y0, box.y1)];
      const inside: KeyRef[] = [];
      props.rows.forEach((row, index) => {
        const middle = (index + 0.5) * props.rowHeight;
        if (!row.path || middle < y0 || middle > y1) return;
        for (const frame of row.frames) {
          const x = along(frame, props.span, props.width);
          if (x >= x0 - 3 && x <= x1 + 3) inside.push({ path: row.path, frame });
        }
      });
      props.onSelect(inside, selecting.add ? "add" : "replace");
      selecting = undefined;
      setRegion(undefined);
    }
  };

  return <svg class="sb-dope-sheet" ref={sheet} width={props.width} height={Math.max(1, props.rows.length) * props.rowHeight} role="grid" aria-label="Dope sheet"
    onPointerDown={onBackgroundDown} onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp}
    onWheel={(event) => { event.preventDefault(); props.onZoom(frameAt(pointer(event as unknown as PointerEvent).x), event.deltaY > 0 ? 1.15 : 1 / 1.15); }}>
    <For each={props.rows}>{(row, index) =>
      <g role="row" aria-label={row.label}>
        <rect class="sb-dope-lane" data-object={row.path ? undefined : ""} x="0" y={index() * props.rowHeight} width={props.width} height={props.rowHeight} />
        <For each={row.frames}>{(frame) => {
          const selected = () => refsOf(props.rows, row, frame).every((ref) => selectedIds().has(keyId(ref)));
          return <rect class="sb-dope-key" data-summary={row.path ? undefined : ""} data-selected={selected() ? "" : undefined}
            x={along(frame, props.span, props.width) - 3.5} y={index() * props.rowHeight + 5} width="7" height={props.rowHeight - 10} rx="1"
            role="gridcell" aria-label={`${row.label}, key at frame ${frame}`} aria-selected={selected()} onPointerDown={onMarkDown(row, frame)} />;
        }}</For>
      </g>}
    </For>
    <line class="sb-track-now" x1={along(session.frame(), props.span, props.width)} x2={along(session.frame(), props.span, props.width)} y1="0" y2={Math.max(1, props.rows.length) * props.rowHeight} />
    <Show when={region()}>{(box) =>
      <rect class="sb-track-region" x={Math.min(box().x0, box().x1)} y={Math.min(box().y0, box().y1)} width={Math.abs(box().x1 - box().x0)} height={Math.abs(box().y1 - box().y0)} />}
    </Show>
  </svg>;
}
