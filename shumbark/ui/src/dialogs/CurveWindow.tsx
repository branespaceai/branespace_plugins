import { Button } from "@brane-uikit";
import { createSignal, For, Show } from "solid-js";
import { setDeformation } from "../document/compound";
import type { LoftNode } from "../document/nodes";
import type { DocumentSession, Gesture } from "../app/session";
import { FLAT_SCALE, FLAT_TWIST, type Curve } from "../geometry/shapes/loft";
import { Spinner } from "../panel/Spinner";
import { FloatingWindow } from "./FloatingWindow";

const WIDTH = 320, HEIGHT = 160, PAD = 12;
const LABELS = { scale: "Scale", twist: "Twist" } as const;

/**
 * A loft's Scale or Twist deformation curve, as the classic deformation windows showed it: the value along the
 * path from 0 to 100 per cent. Drag a point to move it (one undo step per drag), or select it and type; Insert
 * adds a point after the selected one, and Delete takes an inner point away. The curve runs straight between points.
 */
export function CurveWindow(props: { session: DocumentSession; loft: string; kind: "scale" | "twist"; onClose(): void }) {
  const loft = () => props.session.scene().nodes.find((node): node is LoftNode => node.id === props.loft && node.type === "loft");
  const points = (): Curve => loft()?.deformations[props.kind]?.points ?? (props.kind === "scale" ? FLAT_SCALE : FLAT_TWIST);
  const [selected, setSelected] = createSignal(0);
  const label = `${LABELS[props.kind]} Deformation`;
  const range = () => {
    const values = points().map(([, value]) => value);
    const low = Math.min(...values, props.kind === "scale" ? 0 : -90), high = Math.max(...values, props.kind === "scale" ? 150 : 90);
    return { low, high: high > low ? high : low + 1 };
  };
  const toX = (percent: number) => PAD + (percent / 100) * (WIDTH - 2 * PAD);
  const toY = (value: number) => { const { low, high } = range(); return HEIGHT - PAD - ((value - low) / (high - low)) * (HEIGHT - 2 * PAD); };
  const apply = (next: Curve, what: string) => props.session.apply(`${what} ${label} Point`, (scene) => setDeformation(scene, props.loft, props.kind, { points: next }));
  /** Inner points stay between their neighbours; the ends stay at 0 and 100 per cent. */
  const place = (curve: Curve, index: number, percent: number, value: number): Curve => {
    const low = index === 0 ? 0 : index === curve.length - 1 ? 100 : curve[index - 1]![0];
    const high = index === 0 ? 0 : index === curve.length - 1 ? 100 : curve[index + 1]![0];
    const x = Math.round(Math.min(high, Math.max(low, percent)) * 1000) / 1000;
    return curve.map((point, at) => (at === index ? [x, Math.round(value * 1000) / 1000] as const : point));
  };
  let drag: { gesture: Gesture; index: number; base: Curve; box: DOMRect } | undefined;
  const onDown = (event: PointerEvent, index: number) => {
    event.preventDefault();
    setSelected(index);
    const svg = (event.currentTarget as Element).closest("svg")!;
    drag = { gesture: props.session.gesture(`Move ${label} Point`), index, base: points(), box: svg.getBoundingClientRect() };
    try { svg.setPointerCapture(event.pointerId); } catch { /* not capturable */ }
  };
  const onMove = (event: PointerEvent) => {
    if (!drag) return;
    const { low, high } = range();
    // The plot scales with its window: the pointer is measured in the plot's own units.
    const x = ((event.clientX - drag.box.left) / Math.max(1, drag.box.width)) * WIDTH;
    const y = ((event.clientY - drag.box.top) / Math.max(1, drag.box.height)) * HEIGHT;
    const percent = ((x - PAD) / (WIDTH - 2 * PAD)) * 100;
    const value = low + ((HEIGHT - PAD - y) / (HEIGHT - 2 * PAD)) * (high - low);
    const next = place(drag.base, drag.index, percent, value);
    drag.gesture.update((scene) => setDeformation(scene, props.loft, props.kind, { points: next }));
  };
  const onUp = () => { drag?.gesture.commit(); drag = undefined; };
  /** A drag the browser takes away leaves the curve as it was. */
  const onCancel = () => { drag?.gesture.cancel(); drag = undefined; };
  const point = () => points()[Math.min(selected(), points().length - 1)];
  return <FloatingWindow title={`${label}: ${loft()?.name ?? "Loft"}`} initial={{ x: 200, y: 90 }} class="sb-curve-window" onClose={props.onClose}>
    <Show when={loft()} fallback={<p class="sb-panel-note">The loft is gone.</p>}>
      <svg class="sb-curve-plot" width={WIDTH} height={HEIGHT} viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`${label} curve`}
        onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onCancel}>
        <line class="sb-curve-axis" x1={PAD} x2={WIDTH - PAD} y1={toY(props.kind === "scale" ? 100 : 0)} y2={toY(props.kind === "scale" ? 100 : 0)} />
        <polyline class="sb-curve-line" points={points().map(([x, y]) => `${toX(x)},${toY(y)}`).join(" ")} />
        <For each={points()}>{([x, y], index) =>
          <circle class="sb-curve-point" data-selected={index() === selected() ? "" : undefined} cx={toX(x)} cy={toY(y)} r={5}
            onPointerDown={(event) => onDown(event, index())} />}
        </For>
      </svg>
      <Show when={point()}>{(current) => <>
        <Spinner label="Path %:" value={current()[0]} min={0} max={100} rate={0.5} disabled={selected() === 0 || selected() === points().length - 1}
          onCommit={(percent) => apply(place(points(), selected(), percent, current()[1]), "Move")} />
        <Spinner label={props.kind === "scale" ? "Scale %:" : "Twist °:"} value={current()[1]} min={-1e6} max={1e6} rate={1}
          onCommit={(value) => apply(place(points(), selected(), current()[0], value), "Change")} />
      </>}</Show>
      <div class="sb-stack-actions">
        <Button variant="secondary" size="small" disabled={selected() >= points().length - 1} onClick={() => {
          const curve = points(), index = Math.min(selected(), curve.length - 2);
          const [x0, y0] = curve[index]!, [x1, y1] = curve[index + 1]!;
          apply([...curve.slice(0, index + 1), [(x0 + x1) / 2, (y0 + y1) / 2] as const, ...curve.slice(index + 1)], "Insert");
          setSelected(index + 1);
        }}>Insert</Button>
        <Button variant="secondary" size="small" disabled={selected() === 0 || selected() === points().length - 1} onClick={() => {
          apply(points().filter((_, index) => index !== selected()), "Delete");
          setSelected(Math.max(0, selected() - 1));
        }}>Delete</Button>
        <Button variant="quiet" size="small" onClick={() => { apply(props.kind === "scale" ? FLAT_SCALE : FLAT_TWIST, "Reset"); setSelected(0); }}>Reset</Button>
      </div>
    </Show>
  </FloatingWindow>;
}
