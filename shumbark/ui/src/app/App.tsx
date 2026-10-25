import { createEffect, createMemo, createSignal, Match, on, onCleanup, onMount, Switch } from "solid-js";
import { ComputeClient } from "../compute/client";
import { AboutDialog, DiscardDialog, ShortcutsDialog, SystemCheckDialog, type InfoRow } from "../dialogs/InfoDialogs";
import { SceneSettingsDialog } from "../dialogs/SceneSettingsDialog";
import { formatLength, type Scene } from "../document/scene";
import { DocumentSession } from "../document/session";
import { followHostAppearance } from "../host/appearance";
import { COMPUTE_WORKER_RESOURCE, hostView, readyHost, type BraneView } from "../host/view";
import type { RendererInfo } from "../viewports/renderer";
import { ViewportArea } from "../viewports/ViewportArea";
import { changeViewType, DEFAULT_SLOTS, homeView, viewType, type ViewState, type ViewType } from "../viewports/views";
import { commandFor, isMacPlatform, shortcutLabel, type Command } from "./keys";
import { MenuBar } from "./MenuBar";
import { studioMenus, type MenuActions } from "./menus";
import { StatusBar, type NavigationTool } from "./StatusBar";
import { runSystemCheck } from "./systemCheck";

type Dialog = { kind: "scene" | "system" | "shortcuts" | "about" } | { kind: "discard"; then: () => void };

const homeViews = (scene: Scene, types: readonly ViewType[] = DEFAULT_SLOTS) => types.map((type) => homeView(type, scene.grid));

function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof Element)) return false;
  if (target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))) return true;
  // Menus, listboxes and dialogs handle their own keys (type-ahead, arrows, Escape).
  return target.closest('[role="menu"],[role="listbox"],[role="dialog"],[role="alertdialog"]') !== null;
}

/** Shumbark Studio 3D: the main menu, four viewports and the status bar. */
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
  const [active, setActive] = createSignal(3);
  const [maximized, setMaximized] = createSignal<number>();
  const [gridVisible, setGridVisible] = createSignal(true);
  const [tool, setTool] = createSignal<NavigationTool>("select");
  const [dialog, setDialog] = createSignal<Dialog>();
  const [notice, setNotice] = createSignal<string | undefined>(view ? "Connecting to Branespace…" : undefined);
  let renderer: RendererInfo | undefined;

  // A new document message replaces any viewport hint.
  createEffect(on(session.status, () => setNotice(undefined), { defer: true }));

  const resetViews = () => setViews(views().map((state) => homeView(viewType(state), session.scene().grid)));
  const setView = (slot: number, state: ViewState) => setViews((list) => list.map((item, index) => (index === slot ? state : item)));
  const guard = (next: () => void) => { if (session.dirty()) setDialog({ kind: "discard", then: next }); else next(); };

  const actions: MenuActions = {
    newScene: () => guard(() => { session.newDocument(); resetViews(); }),
    open: () => guard(() => { void session.open().then((opened) => { if (opened) resetViews(); }); }),
    save: () => { void session.save(); },
    saveAs: () => { void session.saveAs(); },
    exportDescription: () => { void session.exportDescription(); },
    sceneSettings: () => setDialog({ kind: "scene" }),
    toggleMaximize: () => setMaximized((current) => (current === undefined ? active() : undefined)),
    toggleGrid: () => setGridVisible((visible) => !visible),
    // The scene has no objects yet, so its extents are the home grid.
    zoomExtentsAll: () => resetViews(),
    setActiveView: (type) => setView(active(), changeViewType(views()[active()]!, type)),
    shortcuts: () => setDialog({ kind: "shortcuts" }),
    systemCheck: () => setDialog({ kind: "system" }),
    about: () => setDialog({ kind: "about" }),
  };

  const runCommand = (command: Command) => {
    switch (command) {
      case "open": return actions.open();
      case "save": return actions.save();
      case "save_as": return actions.saveAs();
      case "toggle_maximize": return actions.toggleMaximize();
      case "toggle_grid": return actions.toggleGrid();
      case "zoom_extents_all": return actions.zoomExtentsAll();
      case "cancel_tool": return setTool("select");
      default: return actions.setActiveView(command.slice("view_".length) as ViewType);
    }
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.defaultPrevented || event.isComposing || dialog() || isTypingTarget(event.target)) return;
    const command = commandFor(event, mac);
    if (!command) return;
    event.preventDefault();
    if (!event.repeat) runCommand(command);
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
      compute.dispose();
    });
  });

  const menus = createMemo(() => studioMenus({
    busy: session.busy() !== undefined,
    canOpen: connected() !== undefined && session.can("open"),
    canSave: connected() !== undefined && session.can("save"),
    canExport: connected() !== undefined && session.can("export"),
    gridVisible: gridVisible(),
    maximized: maximized() !== undefined,
    activeView: viewType(views()[active()]!),
    mac,
  }, actions));

  const documentLabel = () => {
    const write = session.lastWrite();
    return session.fileName() ?? (write?.kind === "downloaded" ? `${write.name} (downloaded copy)` : `${session.scene().name} (not saved yet)`);
  };
  const shortcutRows = (): InfoRow[] => [
    ["Open a scene", shortcutLabel("open", mac)], ["Save", shortcutLabel("save", mac)], ["Save As", shortcutLabel("save_as", mac)],
    ["Maximize Viewport Toggle", shortcutLabel("toggle_maximize", mac)], ["Show or hide the home grid", "G"], ["Zoom Extents All", "Z"],
    ["Top, Front, Left, Perspective, Bottom view", "T, F, L, P, B"], ["Leave Pan View or Arc Rotate", "Esc or right-click"],
    ["Zoom", "Mouse wheel"], ["Pan", "Middle-button drag"], ["Arc Rotate (Perspective)", "Alt + middle-button drag"],
  ].map(([label, value]) => ({ label: label!, value: value ?? "" }));
  const systemCheck = () => {
    const box = document.querySelector(".sb-viewports")?.getBoundingClientRect();
    return runSystemCheck({ view: connected(), compute, renderer, viewport: { width: box?.width ?? 0, height: box?.height ?? 0 }, pixelRatio: window.devicePixelRatio || 1 });
  };
  const closeDialog = () => setDialog(undefined);

  return <div class="sb-studio">
    <MenuBar menus={menus()} />
    <main class="sb-main">
      <ViewportArea views={views()} grid={session.scene().grid} gridVisible={gridVisible()} active={active()} maximized={maximized()}
        tool={tool()} onActivate={setActive} onView={setView} onToggleMaximize={actions.toggleMaximize} onTool={setTool}
        onViewType={(slot, type) => setView(slot, changeViewType(views()[slot]!, type))}
        onRenderer={(info) => { renderer = info; }} onStatus={setNotice} />
    </main>
    <StatusBar status={notice() ?? session.status()} documentLabel={documentLabel()} dirty={session.dirty()}
      gridLabel={`Grid = ${formatLength(session.scene().grid.spacing, session.scene().units)}`} tool={tool()}
      maximized={maximized() !== undefined} onTool={setTool} onZoomExtentsAll={actions.zoomExtentsAll} onToggleMaximize={actions.toggleMaximize} />
    <Switch>
      <Match when={dialog()?.kind === "scene"}>
        <SceneSettingsDialog initial={{ name: session.scene().name, units: session.scene().units, grid: session.scene().grid }}
          onClose={closeDialog} onApply={(settings) => { session.edit((scene) => ({ ...scene, ...settings })); closeDialog(); }} />
      </Match>
      <Match when={dialog()?.kind === "system"}><SystemCheckDialog run={systemCheck} onClose={closeDialog} /></Match>
      <Match when={dialog()?.kind === "shortcuts"}><ShortcutsDialog rows={shortcutRows()} onClose={closeDialog} /></Match>
      <Match when={dialog()?.kind === "about"}><AboutDialog onClose={closeDialog} /></Match>
      <Match when={dialog()?.kind === "discard"}>
        <DiscardDialog documentLabel={documentLabel()} onClose={closeDialog}
          onDiscard={() => { const next = dialog(); closeDialog(); if (next?.kind === "discard") next.then(); }} />
      </Match>
    </Switch>
  </div>;
}
