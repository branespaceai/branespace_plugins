/** The main menu as plain data, so its contents and enabled states are testable without a DOM. */
import { VIEW_LABELS, type ViewType } from "../viewports/views";
import { shortcutLabel, type Command } from "./keys";

export interface MenuItem {
  readonly kind: "item";
  readonly id: string;
  readonly label: string;
  readonly shortcut?: string;
  readonly enabled: boolean;
  readonly checked?: boolean;
  readonly run?: () => void;
}
export interface MenuSeparator { readonly kind: "separator" }
export type MenuEntry = MenuItem | MenuSeparator;
export interface Menu { readonly id: string; readonly label: string; readonly entries: readonly MenuEntry[] }

export interface MenuState {
  readonly busy: boolean;
  readonly canOpen: boolean;
  readonly canSave: boolean;
  readonly canExport: boolean;
  readonly gridVisible: boolean;
  readonly maximized: boolean;
  readonly activeView: ViewType;
  readonly mac: boolean;
}

export interface MenuActions {
  newScene(): void;
  open(): void;
  save(): void;
  saveAs(): void;
  exportDescription(): void;
  sceneSettings(): void;
  toggleMaximize(): void;
  toggleGrid(): void;
  zoomExtentsAll(): void;
  setActiveView(type: ViewType): void;
  shortcuts(): void;
  systemCheck(): void;
  about(): void;
}

const separator: MenuSeparator = { kind: "separator" };
const unavailable = (id: string): MenuItem => ({ kind: "item", id, label: "Not available in this preview", enabled: false });

export function studioMenus(state: MenuState, actions: MenuActions): Menu[] {
  const key = (command: Command) => shortcutLabel(command, state.mac);
  const files = !state.busy;
  const item = (id: string, label: string, enabled: boolean, run: () => void, shortcut?: string, checked?: boolean): MenuItem =>
    ({ kind: "item", id, label, enabled, run, ...(shortcut ? { shortcut } : {}), ...(checked === undefined ? {} : { checked }) });
  const views: ViewType[] = ["top", "bottom", "front", "back", "left", "right", "perspective"];
  return [
    { id: "file", label: "File", entries: [
      item("file.new", "New", files, actions.newScene),
      item("file.open", "Open…", files && state.canOpen, actions.open, key("open")),
      separator,
      item("file.save", "Save", files && state.canSave, actions.save, key("save")),
      item("file.save_as", "Save As…", files && state.canSave, actions.saveAs, key("save_as")),
      item("file.export", "Export Scene Description (JSON)…", files && state.canExport, actions.exportDescription),
      separator,
      item("file.scene", "Scene Settings…", true, actions.sceneSettings),
    ] },
    { id: "edit", label: "Edit", entries: [
      { kind: "item", id: "edit.undo", label: "Undo", enabled: false },
      { kind: "item", id: "edit.redo", label: "Redo", enabled: false },
    ] },
    { id: "view", label: "View", entries: [
      ...views.map((type) => item(`view.${type}`, VIEW_LABELS[type], true, () => actions.setActiveView(type),
        key(`view_${type}`), state.activeView === type)),
      separator,
      item("view.maximize", "Maximize Active Viewport", true, actions.toggleMaximize, key("toggle_maximize"), state.maximized),
      item("view.grid", "Show Home Grid", true, actions.toggleGrid, key("toggle_grid"), state.gridVisible),
      item("view.extents", "Zoom Extents All", true, actions.zoomExtentsAll, key("zoom_extents_all")),
    ] },
    { id: "model", label: "Model", entries: [unavailable("model.none")] },
    { id: "animation", label: "Animation", entries: [unavailable("animation.none")] },
    { id: "materials", label: "Materials", entries: [unavailable("materials.none")] },
    { id: "rendering", label: "Rendering", entries: [unavailable("rendering.none")] },
    { id: "help", label: "Help", entries: [
      item("help.shortcuts", "Keyboard Shortcuts", true, actions.shortcuts),
      item("help.system", "System Check", true, actions.systemCheck),
      separator,
      item("help.about", "About Shumbark Studio 3D", true, actions.about),
    ] },
  ];
}
