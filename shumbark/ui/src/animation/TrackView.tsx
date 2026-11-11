import { Button } from "@brane-uikit";
import { createSignal, For, onCleanup, onMount, Show } from "solid-js";
import { RANGE_LABELS, RANGE_TYPES, TANGENT_LABELS, TANGENTS, valueNumbers, type RangeType, type Tangent } from "../document/animation";
import type { DocumentSession } from "../app/session";
import { deleteKeyRefs, keyAt, keyId, pathId, rangeKey, setKeyTangentsOf, setRangeTypes, trackOf, trackRows, type KeyRef, type TrackPath, type TrackRow } from "./tracks";
import { Choice } from "../dialogs/Choice";
import { FloatingWindow } from "../dialogs/FloatingWindow";
import { CurveEditor, curvesOf } from "./CurveEditor";
import { DopeSheet, type KeyTool, type SelectMode } from "./DopeSheet";
import { along, at, fit, marks, pan, zoom, type Span } from "./editGeometry";
import { KeyInfo } from "./KeyInfo";
import { Tip } from "../chrome/Tip";

const ROW = 20;
const RULER = 22;
type Mode = "keys" | "curves";

/** Keys named by their tracks and frames only, each once. */
const wholeKeys = (refs: readonly KeyRef[]): KeyRef[] => [...new Map(refs.map((ref) => {
  const key = { path: ref.path, frame: ref.frame };
  return [keyId(key), key] as const;
})).values()];

/**
 * Track View, a simple version of the classic one: the animated objects and their tracks on the left, and on
 * the right a dope sheet of their keys or the function curves of the chosen tracks, under a time ruler that
 * moves the current frame. The toolbar sets the selected keys' tangents, opens Key Info, deletes keys and
 * zooms to fit; Delete deletes the selected keys too. Every edit is an undo step of its own.
 */
export function TrackView(props: {
  session: DocumentSession;
  /** The Studio's undo and redo, which first drop a creation or a drag under way. */
  undo?(): void;
  redo?(): void;
  onClose(): void;
}) {
  const { session } = props;
  const [mode, setMode] = createSignal<Mode>("keys");
  const [tool, setTool] = createSignal<KeyTool>("move");
  const [selectedOnly, setSelectedOnly] = createSignal(false);
  const [collapsed, setCollapsed] = createSignal<ReadonlySet<string>>(new Set());
  const [chosen, setChosen] = createSignal<ReadonlySet<string>>(new Set());
  const [keys, setKeys] = createSignal<readonly KeyRef[]>([]);
  const [info, setInfo] = createSignal<KeyRef>();
  const [status, setStatus] = createSignal("");
  const time = () => session.stored().time;
  const [span, setSpan] = createSignal<Span>(fit(time().start, time().end, 0.03));
  const [values, setValues] = createSignal<Span>({ from: -100, to: 100 });
  const [size, setSize] = createSignal({ width: 640, height: 300 });
  let edit!: HTMLDivElement;
  let content!: HTMLDivElement;
  let main!: HTMLDivElement;
  onMount(() => {
    // Pressing a key or a curve leaves the focus where it was, outside the window, where Delete would delete
    // objects; the window takes the focus instead, so that its own keys reach it.
    const take = () => { if (!content.contains(document.activeElement)) main.focus({ preventScroll: true }); };
    content.addEventListener("pointerdown", take, true);
    onCleanup(() => content.removeEventListener("pointerdown", take, true));
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setSize({ width: Math.max(80, Math.floor(entry.contentRect.width)), height: Math.max(80, Math.floor(entry.contentRect.height) - RULER) });
    });
    observer.observe(edit);
    onCleanup(() => observer.disconnect());
  });

  const rows = () => trackRows(session.scene(), selectedOnly() ? new Set(session.selection()) : undefined);
  const visible = () => rows().filter((row) => !row.within.some((id) => collapsed().has(id)) && (!row.path || !collapsed().has(row.node)));
  /** The selection, without keys that undo or an edit took away. */
  const live = () => keys().filter((ref) => keyAt(session.scene(), ref));
  const shownPaths = () => {
    const tracks = visible().filter((row) => row.path && (chosen().has(row.id) || chosen().has(row.node)));
    return (tracks.length ? tracks : visible().filter((row) => row.path)).map((row) => row.path!);
  };
  const select = (refs: readonly KeyRef[], how: SelectMode) => {
    if (how === "replace") return setKeys(refs);
    const current = new Map(keys().map((ref) => [keyId(ref), ref]));
    for (const ref of refs) {
      if (how === "toggle" && current.has(keyId(ref))) current.delete(keyId(ref));
      else current.set(keyId(ref), ref);
    }
    setKeys([...current.values()]);
  };
  /** The selection as the other mode names it: whole keys in the dope sheet, numbers of keys among the curves. */
  const switchMode = (next: Mode) => {
    if (next === mode()) return;
    if (next === "keys") setKeys(wholeKeys(live()));
    else {
      setKeys(live().flatMap((ref) => {
        if (ref.component !== undefined) return [ref];
        const found = keyAt(session.scene(), ref);
        const numbers = found && valueNumbers(found.track[found.index]!.value);
        return numbers ? numbers.map((_, component) => ({ ...ref, component })) : [];
      }));
      zoomExtents();
    }
    setMode(next);
  };
  const zoomExtents = () => {
    const frames = visible().flatMap((row) => row.frames);
    setSpan(frames.length ? fit(Math.min(...frames), Math.max(...frames), 0.06) : fit(time().start, time().end, 0.03));
    const numbers = curvesOf(session.scene(), shownPaths()).flatMap((curve) => (trackOf(curve.node, curve.path) ?? []).map((key) => valueNumbers(key.value)?.[curve.component] ?? 0));
    if (numbers.length) setValues(fit(Math.min(...numbers), Math.max(...numbers), 0.12));
  };
  const setTangents = (tangent: Tangent) => {
    const refs = wholeKeys(live());
    if (refs.length === 0) return setStatus("Select keys to set their tangents.");
    session.apply(`${TANGENT_LABELS[tangent]} Tangents`, (scene) => setKeyTangentsOf(scene, refs, tangent, "both", session.frame()));
    setStatus(`${TANGENT_LABELS[tangent]} tangents on ${refs.length} key${refs.length === 1 ? "" : "s"}.`);
  };
  const remove = () => {
    const refs = wholeKeys(live());
    if (refs.length === 0) return setStatus("Select keys to delete.");
    session.apply(refs.length === 1 ? "Delete Key" : "Delete Keys", (scene) => deleteKeyRefs(scene, refs, session.frame()));
    setKeys([]);
    setStatus(`Deleted ${refs.length} key${refs.length === 1 ? "" : "s"}.`);
  };
  /** The tracks out-of-range types apply to: those chosen in the tree, else those of the selected keys. */
  const rangeTracks = (): TrackPath[] => {
    const chosenTracks = visible().filter((row) => row.path && chosen().has(row.id)).map((row) => row.path!);
    const paths = chosenTracks.length ? chosenTracks : live().map((ref) => ref.path);
    return [...new Map(paths.map((path) => [pathId(path), path])).values()];
  };
  const [ranging, setRanging] = createSignal(false);
  const rangeOf = (side: 0 | 1): RangeType => {
    const path = rangeTracks()[0];
    const node = path && session.scene().nodes.find((item) => item.id === path.node);
    return (node && node.type !== "foreign" ? node.animation?.ranges?.[rangeKey(path)]?.[side] : undefined) ?? "constant";
  };
  const setRange = (side: 0 | 1, type: RangeType) => {
    const paths = rangeTracks();
    if (paths.length === 0) return setStatus("Choose tracks in the list, or select keys, to set what they do out of range.");
    const pair: [RangeType, RangeType] = side === 0 ? [type, rangeOf(1)] : [rangeOf(0), type];
    session.apply("Out-of-Range Types", (scene) => setRangeTypes(scene, paths, pair[0], pair[1]));
    setStatus(`${RANGE_LABELS[pair[0]]} before, ${RANGE_LABELS[pair[1]]} after, on ${paths.length} track${paths.length === 1 ? "" : "s"}.`);
  };
  const RANGE_OPTIONS = RANGE_TYPES.map((value) => ({ value, label: RANGE_LABELS[value] }));
  const openInfo = () => {
    const first = live()[0];
    if (!first) return setStatus("Select a key to see its Key Info.");
    setInfo({ path: first.path, frame: first.frame });
  };
  const toggleRow = (row: TrackRow, event: MouseEvent) => {
    const next = new Set(event.ctrlKey || event.metaKey ? chosen() : []);
    if (next.has(row.id) && (event.ctrlKey || event.metaKey)) next.delete(row.id); else next.add(row.id);
    setChosen(next);
  };
  const collapse = (node: string) => setCollapsed((current) => {
    const next = new Set(current);
    if (next.has(node)) next.delete(node); else next.add(node);
    return next;
  });

  // The Studio's own keys stay out of floating windows, so Track View takes undo, redo and Delete itself.
  const onKeys = (event: KeyboardEvent) => {
    if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) return;
    const modifier = event.metaKey || event.ctrlKey;
    let handled = true;
    const undo = () => (props.undo ? props.undo() : session.undo()), redo = () => (props.redo ? props.redo() : session.redo());
    if (modifier && event.code === "KeyZ") { if (event.shiftKey) redo(); else undo(); }
    else if (modifier && event.code === "KeyY") redo();
    else if (!modifier && (event.key === "Delete" || event.key === "Backspace")) remove();
    else handled = false;
    if (handled) { event.preventDefault(); event.stopPropagation(); }
  };

  let scrubbing: number | undefined;
  const scrub = (event: PointerEvent, svg: SVGSVGElement) => {
    const box = svg.getBoundingClientRect();
    session.setFrame(Math.round(at(event.clientX - box.left, span(), size().width)));
  };

  return <>
    <FloatingWindow title="Track View" initial={{ x: 24, y: 56 }} class="sb-track-view" onClose={props.onClose}>
      <div class="sb-track-content" ref={content} onKeyDown={onKeys}>
      <div class="sb-track-toolbar" role="toolbar" aria-label="Track View">
        <div class="sb-choice-buttons" role="group" aria-label="Edit">
          <button type="button" class="sb-choice-button" aria-pressed={mode() === "keys"} onClick={() => switchMode("keys")}>Dope Sheet</button>
          <button type="button" class="sb-choice-button" aria-pressed={mode() === "curves"} onClick={() => switchMode("curves")}>Function Curves</button>
        </div>
        <Show when={mode() === "keys"}>
          <div class="sb-choice-buttons" role="group" aria-label="Key tool">
            <Tip as="button" type="button" class="sb-choice-button" aria-pressed={tool() === "move"} onClick={() => setTool("move")} tip="Drag keys to move them; Shift copies">Move Keys</Tip>
            <Tip as="button" type="button" class="sb-choice-button" aria-pressed={tool() === "scale"} onClick={() => setTool("scale")} tip="Drag keys to scale their times about the current frame">Scale Keys</Tip>
          </div>
        </Show>
        <div class="sb-choice-buttons" role="group" aria-label="Tangents of the selected keys">
          <For each={TANGENTS}>{(tangent) =>
            <Tip as="button" type="button" class="sb-choice-button" tip={`${TANGENT_LABELS[tangent]} In and Out tangents`} onClick={() => setTangents(tangent)}>{TANGENT_LABELS[tangent]}</Tip>}
          </For>
        </div>
        <Button variant="secondary" size="small" onClick={openInfo}>Key Info…</Button>
        <Button variant="secondary" size="small" onClick={remove}>Delete</Button>
        <Button variant="secondary" size="small" onClick={zoomExtents}>Zoom Extents</Button>
        <Tip as={Button} variant="secondary" size="small" aria-pressed={ranging()} onClick={() => setRanging(!ranging())}
          tip="What the chosen tracks do before their first key and after their last">Out-of-Range Types</Tip>
        <label class="sb-check"><input type="checkbox" checked={selectedOnly()} onChange={(event) => setSelectedOnly(event.currentTarget.checked)} /><span>Selected objects only</span></label>
      </div>
      <Show when={ranging()}>
        <div class="sb-track-toolbar sb-track-ranges" role="group" aria-label="Out-of-range types">
          <span>Before:</span><Choice label="Before the first key" options={RANGE_OPTIONS} value={rangeOf(0)} onChange={(value) => setRange(0, value as RangeType)} />
          <span>After:</span><Choice label="After the last key" options={RANGE_OPTIONS} value={rangeOf(1)} onChange={(value) => setRange(1, value as RangeType)} />
        </div>
      </Show>
      <div class="sb-track-main" tabindex="-1" ref={main}>
        <div class="sb-track-tree" role="tree" aria-label="Tracks">
          <div class="sb-track-head" style={{ height: `${RULER}px` }}>Tracks</div>
          <Show when={visible().length > 0} fallback={<p class="sb-panel-note">No keys yet. Turn on Auto Key (N), go to a frame and change something to key it.</p>}>
            <For each={visible()}>{(row) =>
              <div class="sb-track-row" role="treeitem" style={{ height: `${ROW}px`, "padding-inline-start": `${6 + row.within.length * 12}px` }} data-object={row.path ? undefined : ""}
                aria-selected={chosen().has(row.id)} aria-expanded={row.path ? undefined : !collapsed().has(row.node)} onClick={(event) => toggleRow(row, event)}>
                <Show when={!row.path} fallback={<span class="sb-track-indent" />}>
                  <button type="button" class="sb-track-toggle" aria-label={collapsed().has(row.node) ? `Expand ${row.label}` : `Collapse ${row.label}`}
                    onClick={(event) => { event.stopPropagation(); collapse(row.node); }}>{collapsed().has(row.node) ? "▸" : "▾"}</button>
                </Show>
                <span class="sb-track-label">{row.label}</span>
              </div>}
            </For>
          </Show>
        </div>
        <div class="sb-track-edit" ref={edit}>
          <svg class="sb-track-ruler" width={size().width} height={RULER} role="slider" aria-label="Track View time ruler"
            aria-valuemin={time().start} aria-valuemax={time().end} aria-valuenow={session.frame()}
            onPointerDown={(event) => { if (event.button !== 0) return; scrubbing = event.pointerId; try { event.currentTarget.setPointerCapture(event.pointerId); } catch { /* not capturable */ } scrub(event, event.currentTarget); }}
            onPointerMove={(event) => { if (scrubbing === event.pointerId) scrub(event, event.currentTarget); }}
            onPointerUp={(event) => { if (scrubbing === event.pointerId) scrubbing = undefined; }}
            onWheel={(event) => { event.preventDefault(); setSpan((current) => pan(current, ((event.deltaX || event.deltaY) / Math.max(1, size().width)) * (current.to - current.from))); }}>
            <For each={marks(span(), Math.max(2, Math.round(size().width / 70)), true)}>{(frame) =>
              <g class="sb-track-tick">
                <line x1={along(frame, span(), size().width)} x2={along(frame, span(), size().width)} y1={RULER - 6} y2={RULER} />
                <text x={along(frame, span(), size().width) + 3} y={RULER - 8}>{frame}</text>
              </g>}
            </For>
            <rect class="sb-track-ruler-now" x={along(session.frame(), span(), size().width) - 1} y="0" width="2" height={RULER} />
          </svg>
          <Show when={mode() === "keys"} fallback={
            <CurveEditor session={session} paths={shownPaths()} span={span()} values={values()} width={size().width} height={size().height}
              selected={live()} onSelect={select}
              onZoom={(frame, value, factor, valuesOnly) => {
                if (!valuesOnly) setSpan((current) => zoom(current, frame, factor));
                setValues((current) => zoom(current, value, factor));
              }} />}>
            <DopeSheet session={session} rows={visible()} span={span()} width={size().width} rowHeight={ROW} selected={live()} tool={tool()}
              onSelect={select} onZoom={(frame, factor) => setSpan((current) => zoom(current, frame, factor))} />
          </Show>
        </div>
      </div>
      <p class="sb-track-status" role="status">{status() || `${wholeKeys(live()).length} key${wholeKeys(live()).length === 1 ? "" : "s"} selected. Drag keys to move them; Key Info shows one key in full.`}</p>
      </div>
    </FloatingWindow>
    <Show when={info()}>{(target) =>
      <KeyInfo session={session} target={target()} onTarget={(ref) => { setInfo(ref); setKeys([ref]); }} onClose={() => setInfo(undefined)} />}
    </Show>
  </>;
}

