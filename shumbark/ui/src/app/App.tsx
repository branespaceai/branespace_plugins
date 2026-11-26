import { createEffect, createMemo, createSignal, Match, on, onCleanup, onMount, Show, Switch } from "solid-js";
import { createPlayback } from "../animation/playback";
import { frameCanvas, frameFileName, renderSequence, type RenderedFrame, type SequenceRenderer } from "../animation/sequence";
import { encodeWebm } from "../animation/video";
import { zipStored } from "../animation/zip";
import { TimeBar } from "../animation/TimeBar";
import { TimeConfigDialog } from "../animation/TimeConfigDialog";
import { TrackView } from "../animation/TrackView";
import { ComputeClient } from "../platform/compute/client";
import { ExportDialog, ImportDialog, type ExportChoice } from "../dialogs/ExchangeDialogs";
import { GroupDialog } from "../dialogs/GroupDialog";
import { CurveWindow } from "../dialogs/CurveWindow";
import { AboutDialog, DiscardDialog, ShortcutsDialog, SystemCheckDialog, type InfoRow } from "../dialogs/InfoDialogs";
import { MaterialEditor } from "../dialogs/MaterialEditor";
import { UnwrapEditor } from "../dialogs/UnwrapEditor";
import { EnvironmentDialog, FrameBuffer, RenderSetupDialog } from "../dialogs/RenderDialogs";
import { readHdr } from "../textures/hdr";
import { ProfileError, readProfile } from "../textures/ies";
import { ImageError } from "../textures/images";
import { SceneSettingsDialog } from "../dialogs/SceneSettingsDialog";
import { SelectByNameDialog } from "../dialogs/SelectByNameDialog";
import {
  AlignDialog, ArrayDialog, CloneOptionsDialog, MirrorDialog, NamedSelectionsDialog, SnapshotDialog, SpacingDialog,
  type ArraySettings, type MirrorSettings, type SpacingSettings,
} from "../dialogs/ToolDialogs";
import { addNode, geometry, removeSelectionSet, setEnvironment, setRenderSettings, setSelectionSet, setSettings, type CloneMode } from "../document/edits";
import { deleteKeys, keyFramesOf, setTime } from "../document/keying";
import { isGeometry, isObject, isShapeNode, nextNodeId, nextNodeName, type CameraNode, type ObjectNode, type Vec3 } from "../document/nodes";
import { CAMERA_PREFIX, GROUP_PREFIX, LIGHT_LABELS } from "../document/lights";
import { formatLength, renderFrames, type RenderSettings, type Scene } from "../document/scene";
import { DocumentSession } from "./session";
import { ApplyChangesWindow } from "../changes/ApplyChangesWindow";
import { EXPORT_FORMATS, exportBlob, exportText, gatherExport, MAX_CLIPBOARD_CHARACTERS, readModel } from "../files/exchange/formats";
import { ExchangeError, placeModel, type ImportedModel, type ImportOptions } from "../files/exchange/model";
import { PRIMITIVES } from "../geometry/objects/primitives";
import { PARTICLE_TYPES } from "../geometry/particles/systems";
import { WARP_TYPES } from "../geometry/particles/warps";
import { SHAPES } from "../geometry/shapes/parametric";
import { followHostAppearance } from "../platform/host/appearance";
import { AgentPreview } from "../changes/AgentPreview";
import { COMPUTE_WORKER_RESOURCE, conversationOpener, hostView, readyHost, type BraneView } from "../platform/host/view";
import { CommandPanel, type PanelTab } from "../panel/CommandPanel";
import { pngOf, RenderError, renderImage, type RenderResult } from "../render/render";
import { PathTracer, startTrace, type PathTrace, type TraceProgress } from "../render/trace";
import { cameraParamsFor, cameraPlacement, cameraView } from "../viewports/cameraViews";
import { isGroupHead, openMembers, selectionUnits, unitOf } from "../hierarchy/groups";
import { alignNodes, arrayNodes, mirrorNodes, snapshotNodes, spaceNodes, transformCenter, type AlignSpec } from "../hierarchy/arrange";
import { ancestorsOf, descendantsOf, inWorld, nodeById, parentOf, treeOrder } from "../hierarchy/links";
import { sceneBounds, zoomExtents } from "../viewports/extents";
import type { SlotRect } from "../viewports/layout";
import type { RendererInfo } from "../viewports/renderer";
import { ViewportArea, type DragTool } from "../viewports/ViewportArea";
import { ToolBox, TopBars } from "../chrome/Toolbars";
import { navigationGestures, shelfTabs, statusLineGroups, toolBoxGroups, type ToolActions, type ToolState } from "../chrome/bars";
import { offeredModifiers } from "../document/stack";
import {
  changeViewType, DEFAULT_SLOTS, homeDisplay, homeView, pathTraced, VIEW_LABELS, viewType, withDisplay, withShading, type ViewDisplay, type ViewState, type ViewType,
} from "../viewports/views";
import { createCameraSlots } from "./cameraSlots";
import { copyText } from "./clipboard";
import { createEditing, type MainTool } from "./editing";
import { IDLE_TOOL, type CloneRequest } from "../interaction/tools";
import type { Constraint } from "../interaction/constraints";
import { commandFor, isMacPlatform, keyCode, shortcutLabel, type Command } from "./keys";
import { MenuBar } from "../chrome/MenuBar";
import { createMaterialSlots } from "./materialSlots";
import { BARS, studioMenus, type Bar, type MenuActions, type MenuState } from "../chrome/menus";
import { StatusBar } from "../chrome/StatusBar";
import { Splitter } from "../chrome/Splitter";
import { runSystemCheck } from "./systemCheck";
import { PRODUCT_NAME, VERSION } from "./version";

type Dialog = { kind: "scene" | "names" | "system" | "shortcuts" | "about" | "environment" | "render_setup" | "export" | "time" | "group" }
  | { kind: "discard"; then: () => void } | { kind: "import"; name: string; model: ImportedModel };
/** A Tools menu dialog's preview: a gesture that OK keeps, the clones it made then selected, and Cancel drops. */
interface Preview {
  readonly ids: readonly string[];
  readonly center: Vec3;
  show(edit: (scene: Scene) => { scene: Scene; ids?: readonly string[] } | Scene): void;
  keep(): void;
  drop(): void;
}
type ToolDialog = { kind: "clone"; request: CloneRequest } | { kind: "snapshot" | "named_sets" }
  | { kind: "mirror" | "array"; preview: Preview } | { kind: "align" | "spacing"; preview: Preview; other: string };
const GENERATOR = `${PRODUCT_NAME} ${VERSION}`;
const LOOKING_COMMANDS: ReadonlySet<Command> = new Set<Command>([
  "toggle_wireframe", "toggle_edged_faces", "toggle_maximize", "toggle_grid", "zoom_extents_all", "play", "previous_frame", "next_frame", "go_to_start", "go_to_end",
]);

const homeViews = (scene: Scene, types: readonly ViewType[] = DEFAULT_SLOTS) => types.map((type) => homeView(type, scene.grid));

/** How lists name an object's kind. */
/** The Command Panel's width as the Studio opens, and the least its splitter leaves it. */
const PANEL_WIDTH = 228;
const MIN_PANEL_WIDTH = 180;

function kindLabel(node: ObjectNode): string {
  if (node.type === "mesh") return "Editable Mesh";
  if (node.type === "spline") return "Editable Spline";
  if (node.type === "loft") return "Loft";
  if (node.type === "boolean") return "Boolean";
  if (node.type === "shape") return SHAPES[node.kind].label;
  if (node.type === "light") return LIGHT_LABELS[node.kind];
  if (node.type === "camera") return "Camera";
  if (node.type === "dummy") return "Dummy";
  if (node.type === "target") return "Target";
  if (node.type === "bone") return "Bone";
  if (node.type === "particles") return PARTICLE_TYPES[node.kind].label;
  if (node.type === "warp") return WARP_TYPES[node.kind].label;
  if (node.type === "group") return "Group";
  return PRIMITIVES[node.kind].label;
}

function isTypingTarget(target: EventTarget | null, command: Command): boolean {
  if (!(target instanceof Element)) return false;
  if (target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))) return true;
  // Menus, listboxes and dialogs handle their own keys (type-ahead, arrows, Escape). A floating window, which
  // leaves the Studio in use, lets undo and redo through: what is done in it is undone like anything else.
  const owner = target.closest('[role="menu"],[role="listbox"],[role="dialog"],[role="alertdialog"]');
  return owner !== null && !(owner.getAttribute("aria-modal") === "false" && (command === "undo" || command === "redo"));
}

/** Shumbark Studio 3D: the main menu and tools, four viewports, the Command Panel and the status bar. */
export function App(props: { view?: BraneView }) {
  const view = props.view ?? hostView();
  const compute = new ComputeClient(view?.workerAccess ? async () => {
    const ready = await readyHost(view);
    if (!ready) throw new Error("Branespace is not connected.");
    return ready.createWorker(COMPUTE_WORKER_RESOURCE);
  } : undefined);
  const session = new DocumentSession(compute);
  const mac = isMacPlatform(navigator.platform ?? "");
  const [connected, setConnected] = createSignal<BraneView>();
  const [views, setViews] = createSignal<ViewState[]>(homeViews(session.scene()));
  const [displays, setDisplays] = createSignal<ViewDisplay[]>(DEFAULT_SLOTS.map(homeDisplay));
  const [active, setActive] = createSignal(3);
  const [maximized, setMaximized] = createSignal<number>();
  const [gridVisible, setGridVisible] = createSignal(true);
  const [tool, setTool] = createSignal<DragTool>("select");
  const [bars, setBars] = createSignal<Readonly<Record<Bar, boolean>>>({ status_line: true, shelf: true, tool_box: true, command_panel: true });
  /** What the help line says while the pointer rests on a toolbar button. */
  const [help, setHelp] = createSignal<string>();
  const [dialog, setDialog] = createSignal<Dialog>();
  const [notice, setNotice] = createSignal<string | undefined>(view ? "Connecting to Branespace…" : undefined);
  const [panelTab, setPanelTab] = createSignal<PanelTab>("create");
  const [panelWidth, setPanelWidth] = createSignal(PANEL_WIDTH);
  // A frame that grows smaller takes the Command Panel's width down with it, as far as its splitter lets it go.
  const fitPanel = () => setPanelWidth((width) => Math.max(MIN_PANEL_WIDTH, Math.min(width, window.innerWidth - 400)));
  window.addEventListener("resize", fitPanel);
  onCleanup(() => window.removeEventListener("resize", fitPanel));
  const [toolDialog, setToolDialog] = createSignal<ToolDialog>();
  const [cloneMode, setCloneMode] = createSignal<CloneMode>("copy");
  const editing = createEditing(session, setNotice, { cloneOptions: (request) => setToolDialog({ kind: "clone", request }) });
  const [mirror, setMirror] = createSignal<MirrorSettings>({ axis: "x", offset: 0, clone: "none" });
  const [array, setArray] = createSignal<ArraySettings>({ move: [0, 0, 0], rotate: [0, 0, 0], scale: [100, 100, 100], counts: [10, 1, 1], rows: [[0, 0, 0], [0, 0, 0]], mode: "copy" });
  const [align, setAlign] = createSignal<AlignSpec>({ position: [true, true, true], current: "center", target: "center", orientation: [false, false, false], scale: [false, false, false] });
  const [spacing, setSpacing] = createSignal<SpacingSettings>({ count: 5, follow: false, mode: "copy" });
  /** Opens a previewing Tools dialog on the selection; its gesture is the dialog's until OK or Cancel. */
  const previewing = (label: string): Preview | undefined => {
    editing.interrupt();
    const ids = session.selection();
    if (ids.length === 0) return undefined;
    const scene = session.scene();
    const units = selectionUnits(scene, ids);
    const center = transformCenter(scene, units, sceneBounds(scene, new Set(ids)));
    const gesture = session.gesture(`${label} ${units.length === 1 ? nodeById(scene, units[0]!)?.name ?? "Object" : `${units.length} Objects`}`, ids);
    let made: readonly string[] = ids;
    return {
      ids, center,
      show: (edit) => gesture.update((base) => { const result = edit(base); if ("nodes" in result) return result; made = result.ids?.length ? result.ids : ids; return result.scene; }),
      keep: () => { gesture.commit(); session.select(made); setToolDialog(undefined); },
      drop: () => { gesture.cancel(); setToolDialog(undefined); },
    };
  };
  /** An object's own bounds (a group's, its members'), for Align. */
  const boundsOf = (scene: Scene, id: string) => sceneBounds(scene, new Set(isGroupHead(nodeById(scene, id)) ? [id, ...descendantsOf(scene, id)] : [id]));
  const playback = createPlayback(session);
  onCleanup(playback.stop);
  const selectionKeys = () => keyFramesOf(session.stored(), session.selection());
  const choose = (next: MainTool) => {
    editing.choose(next);
    if (next.kind === "create") setPanelTab("create");
  };
  let renderer: RendererInfo | undefined;
  // Width over height per slot, kept from the last layout that showed it (a maximized view hides the others).
  const [aspects, setAspects] = createSignal<readonly number[]>(DEFAULT_SLOTS.map(() => 1));
  const onLayout = (rects: readonly SlotRect[]) => {
    const next = [...aspects()];
    for (const rect of rects) if (rect.height > 0) next[rect.slot] = rect.width / rect.height;
    if (next.some((aspect, slot) => aspect !== aspects()[slot])) setAspects(next);
  };
  const cameras = createCameraSlots(session, views, aspects, (slot, state) => setView(slot, state));
  const materials = createMaterialSlots(session, setNotice);
  const [materialEditor, setMaterialEditor] = createSignal(false);
  const [trackView, setTrackView] = createSignal(false);
  const [changes, setChanges] = createSignal(false);
  /** The loft deformation curve open in its window, if any. */
  const [curve, setCurve] = createSignal<{ loft: string; kind: "scale" | "twist" }>();
  const [unwrap, setUnwrap] = createSignal<{ node: string; modifier: string }>();
  /** The objects Edit UVWs shows checkered in the viewports. */
  const [checkered, setCheckered] = createSignal<ReadonlySet<string>>(new Set());
  const setChecker = (id: string, on: boolean) => setCheckered((set) => {
    if (set.has(id) === on) return set;
    const next = new Set(set);
    if (on) next.add(id); else next.delete(id);
    return next;
  });
  /**
   * The windows that edit one object, named by its id, close with each new or opened document, whose objects get
   * the same ids again, and when their object leaves the scene; the Modify panel's stack entries start afresh too.
   */
  const forgetDocument = () => { setUnwrap(undefined); setCheckered(new Set<string>()); setCurve(undefined); editing.stack.reset(); };
  createEffect(() => {
    const scene = session.scene(), open = unwrap(), loft = curve();
    const edited = open && nodeById(scene, open.node);
    if (open && !(edited && isGeometry(edited) && edited.modifiers.some((entry) => entry.id === open.modifier))) setUnwrap(undefined);
    if (loft && nodeById(scene, loft.loft)?.type !== "loft") setCurve(undefined);
  });
  /** The last rendering; a rendered range also keeps its frames as PNGs and which of them shows. */
  const [rendering, setRendering] = createSignal<{
    result: RenderResult; label: string; frames?: readonly RenderedFrame[]; total?: number; running?: boolean; shown?: number; trace?: TraceProgress;
  }>();
  let stopSequence = false;
  let tracing: PathTrace | undefined;
  /** A scanline render or a range under way, from Render until it ends: one at a time. */
  let busy = false;
  const [frameOpen, setFrameOpen] = createSignal(false);
  /** Whether a path traced render or a range traces, which a Path Traced viewport waits for. */
  const rendered = () => { const current = rendering(); return current?.running === true || (current?.trace !== undefined && current.trace.phase !== "done"); };
  const sceneCameras = () => session.scene().nodes.filter((node): node is CameraNode => node.type === "camera");
  const viewLabel = (slot: number) => cameras.cameraOf(slot)?.name ?? VIEW_LABELS[viewType(cameras.shown()[slot]!)];

  // A new document message replaces any viewport hint.
  createEffect(on(session.status, () => setNotice(undefined), { defer: true }));

  const resetViews = () => {
    cameras.releaseAll();
    setViews(views().map((state) => homeView(viewType(state), session.scene().grid)));
  };
  const setView = (slot: number, state: ViewState) => setViews((list) => list.map((item, index) => (index === slot ? state : item)));
  const setDisplay = (slot: number, display: ViewDisplay) => setDisplays((list) => withDisplay(list, slot, display));
  const activeDisplay = () => displays()[active()] ?? homeDisplay(viewType(views()[active()]!));
  /** Another view type for a viewport; one looking through a camera keeps what the camera saw. */
  const changeView = (slot: number, type: ViewType) => setView(slot, changeViewType(cameras.release(slot) ?? views()[slot]!, type));
  const failed = (error: unknown) => setNotice(error instanceof RenderError ? error.message : "The render did not complete.");
  /** Environment's Choose Picture: an .hdr file through the Branespace dialog, or undefined with the reason shown. */
  const chooseHdri = async () => {
    const file = await session.chooseFile({ prompt: "Choose an HDRI picture in the Branespace dialog…", cancelled: "Choosing a picture cancelled." });
    if (!file) return undefined;
    try {
      const image = await readHdr(file.name, file.blob);
      setNotice(`${image.name} is ready; Apply shows it behind the objects.`);
      return image;
    } catch (error) {
      setNotice(`Could not use ${file.name}. ${error instanceof ImageError ? error.message : "The picture could not be read."}`);
      return undefined;
    }
  };
  /** Light Profile's Choose Profile: an IES file through the Branespace dialog, or undefined with the reason shown. */
  const chooseProfile = async () => {
    const file = await session.chooseFile({ prompt: "Choose an IES light profile in the Branespace dialog…", cancelled: "Choosing a profile cancelled." });
    if (!file) return undefined;
    try {
      const profile = await readProfile(file.name, file.blob);
      setNotice(`${profile.name} now shapes the light in renders.`);
      return profile;
    } catch (error) {
      setNotice(`Could not use ${file.name}. ${error instanceof ProfileError ? error.message : "The profile could not be read."}`);
      return undefined;
    }
  };
  const render = () => {
    editing.interrupt();
    playback.stop();
    if (rendering()?.running || busy) return setNotice("A rendering is in progress; cancel it in the Rendered Frame window first.");
    const slot = active();
    const state = cameras.shown()[slot]!;
    const label = viewLabel(slot);
    const settings = session.scene().render;
    tracing?.stop();
    if (settings.timeOutput !== "single") return renderRange(slot, state, label, settings.renderer === "path_tracer");
    if (settings.renderer === "path_tracer") return traceRender(slot, state, label, settings);
    setNotice(`Rendering ${label}…`);
    busy = true;
    // A frame first, so the status shows before the render holds the page.
    requestAnimationFrame(() => setTimeout(() => {
      void renderImage(session.scene(), state, aspects()[slot] ?? 1, settings).then((result) => {
        setRendering({ result, label });
        setFrameOpen(true);
        setNotice(`Rendered ${label} at ${result.width} × ${result.height} pixels.`);
      }, failed).finally(() => { busy = false; });
    }, 0));
  };
  /** Path traces the active viewport, the picture refining in the Rendered Frame window until Stop or the window closes. */
  const traceRender = (slot: number, state: ViewState, label: string, settings: RenderSettings) => {
    setNotice(`Path tracing ${label}…`);
    const run = startTrace({
      scene: session.scene(), view: state, viewportAspect: aspects()[slot] ?? 1, settings, compute,
      onProgress: (trace) => setRendering((current) => (current?.result.canvas === run.canvas ? { ...current, trace } : current)),
    });
    tracing = run;
    setRendering({
      result: { canvas: run.canvas, width: settings.width, height: settings.height, milliseconds: 0, supersample: 1, transparent: settings.transparent },
      label, trace: { phase: "preparing", samples: 0, target: settings.samples, seconds: 0 },
    });
    setFrameOpen(true);
    const ended = () => { if (tracing === run) tracing = undefined; };
    void run.done.then((result) => {
      ended();
      setRendering((current) => (current?.result.canvas === run.canvas ? { ...current, result } : current));
      setNotice(`Path traced ${label}: ${result.samples ?? 0} samples a pixel in ${(result.milliseconds / 1000).toFixed(1)} s.`);
    }, (error: unknown) => {
      ended();
      setRendering((current) => (current?.result.canvas === run.canvas && current.trace ? { ...current, trace: { ...current.trace, phase: "done" } } : current));
      failed(error);
    });
  };
  /** The Path Tracer as a sequence's renderer: each frame refines in the Rendered Frame window as it traces. */
  const frameTracer = (label: string, total: number, drawn: readonly RenderedFrame[]): SequenceRenderer => {
    let tracer: PathTracer | undefined;
    return {
      render: (scene, view, viewportAspect, settings, index) => {
        tracer ??= new PathTracer();
        const canvas = document.createElement("canvas");
        canvas.width = settings.width;
        canvas.height = settings.height;
        setRendering({
          result: { canvas, width: settings.width, height: settings.height, milliseconds: 0, supersample: 1, transparent: settings.transparent },
          label, frames: [...drawn], total, running: true, shown: drawn.length, trace: { phase: "preparing", samples: 0, target: settings.samples, seconds: 0 },
        });
        setFrameOpen(true);
        return tracer.trace({
          scene, view, viewportAspect, settings, compute, frame: index,
          onProgress: (trace) => setRendering((current) => (current?.result.canvas === canvas ? { ...current, trace } : current)),
        }, canvas, () => stopSequence);
      },
      dispose: () => tracer?.dispose(),
    };
  };
  /**
   * Renders the frames Render Setup asks for; a viewport looking through a camera follows the camera's keys. The
   * Path Tracer refines each frame in the window until it has its samples or time; Cancel keeps the one under way.
   */
  const renderRange = (slot: number, state: ViewState, label: string, traced: boolean) => {
    const stored = session.stored();
    const frames = renderFrames(stored.render, stored.time, session.frame());
    const camera = cameras.cameraOf(slot)?.id;
    const aspect = aspects()[slot] ?? 1;
    const viewAt = (scene: Scene): ViewState => {
      const node = camera === undefined ? undefined : scene.nodes.find((item) => item.id === camera);
      return node?.type === "camera" ? cameraView(inWorld(scene, node), aspect) : state;
    };
    stopSequence = false;
    busy = true;
    setNotice(`${traced ? "Path tracing" : "Rendering"} ${frames.length} frames of ${label}…`);
    const drawn: RenderedFrame[] = [];
    requestAnimationFrame(() => setTimeout(() => {
      void renderSequence({
        stored, frames, viewAt, viewportAspect: aspect, settings: stored.render, cancelled: () => stopSequence,
        ...(traced ? { renderer: frameTracer(label, frames.length, drawn) } : {}),
        onFrame: (frame, result, index) => {
          drawn.push(frame);
          setRendering({
            result, label, frames: [...drawn], total: frames.length, running: index + 1 < frames.length && !stopSequence, shown: drawn.length - 1,
            ...(traced ? { trace: { phase: "done", samples: result.samples ?? 0, target: stored.render.samples, seconds: result.milliseconds / 1000 } } : {}),
          });
          // Closed while the range ran, the window stays closed.
          if (!stopSequence) setFrameOpen(true);
        },
      }).then((done) => {
        setRendering((current) => current && { ...current, running: false });
        setNotice(stopSequence && done.length < frames.length ? `Rendering stopped after ${done.length} of ${frames.length} frames.`
          : `${traced ? "Path traced" : "Rendered"} ${done.length} frames of ${label}.`);
      }, (error: unknown) => {
        setRendering((current) => current && { ...current, running: false });
        failed(error);
      }).finally(() => { busy = false; });
    }, 0));
  };
  const showFrame = (index: number) => {
    const shown = rendering();
    const frame = shown?.frames?.[index];
    if (!shown || !frame || shown.running) return;
    void frameCanvas(frame.png).then((canvas) => setRendering((current) => (current === shown ? { ...current, result: { ...current.result, canvas }, shown: index } : current)));
  };
  const saveImage = () => {
    const shown = rendering();
    if (!shown) return;
    const frame = shown.frames?.[shown.shown ?? 0];
    if (frame) void session.exportFile(frameFileName(session.exportName(""), frame.frame), "image/png", () => frame.png);
    else void session.exportFile(session.exportName(".png"), "image/png", () => pngOf(shown.result.canvas));
  };
  const saveFrames = () => {
    const frames = rendering()?.frames;
    if (!frames?.length) return;
    const base = session.exportName("");
    void session.exportFile(`${base}_frames.zip`, "application/zip", () => zipStored(frames.map((frame) => ({ name: frameFileName(base, frame.frame), data: frame.png }))));
  };
  const saveVideo = () => {
    const frames = rendering()?.frames;
    if (!frames?.length) return;
    const fps = session.scene().time.fps;
    void session.exportFile(`${session.exportName("")}.webm`, "video/webm",
      () => encodeWebm(frames.map((frame) => frame.png), fps, (done) => setNotice(`Encoding frame ${done} of ${frames.length}…`)));
  };
  const guard = (next: () => void) => {
    editing.interrupt();
    if (session.dirty()) setDialog({ kind: "discard", then: next }); else next();
  };

  const actions: MenuActions = {
    newScene: () => guard(() => { session.newDocument(); resetViews(); forgetDocument(); }),
    open: () => guard(() => { void session.open().then((opened) => { if (opened) { resetViews(); forgetDocument(); } }); }),
    save: () => { void session.save(); },
    saveAs: () => { void session.saveAs(); },
    exportDescription: () => { void session.exportDescription(); },
    applyChanges: () => { editing.interrupt(); playback.stop(); setChanges(true); },
    importModel: () => {
      editing.interrupt();
      void (async () => {
        const file = await session.chooseFile();
        if (!file) return;
        // A moment first, so "Reading…" shows before a large file holds the page; a timer, as hidden pages get no frames.
        await new Promise((resolve) => setTimeout(resolve, 20));
        try {
          setDialog({ kind: "import", name: file.name, model: readModel(file.name, new Uint8Array(await file.blob.arrayBuffer())) });
        } catch (error) {
          setNotice(`Could not import ${file.name}. ${error instanceof ExchangeError ? error.message : "The file could not be read."}`);
        }
      })();
    },
    exportModel: () => { editing.interrupt(); setDialog({ kind: "export" }); },
    sceneSettings: () => setDialog({ kind: "scene" }),
    // Undo during a creation or a drag only drops it.
    undo: () => { if (!editing.interrupt()) session.undo(); },
    redo: () => { if (!editing.pointerTool().engaged()) session.redo(); },
    hold: () => { editing.interrupt(); session.hold(); },
    fetchHeld: () => { editing.interrupt(); session.fetchHeld(); },
    deleteSelection: editing.deleteSelection,
    selectAll: editing.selectAll,
    selectNone: editing.selectNone,
    selectInvert: editing.selectInvert,
    selectByName: () => { editing.interrupt(); setDialog({ kind: "names" }); },
    selectAndLink: () => choose(editing.mainTool().kind === "link" ? { kind: "select" } : { kind: "link" }),
    unlinkSelection: editing.unlinkSelection,
    group: () => { editing.interrupt(); if (session.selection().length > 0) setDialog({ kind: "group" }); },
    ungroup: editing.ungroupSelection,
    openGroup: editing.openSelection,
    closeGroup: editing.closeSelection,
    attach: editing.attachSelection,
    detach: editing.detachSelection,
    explode: editing.explodeSelection,
    cloneSelection: () => {
      editing.interrupt();
      if (session.selection().length > 0) setToolDialog({ kind: "clone", request: { copies: false, finish: (mode) => editing.cloneSelection(mode), cancel: () => undefined } });
    },
    mirror: () => { const preview = previewing("Mirror"); if (preview) setToolDialog({ kind: "mirror", preview }); },
    array: () => { const preview = previewing("Array"); if (preview) setToolDialog({ kind: "array", preview }); },
    align: () => editing.pickForTool("align", (target) => { const preview = previewing("Align"); if (preview) setToolDialog({ kind: "align", preview, other: target }); }),
    snapshot: () => { editing.interrupt(); if (session.selection().length > 0) setToolDialog({ kind: "snapshot" }); },
    spacing: () => editing.pickForTool("spacing", (path) => { const preview = previewing("Spacing Tool"); if (preview) setToolDialog({ kind: "spacing", preview, other: path }); }),
    namedSelections: () => { editing.interrupt(); setToolDialog({ kind: "named_sets" }); },
    hideSelection: editing.hideSelection,
    hideUnselected: editing.hideUnselected,
    unhideAll: editing.unhideAll,
    freezeSelection: editing.freezeSelection,
    unfreezeAll: editing.unfreezeAll,
    create: (kind) => choose(editing.creating() === kind ? { kind: "select" } : { kind: "create", object: kind }),
    convertToMesh: editing.convertToMesh,
    convertToSpline: editing.convertToSpline,
    viewCamera: () => {
      const all = sceneCameras();
      const ids = session.selection();
      const chosen = (ids.length === 1 ? all.find((node) => node.id === ids[0]) : undefined) ?? (all.length === 1 ? all[0] : undefined);
      if (chosen) return cameras.show(active(), chosen.id);
      setNotice(all.length === 0 ? "The scene has no cameras yet; create one under Cameras in the Create panel."
        : "Select the camera to look through, or choose it in the viewport's label menu.");
    },
    cameraFromView: () => {
      editing.interrupt();
      const slot = active();
      const state = cameras.shown()[slot]!;
      if (state.kind !== "perspective") return setNotice("Create Camera From View works in a Perspective viewport.");
      const scene = session.scene();
      const id = nextNodeId(scene.nodes);
      const name = nextNodeName(scene.nodes, CAMERA_PREFIX);
      const node: CameraNode = {
        type: "camera", id, name, params: cameraParamsFor(state, aspects()[slot] ?? 1), transform: cameraPlacement(state),
        hidden: false, frozen: false, extraParams: {}, extra: {},
      };
      session.apply(`Create ${name}`, (current) => addNode(current, node), [id]);
      cameras.show(slot, id);
    },
    materialEditor: () => setMaterialEditor((open) => !open),
    removeMaterial: () => { editing.interrupt(); materials.removeFromSelection(); },
    render,
    renderSetup: () => { editing.interrupt(); setDialog({ kind: "render_setup" }); },
    showLastRendering: () => { if (rendering()) setFrameOpen(true); },
    environment: () => { editing.interrupt(); setDialog({ kind: "environment" }); },
    openConversation: () => conversationOpener(connected())?.(),
    toggleMaximize: () => setMaximized((current) => (current === undefined ? active() : undefined)),
    toggleGrid: () => setGridVisible((visible) => !visible),
    // An empty scene's extents are the home grid.
    zoomExtentsAll: () => {
      const bounds = sceneBounds(session.scene());
      // Camera viewports keep their cameras where they are.
      if (!bounds) return setViews(views().map((state, slot) => (cameras.slots()[slot] ? state : homeView(viewType(state), session.scene().grid))));
      setViews(views().map((state, slot) => (cameras.slots()[slot] ? state : zoomExtents(state, bounds, aspects()[slot] ?? 1))));
    },
    setActiveView: (type) => changeView(active(), type),
    toggleWireframe: () => setDisplay(active(), { ...activeDisplay(), wireframe: !activeDisplay().wireframe }),
    toggleEdgedFaces: () => setDisplay(active(), { ...activeDisplay(), edgedFaces: !activeDisplay().edgedFaces }),
    togglePathTraced: () => setDisplay(active(), withShading(activeDisplay(), pathTraced(activeDisplay()) ? "smooth" : "traced")),
    shortcuts: () => setDialog({ kind: "shortcuts" }),
    systemCheck: () => setDialog({ kind: "system" }),
    about: () => setDialog({ kind: "about" }),
    toggleAutoKey: () => session.setAutoKey(!session.autoKey()),
    play: () => { editing.interrupt(); playback.toggle(); },
    goToStart: playback.goToStart,
    previousFrame: playback.previousFrame,
    nextFrame: playback.nextFrame,
    goToEnd: playback.goToEnd,
    previousKey: () => { if (!playback.previousKey()) setNotice("The selection has no key before this frame."); },
    nextKey: () => { if (!playback.nextKey()) setNotice("The selection has no key after this frame."); },
    deleteKeysNow: () => {
      const frame = session.frame();
      session.apply(`Delete Keys at Frame ${frame}`, (scene) => deleteKeys(scene, session.selection(), new Set([frame]), frame));
    },
    timeConfig: () => { editing.interrupt(); playback.stop(); setDialog({ kind: "time" }); },
    trackView: () => setTrackView((open) => !open),
    toggleBar: (bar) => setBars((current) => ({ ...current, [bar]: !current[bar] })),
  };

  /** The one selected object with geometry: what the shelf's modifier buttons add to. */
  const modifiable = () => {
    const ids = session.selection();
    const node = ids.length === 1 ? nodeById(session.scene(), ids[0]!) : undefined;
    return node && isGeometry(node) ? node : undefined;
  };
  /** Whether Bind to Space Warp waits for the click on a warp. */
  const bindingWarp = () => { const current = editing.mainTool(); return current.kind === "pick" && current.purpose === "pick_warp"; };
  const toolActions: ToolActions = {
    ...actions,
    chooseTool: (kind) => choose({ kind }),
    constrain: (axis) => editing.constrain(axis),
    toggleSnap: () => editing.toggleSnap(),
    toggleAngleSnap: () => editing.toggleAngleSnap(),
    toggleIk: () => editing.toggleIk(),
    pickWarp: () => editing.pickWarp(),
    navigate: (next) => setTool((current) => (current === next ? "select" : next)),
    addModifier: (kind) => {
      // A creation step under way stops first, taking the object it was making with it; the modifier waits for an
      // object chosen on purpose, rather than going to the one selected before.
      if (editing.interrupt()) return setNotice("The object being made was dropped: select the object for the modifier, then add it.");
      const node = modifiable();
      if (!node) return setNotice("Select one object to add a modifier to.");
      if (editing.stack.add(node, kind)) setPanelTab("modify");
    },
  };

  /** What keys 2 to 5 say while an FFD is the current stack entry: they would make the object an editable mesh, the FFD baked in. */
  const ffdLevels = () => setNotice("An FFD has one level, its Control Points (1); choose the object below it in the stack for the object's own.");
  const shapeSelected = () => {
    const ids = session.selection();
    const node = ids.length === 1 ? session.scene().nodes.find((item) => item.id === ids[0]) : undefined;
    return node !== undefined && isShapeNode(node);
  };
  const runCommand = (command: Command) => {
    switch (command) {
      case "open": return actions.open();
      case "save": return actions.save();
      case "save_as": return actions.saveAs();
      case "undo": return actions.undo();
      case "redo": return actions.redo();
      case "toggle_wireframe": return actions.toggleWireframe();
      case "toggle_edged_faces": return actions.toggleEdgedFaces();
      case "toggle_maximize": return actions.toggleMaximize();
      case "toggle_grid": return actions.toggleGrid();
      case "zoom_extents_all": return actions.zoomExtentsAll();
      case "tool_select": return choose({ kind: "select" });
      case "tool_move": return choose({ kind: "move" });
      case "tool_rotate": return choose({ kind: "rotate" });
      case "tool_scale": return choose({ kind: "scale" });
      case "toggle_snap": return editing.toggleSnap();
      case "toggle_angle_snap": return editing.toggleAngleSnap();
      case "constrain_x": case "constrain_y": case "constrain_z": case "constrain_xy": case "constrain_yz": case "constrain_zx":
        return editing.constrain(command.slice("constrain_".length) as Constraint);
      case "cycle_plane": return editing.cyclePlane();
      case "clone": return actions.cloneSelection();
      // A selected shape takes 1, 2 and 3 for its vertices, segments and splines.
      // An FFD that is the current stack entry takes 1 for its control points, and has no other level.
      case "sub_vertex": return editing.lattice.available() ? editing.lattice.toggle() : shapeSelected() ? editing.splines.toggleLevel("vertex") : editing.subs.toggleLevel("vertex");
      case "sub_edge": return editing.lattice.available() ? ffdLevels() : shapeSelected() ? editing.splines.toggleLevel("segment") : editing.subs.toggleLevel("edge");
      case "sub_spline": return editing.lattice.available() ? ffdLevels() : shapeSelected() ? editing.splines.toggleLevel("spline") : undefined;
      case "sub_polygon": return editing.lattice.available() ? ffdLevels() : shapeSelected() ? undefined : editing.subs.toggleLevel("polygon");
      case "sub_element": return editing.lattice.available() ? ffdLevels() : shapeSelected() ? undefined : editing.subs.toggleLevel("element");
      case "delete": return actions.deleteSelection();
      case "select_all": return actions.selectAll();
      case "select_none": return actions.selectNone();
      case "select_invert": return actions.selectInvert();
      case "select_by_name": return actions.selectByName();
      case "view_camera": return actions.viewCamera();
      case "camera_from_view": return actions.cameraFromView();
      case "material_editor": return actions.materialEditor();
      case "render": return actions.render();
      case "render_setup": return actions.renderSetup();
      case "environment": return actions.environment();
      case "toggle_auto_key": return actions.toggleAutoKey();
      case "play": return actions.play();
      case "previous_frame": return actions.previousFrame();
      case "next_frame": return actions.nextFrame();
      case "go_to_start": return actions.goToStart();
      case "go_to_end": return actions.goToEnd();
      case "cancel_tool":
        if (editing.interrupt()) return;
        if (tool() !== "select") return setTool("select");
        if (editing.waiting()) choose({ kind: "select" });
        return;
      default: return actions.setActiveView(command.slice("view_".length) as ViewType);
    }
  };

  const onKeyDown = (event: KeyboardEvent) => {
    const prevented = event.defaultPrevented;
    // F5 restricts moves to X here; it must never reload the Shell and drop unsaved work, even while typing.
    if (keyCode(event) === "F5" && !event.ctrlKey && !event.metaKey && !event.altKey) event.preventDefault();
    if (prevented || event.isComposing || dialog() || toolDialog()) return;
    const command = commandFor(event, mac);
    if (!command || isTypingTarget(event.target, command)) return;
    // While a change set is under review the keys move the views and time, and nothing else.
    if (session.reviewing() && !LOOKING_COMMANDS.has(command) && !command.startsWith("view_")) return;
    event.preventDefault();
    // Holding , or . steps on through the frames.
    if (!event.repeat || command === "previous_frame" || command === "next_frame") runCommand(command);
  };

  onMount(() => {
    window.addEventListener("keydown", onKeyDown);
    let stopAppearance: () => void = () => undefined;
    let disposed = false;
    void (async () => {
      const ready = await readyHost(view);
      if (disposed) return;
      session.connect(ready);
      setConnected(ready);
      const stop = await followHostAppearance(ready);
      if (disposed) stop(); else stopAppearance = stop;
    })();
    onCleanup(() => {
      disposed = true;
      window.removeEventListener("keydown", onKeyDown);
      stopAppearance();
      tracing?.stop();
      compute.dispose();
    });
  });

  /** What the Edit and Group menus can do with the selection. */
  const groupState = () => {
    const scene = session.scene();
    const units = selectionUnits(scene, session.selection());
    const heads = units.flatMap((id) => { const node = nodeById(scene, id); return isGroupHead(node) ? [node] : []; });
    const withinOpen = (id: string) => [id, ...ancestorsOf(scene, id)].some((above) => { const node = nodeById(scene, above); return isGroupHead(node) && node.open; });
    return {
      linking: editing.mainTool().kind === "link",
      canUnlink: units.some((id) => { const node = nodeById(scene, id); return node !== undefined && parentOf(node) !== undefined; }),
      groupSelected: heads.length > 0, closedGroupSelected: heads.some((head) => !head.open),
      inOpenGroup: session.selection().some(withinOpen), openMemberSelected: openMembers(scene, session.selection()).length > 0,
      hasGroups: scene.nodes.some((node) => node.type === "group"),
    };
  };
  const menuState = createMemo((): MenuState => ({
    busy: session.busy() !== undefined,
    canOpen: connected() !== undefined && session.can("open"),
    canSave: connected() !== undefined && session.can("save"),
    canExport: connected() !== undefined && session.can("export"),
    gridVisible: gridVisible(),
    maximized: maximized() !== undefined,
    activeView: viewType(views()[active()]!),
    activeDisplay: activeDisplay(),
    undoLabel: session.undoLabel(),
    redoLabel: session.redoLabel(),
    hasObjects: session.scene().nodes.some((node) => isObject(node) && !node.hidden && !node.frozen),
    hasSelection: session.selection().length > 0,
    hasHidden: session.scene().nodes.some((node) => isObject(node) && node.hidden),
    canFetch: session.holding(),
    hasFrozen: session.scene().nodes.some((node) => isObject(node) && node.frozen),
    ...groupState(),
    creating: editing.creating(),
    activeCamera: cameras.cameraOf(active())?.name,
    hasCameras: sceneCameras().length > 0,
    materialEditorOpen: materialEditor(),
    canOpenConversation: conversationOpener(connected()) !== undefined,
    trackViewOpen: trackView(),
    hasRendering: rendering() !== undefined,
    autoKey: session.autoKey(),
    playing: playback.playing(),
    selectionKeyed: selectionKeys().length > 0,
    keyedNow: selectionKeys().includes(session.frame()),
    bars: bars(),
    mac,
  }));
  const menus = createMemo(() => studioMenus(menuState(), actions));
  const toolState = createMemo((): ToolState => {
    const node = modifiable();
    const scene = session.scene(), units = selectionUnits(scene, session.selection());
    return {
      ...menuState(), tool: editing.mainTool().kind, constraint: editing.constraint(), snapping: editing.snapping(), angleSnapping: editing.angleSnapping(),
      ik: editing.ikMode(), navigation: tool(), offered: new Set(node ? offeredModifiers(node, editing.stack.current(node)) : []),
      // Bind to Space Warp takes the one selected object with geometry, as its pick does, and wants a warp to bind it to.
      canBind: units.length === 1 && geometry(scene, units[0]) !== undefined && scene.nodes.some((item) => item.type === "warp"),
      bindingWarp: bindingWarp(),
    };
  });
  const statusGroups = createMemo(() => statusLineGroups(toolState(), toolActions));
  const shelves = createMemo(() => shelfTabs(toolState(), toolActions));
  const toolBox = createMemo(() => toolBoxGroups(toolState(), toolActions));
  /** The bars View hides, which stay in place (their folds and tab kept) but take no room. */
  const hiddenBars = () => BARS.filter((bar) => !bars()[bar]).join(" ") || undefined;

  const documentLabel = () => {
    const write = session.lastWrite();
    return session.fileName() ?? (write?.kind === "downloaded" ? `${write.name} (downloaded copy)` : `${session.scene().name} (not saved yet)`);
  };
  const gestures = navigationGestures(mac);
  const shortcutRows = (): InfoRow[] => [
    ["Open a scene", shortcutLabel("open", mac)], ["Save", shortcutLabel("save", mac)], ["Save As", shortcutLabel("save_as", mac)],
    ["Undo", shortcutLabel("undo", mac)], ["Redo", shortcutLabel("redo", mac)],
    ["Select Object, Select and Move, Rotate, Scale", "Q, W, E, R"], ["Snap to grid points, Angle Snap", "S, A"],
    ["Restrict to X, Y or Z; go round the XY, YZ and ZX planes", "F5, F6, F7; F8"], ["Move, rotate or scale a copy", "Shift + drag"],
    ["Clone the selection", shortcutLabel("clone", mac)], ["Delete the selection", "Delete"],
    ["Vertex, Edge, Polygon, Element sub-objects (editable meshes)", "1, 2, 4, 5"],
    ["Vertex, Segment, Spline sub-objects (shapes)", "1, 2, 3"],
    ["Select All, None, Invert", [shortcutLabel("select_all", mac), shortcutLabel("select_none", mac), shortcutLabel("select_invert", mac)].join(", ")],
    ["Select by Name", "H"], ["Add to the selection (a click on a selected object takes it out)", `${mac ? "⌘" : "Ctrl"} + click or drag`],
    ["Take from the selection", `${mac ? "⇧⌘" : "Ctrl+Shift"} + click or drag`],
    ["Square base while creating", `${mac ? "⌘" : "Ctrl"} + drag`], ["Cancel creating or moving", "Right-click or Esc"],
    ["Wireframe or shaded, active viewport", "F3"], ["Edged Faces, active viewport", "F4"],
    ["Maximize Viewport Toggle", shortcutLabel("toggle_maximize", mac)], ["Show or hide the home grid", "G"], ["Zoom Extents All", "Z"],
    ["Top, Front, Left, Perspective, Bottom view", "T, F, L, P, B"], ["Look through the selected camera", "C"],
    ["Create Camera From View", shortcutLabel("camera_from_view", mac)], ["Material Editor", "M"],
    ["Render the active viewport", [shortcutLabel("render", mac), "F9"].join(", ")], ["Render Setup", "F10"], ["Environment", "8"],
    ["Leave Zoom, Pan View or Arc Rotate", "Esc or right-click"],
    ["Zoom", [...gestures.zoom, `${mac ? "⌃⌥" : "Ctrl+Alt"} + middle-drag`].join("; ")], ["Pan", gestures.pan.join("; ")],
    ["Arc Rotate (Perspective)", gestures.orbit.join("; ")], ["Keep a pan or an arc rotation to one direction", "Shift with a middle-button drag or a navigation tool's drag"],
  ].map(([label, value]) => ({ label: label!, value: value ?? "" }));
  const systemCheck = () => {
    const box = document.querySelector(".sb-viewports")?.getBoundingClientRect();
    return runSystemCheck({ view: connected(), compute, renderer, viewport: { width: box?.width ?? 0, height: box?.height ?? 0 }, pixelRatio: window.devicePixelRatio || 1 });
  };
  const closeDialog = () => setDialog(undefined);
  const importDialog = () => { const value = dialog(); return value?.kind === "import" ? value : undefined; };
  /** Places a read model in the scene as one undo step, or says why it cannot be. */
  const importInto = (name: string, model: ImportedModel, options: ImportOptions): string | undefined => {
    let placed: ReturnType<typeof placeModel>;
    try {
      placed = placeModel(session.scene(), model, options);
    } catch (error) {
      return error instanceof ExchangeError ? error.message : "The model could not be placed in the scene.";
    }
    session.apply(`Import ${name}`, () => placed.scene, placed.ids);
    closeDialog();
    actions.zoomExtentsAll();
    setNotice(`Imported ${placed.ids.length} object${placed.ids.length === 1 ? "" : "s"} from ${name}.${placed.notes.map((note) => ` ${note}`).join("")}`);
    return undefined;
  };
  const exportScene = (selectedOnly: boolean) =>
    gatherExport(session.scene(), { generator: GENERATOR, stored: session.stored(), ...(selectedOnly ? { only: new Set(session.selection()) } : {}) });
  const exportModel = (choice: ExportChoice) => {
    const scene = exportScene(choice.selectedOnly);
    const info = EXPORT_FORMATS[choice.format];
    closeDialog();
    void session.exportFile(session.exportName(info.extension), info.mediaType, () => exportBlob(scene, choice.format, choice.up));
  };
  const copyModel = (choice: ExportChoice, container: HTMLElement): string | undefined => {
    const text = exportText(exportScene(choice.selectedOnly), choice.format, choice.up);
    if (text === undefined) return "This format is binary; export it as a file instead.";
    if (text.length > MAX_CLIPBOARD_CHARACTERS) return `The text has ${text.length.toLocaleString("en-US")} characters, too many for the clipboard; export it as a file instead.`;
    if (!copyText(text, container)) return "This browser did not copy the text; export it as a file instead.";
    closeDialog();
    setNotice(`Copied the scene as ${EXPORT_FORMATS[choice.format].label} text (${text.length.toLocaleString("en-US")} characters).`);
    return undefined;
  };
  const selectionLabel = () => {
    // A closed group counts as one, as the classic status line counted it.
    const units = selectionUnits(session.scene(), session.selection());
    const count = units.length;
    if (count === 1 && isGroupHead(nodeById(session.scene(), units[0]!))) return "1 Group Selected";
    return count === 0 ? "None Selected" : count === 1 ? "1 Object Selected" : `${count} Objects Selected`;
  };
  /** Select by Name lists objects as they hang; a closed group's members are its group, shown as [Name]. */
  const nameEntries = () => treeOrder(session.scene()).flatMap(({ node, depth }) => isObject(node) && !node.hidden && !node.frozen && unitOf(session.scene(), node.id) === node.id
    ? [{ id: node.id, name: node.type === "group" ? `[${node.name}]` : node.name, kind: kindLabel(node), depth }] : []);
  return <div class="sb-studio" data-hidden={hiddenBars()} data-reviewing={session.reviewing() ? "" : undefined}>
    <header class="sb-top">
      <MenuBar menus={menus()} />
      <TopBars status={statusGroups()} shelf={shelves()} onHelp={setHelp} />
    </header>
      <AgentPreview host={connected()} session={session} viewport={() => cameras.shown()[active()]} />
    <main class="sb-main">
      <ToolBox groups={toolBox()} onHelp={setHelp} />
      <ViewportArea views={cameras.shown()} displays={displays()} scene={session.scene()} selection={session.selection()} checker={checkered()}
        grid={session.scene().grid} gridVisible={gridVisible()} active={active()} maximized={maximized()}
        tool={tool()} editTool={session.reviewing() ? IDLE_TOOL : editing.pointerTool()} editMode={editing.mainTool().kind} region={editing.region()} overlay={editing.subs.overlay() ?? editing.splines.overlay() ?? editing.lattice.overlay()}
        onHover={editing.hover} gizmo={session.reviewing() ? undefined : editing.gizmo()}
        cameras={sceneCameras()} cameraSlots={cameras.slots()} onCamera={(slot, id) => cameras.show(slot, id)}
        onEditIdleCancel={() => { if (editing.waiting()) choose({ kind: "select" }); }}
        onActivate={setActive} onView={(slot, state, wheel) => { if (!cameras.navigate(slot, state, wheel === true)) setView(slot, state); }}
        onViewDone={cameras.done} onToggleMaximize={actions.toggleMaximize} onTool={setTool}
        onViewType={changeView} onDisplay={setDisplay} onLayout={onLayout}
        onRenderer={(info) => { renderer = info; }} onStatus={setNotice} autoKey={session.autoKey()}
        compute={compute} gesturing={session.gesturing()} playing={playback.playing()} rendering={rendered()} />
      {/* The Command Panel is as wide as its splitter leaves it, up to all but the viewports' least. */}
      <Splitter orientation="vertical" class="sb-panel-splitter" label="Width of the Command Panel" value={panelWidth()} direction={-1}
        min={MIN_PANEL_WIDTH} max={Math.max(MIN_PANEL_WIDTH, window.innerWidth - 400)} onChange={setPanelWidth} onReset={() => setPanelWidth(PANEL_WIDTH)} />
      <CommandPanel session={session} tab={panelTab()} width={panelWidth()} creating={editing.creating()} lastCreated={editing.lastCreated()} stack={editing.stack} chooseProfile={chooseProfile}
        onTab={(tab) => {
          setPanelTab(tab);
          // Adjust Pivot belongs to the Hierarchy tab, as in the classic panel: leaving the tab ends it.
          if (tab !== "hierarchy" && editing.pivotMode() !== "objects") editing.setPivotMode("objects");
        }}
        pivotMode={editing.pivotMode()} onPivotMode={editing.setPivotMode} pivotCommands={editing}
        onCreate={(kind) => choose(kind ? { kind: "create", object: kind } : { kind: "select" })}
        creationParams={editing.paramsFor} onCreationParams={editing.setParams} lengthRate={session.scene().grid.spacing / 10}
        subs={editing.subs} splines={editing.splines} lattice={editing.lattice} onCollapse={editing.collapseStack}
        onSplineTool={(kind) => choose(editing.mainTool().kind === kind ? { kind: "select" } : { kind })} splineTool={editing.mainTool().kind}
        loft={{ ...editing.loft, picking: () => { const current = editing.mainTool(); return current.kind === "pick" ? current.purpose : undefined; },
          editCurve: (loft, kind) => setCurve({ loft, kind }) }} motion={editing.motion}
        ik={{ pickFollow: editing.pickFollow, picking: () => { const current = editing.mainTool(); return current.kind === "pick" && current.purpose === "pick_follow"; } }}
        booleans={editing.booleans} onEditUvws={(node, modifier) => setUnwrap({ node, modifier })}
        warps={{ pickWarp: editing.pickWarp, picking: bindingWarp }}
        skin={{ pickBone: editing.pickSkinBone, picking: () => { const current = editing.mainTool(); return current.kind === "pick" && current.purpose === "pick_bone"; } }}
        morph={{ pickTarget: editing.pickMorphTarget, picking: () => { const current = editing.mainTool(); return current.kind === "pick" && current.purpose === "pick_morph"; } }} />
    </main>
    <TimeBar session={session} playback={playback} onTimeConfig={actions.timeConfig} onTrackView={actions.trackView} />
    <StatusBar selectionLabel={selectionLabel()} status={help() ?? notice() ?? session.status()} documentLabel={documentLabel()} dirty={session.dirty()}
      gridLabel={`Grid = ${formatLength(session.scene().grid.spacing, session.scene().units)}`} />
    <Switch>
      <Match when={dialog()?.kind === "scene"}>
        <SceneSettingsDialog initial={{ name: session.scene().name, units: session.scene().units, grid: session.scene().grid }}
          onClose={closeDialog} onApply={(settings) => { session.apply("Scene Settings", (scene) => setSettings(scene, settings)); closeDialog(); }} />
      </Match>
      <Match when={dialog()?.kind === "names"}>
        <SelectByNameDialog selected={selectionUnits(session.scene(), session.selection())} onClose={closeDialog} entries={nameEntries()}
          onSelect={(ids) => { session.select(ids); closeDialog(); }} />
      </Match>
      <Match when={dialog()?.kind === "group"}>
        <GroupDialog initial={nextNodeName(session.scene().nodes, GROUP_PREFIX)} members={selectionUnits(session.scene(), session.selection()).length}
          onClose={closeDialog} onGroup={(name) => { closeDialog(); editing.groupSelection(name); }} />
      </Match>
      <Match when={dialog()?.kind === "system"}><SystemCheckDialog run={systemCheck} onClose={closeDialog} /></Match>
      <Match when={dialog()?.kind === "shortcuts"}><ShortcutsDialog rows={shortcutRows()} onClose={closeDialog} /></Match>
      <Match when={dialog()?.kind === "about"}><AboutDialog onClose={closeDialog} /></Match>
      <Match when={importDialog()}>{(value) =>
        <ImportDialog name={value().name} model={value().model} onClose={closeDialog} onImport={(options) => importInto(value().name, value().model, options)} />}
      </Match>
      <Match when={dialog()?.kind === "export"}>
        <ExportDialog hasSelection={session.selection().length > 0} canExport={connected() !== undefined && session.can("export")}
          gather={exportScene} onExport={exportModel} onCopy={copyModel} onClose={closeDialog} />
      </Match>
      <Match when={dialog()?.kind === "render_setup"}>
        <RenderSetupDialog initial={session.scene().render} time={session.scene().time} viewLabel={viewLabel(active())} onClose={closeDialog}
          onApply={(settings, now) => { session.apply("Render Setup", (scene) => setRenderSettings(scene, settings)); closeDialog(); if (now) render(); }} />
      </Match>
      <Match when={dialog()?.kind === "time"}>
        <TimeConfigDialog initial={session.scene().time} onClose={closeDialog}
          onApply={(time) => { session.apply("Time Configuration", (scene) => setTime(scene, time)); closeDialog(); }} />
      </Match>
      <Match when={dialog()?.kind === "environment"}>
        <EnvironmentDialog initial={session.scene().environment} onClose={closeDialog} chooseHdri={chooseHdri}
          onApply={(environment) => { session.apply("Environment", (scene) => setEnvironment(scene, environment)); closeDialog(); }} />
      </Match>
      <Match when={dialog()?.kind === "discard"}>
        <DiscardDialog documentLabel={documentLabel()} onClose={closeDialog}
          onDiscard={() => { const next = dialog(); closeDialog(); if (next?.kind === "discard") next.then(); }} />
      </Match>
    </Switch>
    <Switch>
      <Match when={(() => { const open = toolDialog(); return open?.kind === "clone" ? open : undefined; })()}>{(open) =>
        <CloneOptionsDialog copies={open().request.copies} mode={cloneMode()}
          onApply={(mode, count) => { const { request } = open(); setCloneMode(mode); setToolDialog(undefined); request.finish(mode, count); }}
          onClose={() => { const { request } = open(); setToolDialog(undefined); request.cancel(); }} />}
      </Match>
      <Match when={(() => { const open = toolDialog(); return open?.kind === "mirror" ? open.preview : undefined; })()}>{(preview) =>
        <MirrorDialog initial={mirror()} onClose={() => preview().drop()} onApply={(settings) => { setMirror(settings); preview().keep(); }}
          onPreview={(settings) => preview().show((base) => mirrorNodes(base, preview().ids, settings.axis, preview().center, settings.offset, settings.clone === "none" ? undefined : settings.clone))} />}
      </Match>
      <Match when={(() => { const open = toolDialog(); return open?.kind === "array" ? open.preview : undefined; })()}>{(preview) =>
        <ArrayDialog initial={array()} onClose={() => preview().drop()} onApply={(settings) => { setArray(settings); preview().keep(); }}
          onPreview={(settings) => preview().show((base) => arrayNodes(base, preview().ids, settings, preview().center, settings.mode))} />}
      </Match>
      <Match when={(() => { const open = toolDialog(); return open?.kind === "align" ? open : undefined; })()}>{(open) =>
        <AlignDialog target={nodeById(session.scene(), open().other)?.name ?? "Target"} initial={align()} onClose={() => open().preview.drop()}
          onApply={(spec) => { setAlign(spec); open().preview.keep(); }}
          onPreview={(spec) => open().preview.show((base) => alignNodes(base, open().preview.ids, open().other, spec, boundsOf))} />}
      </Match>
      <Match when={(() => { const open = toolDialog(); return open?.kind === "spacing" ? open : undefined; })()}>{(open) =>
        <SpacingDialog path={nodeById(session.scene(), open().other)?.name ?? "Path"} initial={spacing()} onClose={() => open().preview.drop()}
          onApply={(settings) => { setSpacing(settings); open().preview.keep(); }}
          onPreview={(settings) => open().preview.show((base) => spaceNodes(base, open().preview.ids, open().other, settings.count, settings.follow, settings.mode))} />}
      </Match>
      <Match when={toolDialog()?.kind === "snapshot"}>
        <SnapshotDialog frame={session.frame()} start={session.scene().time.start} end={session.scene().time.end} onClose={() => setToolDialog(undefined)}
          onApply={(frames, mode) => {
            setToolDialog(undefined);
            const ids = session.selection();
            let made: string[] = [];
            session.apply("Snapshot", (scene) => { const shots = snapshotNodes(scene, ids, frames, mode); made = shots.ids; return shots.scene; });
            session.select(made);
          }} />
      </Match>
      <Match when={toolDialog()?.kind === "named_sets"}>
        <NamedSelectionsDialog sets={session.scene().selectionSets} selected={session.selection().length} onClose={() => setToolDialog(undefined)}
          present={(set) => set.nodes.filter((id) => nodeById(session.scene(), id)).length}
          onCreate={(name) => session.apply(`Named Selection Set ${name}`, (scene) => setSelectionSet(scene, name, session.selection()))}
          onChoose={(name) => session.select(session.scene().selectionSets.find((set) => set.name === name)?.nodes.filter((id) => nodeById(session.scene(), id)) ?? [])}
          onRemove={(name) => session.apply(`Delete Named Selection Set ${name}`, (scene) => removeSelectionSet(scene, name))} />
      </Match>
    </Switch>
    <Show when={changes()}>
      <ApplyChangesWindow session={session} canOpen={connected() !== undefined && session.can("open")} interrupt={editing.interrupt} onNotice={setNotice} onClose={() => setChanges(false)} />
    </Show>
    <Show when={materialEditor()}><MaterialEditor session={session} slots={materials} onClose={() => setMaterialEditor(false)} /></Show>
    <Show when={trackView()}><TrackView session={session} undo={actions.undo} redo={actions.redo} onClose={() => setTrackView(false)} /></Show>
    <Show when={unwrap()} keyed>{(open) =>
      <UnwrapEditor session={session} nodeId={open.node} modifierId={open.modifier} checker={checkered().has(open.node)}
        onChecker={(on) => setChecker(open.node, on)} onClose={() => setUnwrap(undefined)} />}
    </Show>
    <Show when={curve()}>{(open) => <CurveWindow session={session} loft={open().loft} kind={open().kind} onClose={() => setCurve(undefined)} />}</Show>
    <Show when={frameOpen() ? rendering() : undefined}>{(shown) =>
      <FrameBuffer result={shown().result} viewLabel={shown().label} canSave={connected() !== undefined && session.can("export")}
        // Closing the window stops a trace, and a range under way, keeping what they have.
        onSave={saveImage} onClose={() => { tracing?.stop(); if (busy) stopSequence = true; setFrameOpen(false); }}
        trace={shown().trace ? { ...shown().trace!, ...(shown().frames ? {} : { onStop: () => tracing?.stop() }) } : undefined}
        sequence={shown().frames ? {
          count: shown().frames!.length, total: shown().total ?? shown().frames!.length, running: shown().running === true,
          shown: shown().shown ?? 0, frame: shown().frames![shown().shown ?? 0]?.frame ?? 0,
          onShow: showFrame, onCancel: () => { stopSequence = true; }, onSaveFrames: saveFrames, onSaveVideo: saveVideo,
        } : undefined} />}
    </Show>
  </div>;
}
