import { createSignal, For, Show } from "solid-js";
import { keySlopes, rangedValue, valueNumbers } from "../document/animation";
import type { Scene } from "../document/scene";
import type { DocumentSession, Gesture } from "../document/session";
import { keyId, moveKeyTimes, pathId, rangeKey, setKeySlopes, shiftKeyValues, trackOf, type KeyRef, type TrackPath } from "../document/tracks";
import type { ObjectNode } from "../document/nodes";
import type { SelectMode } from "./DopeSheet";
import { along, at, marks, type Span } from "./editGeometry";

const COLORS: Readonly<Record<number, readonly string[]>> = { 1: ["#e8c25a"], 3: ["#e35d5d", "#5cc95c", "#5f86f2"] };
/** How long a tangent handle is drawn, in pixels. */
const HANDLE = 36;

export interface CurveEditorProps {
  readonly session: DocumentSession;
  readonly paths: readonly TrackPath[];
  readonly span: Span;
  readonly values: Span;
  readonly width: number;
  readonly height: number;
  /** Selected numbers of keys: each with its component. */
  readonly selected: readonly KeyRef[];
  onSelect(refs: readonly KeyRef[], mode: SelectMode): void;
  onZoom(frame: number, value: number, factor: number, values: boolean): void;
}

interface Curve { readonly path: TrackPath; readonly component: number; readonly color: string; readonly node: ObjectNode }

/** The curves of the tracks whose keys hold numbers: one per coordinate or channel. */
export function curvesOf(scene: Scene, paths: readonly TrackPath[]): Curve[] {
  return paths.flatMap((path) => {
    const node = scene.nodes.find((item) => item.id === path.node);
    const track = node && node.type !== "foreign" ? trackOf(node, path) : undefined;
    const numbers = track?.[0] && valueNumbers(track[0].value);
    if (!node || node.type === "foreign" || !track || !numbers) return [];
    const colors = COLORS[numbers.length] ?? COLORS[3]!;
    return numbers.map((_, component) => ({ path, component, color: colors[component] ?? "#cccccc", node }));
  });
}

/**
 * Function curves: each shown track's numbers over time, with their keys. Click a key to select it (Ctrl or
 * ⌘ adds or takes away); drag selected keys to move them in time and value, or with Shift along one of the
 * two only. A selected key shows its tangent handles: dragging one makes the key's tangents Custom, turning
 * both sides together unless Shift breaks them apart. Drag across the curves to select keys inside; the wheel
 * zooms, with Shift in value only.
 */
export function CurveEditor(props: CurveEditorProps) {
  const { session } = props;
  const [region, setRegion] = createSignal<{ x0: number; y0: number; x1: number; y1: number }>();
  let plot!: SVGSVGElement;
  const x = (frame: number) => along(frame, props.span, props.width);
  const y = (value: number) => props.height - along(value, props.values, props.height);
  const frameAt = (px: number) => at(px, props.span, props.width);
  const valueAt = (py: number) => at(props.height - py, props.values, props.height);
  const pointer = (event: PointerEvent | WheelEvent) => {
    const box = plot.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  };
  const capture = (event: PointerEvent) => { try { plot.setPointerCapture(event.pointerId); } catch { /* not capturable */ } };
  const curves = () => curvesOf(session.scene(), props.paths);
  const selectedIds = () => new Set(props.selected.map(keyId));
  const trackFor = (curve: Curve) => trackOf(curve.node, curve.path) ?? [];
  const sample = (curve: Curve) => {
    const track = trackFor(curve);
    if (track.length === 0) return "";
    const points: string[] = [];
    for (let px = 0; px <= props.width; px += 2) {
      // Beyond the keys, the curve goes on as the track's out-of-range types make it.
      const value = valueNumbers(rangedValue(track, frameAt(px), curve.node.animation?.ranges?.[rangeKey(curve.path)]))?.[curve.component] ?? 0;
      points.push(`${px.toFixed(1)},${y(value).toFixed(1)}`);
    }
    return `M${points.join("L")}`;
  };
  const vertex = (curve: Curve, frame: number) => {
    const key = trackFor(curve).find((item) => item.frame === frame);
    return { x: x(frame), y: y(valueNumbers(key?.value)?.[curve.component] ?? 0) };
  };
  /** A handle's end, from the slope it stands for. */
  const handle = (origin: { x: number; y: number }, slope: number, side: -1 | 1) => {
    const perFrame = props.width / (props.span.to - props.span.from), perValue = props.height / (props.values.to - props.values.from);
    const dx = side * perFrame, dy = -side * slope * perValue;
    const length = Math.hypot(dx, dy) || 1;
    return { x: origin.x + (dx / length) * HANDLE, y: origin.y + (dy / length) * HANDLE };
  };

  let drag: { pointerId: number; x0: number; y0: number; base: readonly KeyRef[]; lock?: "time" | "value"; free: boolean; gesture: Gesture } | undefined;
  let turning: { pointerId: number; ref: KeyRef; component: number; side: "in" | "out"; alone: boolean; gesture: Gesture } | undefined;
  let selecting: { pointerId: number; add: boolean } | undefined;

  const onVertexDown = (curve: Curve, frame: number) => (event: PointerEvent) => {
    if (event.button !== 0) return;
    event.stopPropagation();
    event.preventDefault();
    const ref: KeyRef = { path: curve.path, frame, component: curve.component };
    if (event.ctrlKey || event.metaKey) return props.onSelect([ref], "toggle");
    const base = selectedIds().has(keyId(ref)) ? props.selected : [ref];
    if (base !== props.selected) props.onSelect(base, "replace");
    const { x: x0, y: y0 } = pointer(event);
    drag = { pointerId: event.pointerId, x0, y0, base, free: !event.shiftKey, gesture: session.gesture("Move Keys") };
    capture(event);
  };
  const onHandleDown = (curve: Curve, frame: number, side: "in" | "out") => (event: PointerEvent) => {
    if (event.button !== 0) return;
    event.stopPropagation();
    event.preventDefault();
    turning = { pointerId: event.pointerId, ref: { path: curve.path, frame }, component: curve.component, side, alone: event.shiftKey, gesture: session.gesture("Adjust Tangent") };
    capture(event);
  };
  const onBackgroundDown = (event: PointerEvent) => {
    if (event.button !== 0) return;
    const { x: px, y: py } = pointer(event);
    selecting = { pointerId: event.pointerId, add: event.ctrlKey || event.metaKey };
    setRegion({ x0: px, y0: py, x1: px, y1: py });
    capture(event);
  };
  const moveEdit = (px: number, py: number) => {
    const current = drag!;
    if (!current.free && !current.lock && Math.hypot(px - current.x0, py - current.y0) > 3) current.lock = Math.abs(px - current.x0) >= Math.abs(py - current.y0) ? "time" : "value";
    const frames = current.lock === "value" ? 0 : Math.round(frameAt(px) - frameAt(current.x0));
    const delta = current.lock === "time" ? 0 : valueAt(py) - valueAt(current.y0);
    const now = session.frame();
    const keys = [...new Map(current.base.map((ref) => [keyId({ path: ref.path, frame: ref.frame }), { path: ref.path, frame: ref.frame }])).values()];
    return (scene: Scene) => {
      const moved = moveKeyTimes(scene, keys, frames, false, now);
      return shiftKeyValues(moved.scene, current.base.map((ref) => ({ ...ref, frame: ref.frame + frames })), delta, now);
    };
  };
  const onMove = (event: PointerEvent) => {
    const { x: px, y: py } = pointer(event);
    if (drag?.pointerId === event.pointerId) {
      const edit = moveEdit(px, py);
      drag.gesture.update(edit);
    } else if (turning?.pointerId === event.pointerId) {
      const turn = turning;
      const curve = curves().find((item) => pathId(item.path) === pathId(turn.ref.path) && item.component === turn.component);
      if (!curve) return;
      const origin = vertex(curve, turn.ref.frame);
      const perFrame = props.width / (props.span.to - props.span.from), perValue = props.height / (props.values.to - props.values.from);
      const dx = turn.side === "out" ? Math.max(1, px - origin.x) : Math.min(-1, px - origin.x);
      const slope = -((py - origin.y) / perValue) / (dx / perFrame);
      const now = session.frame();
      turn.gesture.update((scene) => {
        const found = scene.nodes.find((item) => item.id === turn.ref.path.node);
        const track = found && found.type !== "foreign" ? trackOf(found, turn.ref.path) : undefined;
        const index = track?.findIndex((key) => key.frame === turn.ref.frame) ?? -1;
        if (!track || index < 0) return scene;
        const slopes = keySlopes(track, index);
        const change = (side: readonly number[]) => side.map((value, component) => (component === turn.component ? slope : value));
        const both = !turn.alone;
        return setKeySlopes(scene, turn.ref, {
          ...(turn.side === "in" || both ? { in: change(slopes.in) } : {}),
          ...(turn.side === "out" || both ? { out: change(slopes.out) } : {}),
        }, now);
      });
    } else if (selecting?.pointerId === event.pointerId) {
      setRegion((box) => box && { ...box, x1: px, y1: py });
    }
  };
  const onUp = (event: PointerEvent) => {
    if (drag?.pointerId === event.pointerId) {
      const { x: px } = pointer(event);
      const frames = drag.lock === "value" ? 0 : Math.round(frameAt(px) - frameAt(drag.x0));
      const moved = drag.base.map((ref) => ({ ...ref, frame: ref.frame + frames }));
      drag.gesture.commit();
      drag = undefined;
      props.onSelect(moved, "replace");
    } else if (turning?.pointerId === event.pointerId) {
      turning.gesture.commit();
      turning = undefined;
    } else if (selecting?.pointerId === event.pointerId) {
      const box = region()!;
      const [x0, x1] = [Math.min(box.x0, box.x1) - 3, Math.max(box.x0, box.x1) + 3], [y0, y1] = [Math.min(box.y0, box.y1) - 3, Math.max(box.y0, box.y1) + 3];
      const inside: KeyRef[] = [];
      for (const curve of curves()) {
        for (const key of trackFor(curve)) {
          const point = vertex(curve, key.frame);
          if (point.x >= x0 && point.x <= x1 && point.y >= y0 && point.y <= y1) inside.push({ path: curve.path, frame: key.frame, component: curve.component });
        }
      }
      props.onSelect(inside, selecting.add ? "add" : "replace");
      selecting = undefined;
      setRegion(undefined);
    }
  };

  return <svg class="sb-curve-editor" ref={plot} width={props.width} height={props.height} role="img" aria-label="Function curves"
    onPointerDown={onBackgroundDown} onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp}
    onWheel={(event) => {
      event.preventDefault();
      const { x: px, y: py } = pointer(event);
      props.onZoom(frameAt(px), valueAt(py), event.deltaY > 0 ? 1.15 : 1 / 1.15, event.shiftKey);
    }}>
    <For each={marks(props.values, Math.max(2, Math.round(props.height / 40)))}>{(value) =>
      <g class="sb-curve-grid">
        <line x1="0" x2={props.width} y1={y(value)} y2={y(value)} />
        <text x="4" y={y(value) - 3}>{Number(value.toPrecision(6))}</text>
      </g>}
    </For>
    <For each={marks(props.span, Math.max(2, Math.round(props.width / 70)), true)}>{(frame) =>
      <line class="sb-curve-grid" x1={x(frame)} x2={x(frame)} y1="0" y2={props.height} />}
    </For>
    <line class="sb-track-now" x1={x(session.frame())} x2={x(session.frame())} y1="0" y2={props.height} />
    <For each={curves()}>{(curve) =>
      <g class="sb-curve" role="group" aria-label={`${curve.node.name} ${curve.path.kind === "transform" ? curve.path.channel : curve.path.key} ${curve.component}`}>
        <path d={sample(curve)} stroke={curve.color} fill="none" />
        <For each={trackFor(curve)}>{(key) => {
          const ref = (): KeyRef => ({ path: curve.path, frame: key.frame, component: curve.component });
          const selected = () => selectedIds().has(keyId(ref()));
          const point = () => vertex(curve, key.frame);
          return <>
            <Show when={selected()}>
              {(() => {
                const index = () => trackFor(curve).findIndex((item) => item.frame === key.frame);
                const slopes = () => (index() >= 0 ? keySlopes(trackFor(curve), index()) : { in: [], out: [] });
                const inEnd = () => handle(point(), slopes().in[curve.component] ?? 0, -1);
                const outEnd = () => handle(point(), slopes().out[curve.component] ?? 0, 1);
                return <g class="sb-curve-handles">
                  <line x1={point().x} y1={point().y} x2={inEnd().x} y2={inEnd().y} />
                  <line x1={point().x} y1={point().y} x2={outEnd().x} y2={outEnd().y} />
                  <circle cx={inEnd().x} cy={inEnd().y} r="3.5" aria-label="In tangent handle" onPointerDown={onHandleDown(curve, key.frame, "in")} />
                  <circle cx={outEnd().x} cy={outEnd().y} r="3.5" aria-label="Out tangent handle" onPointerDown={onHandleDown(curve, key.frame, "out")} />
                </g>;
              })()}
            </Show>
            <rect class="sb-curve-key" data-selected={selected() ? "" : undefined} x={point().x - 3} y={point().y - 3} width="6" height="6"
              aria-label={`Key at frame ${key.frame}`} onPointerDown={onVertexDown(curve, key.frame)} />
          </>;
        }}</For>
      </g>}
    </For>
    <Show when={region()}>{(box) =>
      <rect class="sb-track-region" x={Math.min(box().x0, box().x1)} y={Math.min(box().y0, box().y1)} width={Math.abs(box().x1 - box().x0)} height={Math.abs(box().y1 - box().y0)} />}
    </Show>
  </svg>;
}
