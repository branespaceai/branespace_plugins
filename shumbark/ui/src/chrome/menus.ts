/** The main menu as plain data, so its contents and enabled states are testable without a DOM. */
import { BONE_KIND, CAMERA_KIND, DUMMY_KIND, placeLabel, type PlaceKind } from "../document/lights";
import { PRIMITIVE_KINDS, PRIMITIVES } from "../geometry/objects/primitives";
import { PARTICLE_KINDS } from "../geometry/particles/systems";
import { WARP_KINDS } from "../geometry/particles/warps";
import type { CreateKind } from "../app/editing";
import { pathTraced, VIEW_LABELS, type ViewDisplay, type ViewType } from "../viewports/views";
import { shortcutLabel, type Command } from "../app/keys";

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

/** The bars round the viewports that View shows and hides. */
export const BARS = ["status_line", "shelf", "tool_box", "command_panel"] as const;
export type Bar = (typeof BARS)[number];
export const BAR_LABELS: Readonly<Record<Bar, string>> = { status_line: "Status Line", shelf: "Shelf", tool_box: "Tool Box", command_panel: "Command Panel" };

export interface MenuState {
  readonly busy: boolean;
  readonly canOpen: boolean;
  readonly canSave: boolean;
  readonly canExport: boolean;
  readonly gridVisible: boolean;
  readonly maximized: boolean;
  readonly activeView: ViewType;
  readonly activeDisplay: ViewDisplay;
  /** What Undo and Redo would change, when there is anything. */
  readonly undoLabel?: string;
  readonly redoLabel?: string;
  readonly hasObjects: boolean;
  readonly hasSelection: boolean;
  readonly hasHidden: boolean;
  /** Whether Hold has kept a scene that Fetch can bring back. */
  readonly canFetch: boolean;
  readonly hasFrozen: boolean;
  /** Whether Select and Link is the tool, and whether anything selected hangs from another object. */
  readonly linking: boolean;
  readonly canUnlink: boolean;
  /** For the Group menu: whether the selection holds a group (a closed one), lies in an open group or holds a member of one, and whether the scene has groups. */
  readonly groupSelected: boolean;
  readonly closedGroupSelected: boolean;
  readonly inOpenGroup: boolean;
  readonly openMemberSelected: boolean;
  readonly hasGroups: boolean;
  /** The kind the creation tool makes while it is on. */
  readonly creating?: CreateKind;
  /** The camera the active viewport looks through, if any. */
  readonly activeCamera?: string;
  readonly hasCameras: boolean;
  readonly materialEditorOpen: boolean;
  /** Whether Branespace can open this window's own conversation. */
  readonly canOpenConversation: boolean;
  readonly trackViewOpen: boolean;
  readonly hasRendering: boolean;
  readonly autoKey: boolean;
  readonly playing: boolean;
  /** Whether the selection has keys, and whether at the current frame. */
  readonly selectionKeyed: boolean;
  readonly keyedNow: boolean;
  readonly bars: Readonly<Record<Bar, boolean>>;
  readonly mac: boolean;
}

export interface MenuActions {
  newScene(): void;
  open(): void;
  save(): void;
  saveAs(): void;
  exportDescription(): void;
  applyChanges(): void;
  importModel(): void;
  exportModel(): void;
  sceneSettings(): void;
  undo(): void;
  redo(): void;
  hold(): void;
  fetchHeld(): void;
  deleteSelection(): void;
  cloneSelection(): void;
  mirror(): void;
  array(): void;
  align(): void;
  snapshot(): void;
  spacing(): void;
  namedSelections(): void;
  hideSelection(): void;
  hideUnselected(): void;
  unhideAll(): void;
  freezeSelection(): void;
  unfreezeAll(): void;
  selectAll(): void;
  selectNone(): void;
  selectInvert(): void;
  selectByName(): void;
  selectAndLink(): void;
  unlinkSelection(): void;
  group(): void;
  ungroup(): void;
  openGroup(): void;
  closeGroup(): void;
  attach(): void;
  detach(): void;
  explode(): void;
  create(kind: CreateKind): void;
  convertToMesh(): void;
  convertToSpline(): void;
  viewCamera(): void;
  cameraFromView(): void;
  materialEditor(): void;
  removeMaterial(): void;
  render(): void;
  renderSetup(): void;
  showLastRendering(): void;
  environment(): void;
  openConversation(): void;
  toggleMaximize(): void;
  toggleGrid(): void;
  zoomExtentsAll(): void;
  setActiveView(type: ViewType): void;
  toggleWireframe(): void;
  toggleEdgedFaces(): void;
  togglePathTraced(): void;
  shortcuts(): void;
  systemCheck(): void;
  about(): void;
  toggleAutoKey(): void;
  play(): void;
  goToStart(): void;
  previousFrame(): void;
  nextFrame(): void;
  goToEnd(): void;
  previousKey(): void;
  nextKey(): void;
  deleteKeysNow(): void;
  timeConfig(): void;
  trackView(): void;
  toggleBar(bar: Bar): void;
}

const separator: MenuSeparator = { kind: "separator" };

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
      separator,
      item("file.import", "Import…", files && state.canOpen, actions.importModel),
      item("file.export_model", "Export…", files, actions.exportModel),
      item("file.export", "Export Scene Description…", files && state.canExport, actions.exportDescription),
      item("file.apply_changes", "Apply Changes…", files, actions.applyChanges),
      separator,
      item("file.scene", "Scene Settings…", true, actions.sceneSettings),
    ] },
    { id: "edit", label: "Edit", entries: [
      item("edit.undo", state.undoLabel ? `Undo ${state.undoLabel}` : "Undo", state.undoLabel !== undefined, actions.undo, key("undo")),
      item("edit.redo", state.redoLabel ? `Redo ${state.redoLabel}` : "Redo", state.redoLabel !== undefined, actions.redo, key("redo")),
      separator,
      item("edit.hold", "Hold", true, actions.hold),
      item("edit.fetch", "Fetch", state.canFetch, actions.fetchHeld),
      separator,
      item("edit.delete", "Delete", state.hasSelection, actions.deleteSelection, key("delete")),
      item("edit.clone", "Clone", state.hasSelection, actions.cloneSelection, key("clone")),
      separator,
      item("edit.link", "Select and Link", true, actions.selectAndLink, undefined, state.linking),
      item("edit.unlink", "Unlink Selection", state.canUnlink, actions.unlinkSelection),
      separator,
      item("edit.select_all", "Select All", state.hasObjects, actions.selectAll, key("select_all")),
      item("edit.select_none", "Select None", state.hasSelection, actions.selectNone, key("select_none")),
      item("edit.select_invert", "Select Invert", state.hasObjects, actions.selectInvert, key("select_invert")),
      item("edit.select_by_name", "Select by Name…", state.hasObjects, actions.selectByName, key("select_by_name")),
    ] },
    { id: "tools", label: "Tools", entries: [
      item("tools.mirror", "Mirror…", state.hasSelection, actions.mirror),
      item("tools.array", "Array…", state.hasSelection, actions.array),
      item("tools.align", "Align…", state.hasSelection, actions.align),
      item("tools.snapshot", "Snapshot…", state.hasSelection, actions.snapshot),
      item("tools.spacing", "Spacing Tool…", state.hasSelection, actions.spacing),
      separator,
      item("tools.named_sets", "Named Selection Sets…", true, actions.namedSelections),
    ] },
    { id: "group", label: "Group", entries: [
      item("group.group", "Group…", state.hasSelection, actions.group),
      item("group.ungroup", "Ungroup", state.groupSelected, actions.ungroup),
      item("group.open", "Open", state.closedGroupSelected, actions.openGroup),
      item("group.close", "Close", state.inOpenGroup, actions.closeGroup),
      item("group.attach", "Attach", state.hasSelection && state.hasGroups, actions.attach),
      item("group.detach", "Detach", state.openMemberSelected, actions.detach),
      item("group.explode", "Explode", state.groupSelected, actions.explode),
    ] },
    { id: "view", label: "View", entries: [
      ...views.map((type) => item(`view.${type}`, VIEW_LABELS[type], true, () => actions.setActiveView(type),
        key(`view_${type}`), state.activeCamera === undefined && state.activeView === type)),
      item("view.camera", state.activeCamera ? `Camera: ${state.activeCamera}` : "Camera", state.hasCameras, actions.viewCamera, key("view_camera"), state.activeCamera !== undefined),
      separator,
      item("view.wireframe", "Wireframe", true, actions.toggleWireframe, key("toggle_wireframe"), state.activeDisplay.wireframe),
      item("view.edged", "Edged Faces", true, actions.toggleEdgedFaces, key("toggle_edged_faces"), state.activeDisplay.edgedFaces),
      item("view.traced", "Path Traced", true, actions.togglePathTraced, undefined, pathTraced(state.activeDisplay)),
      separator,
      item("view.maximize", "Maximize Active Viewport", true, actions.toggleMaximize, key("toggle_maximize"), state.maximized),
      item("view.grid", "Show Home Grid", true, actions.toggleGrid, key("toggle_grid"), state.gridVisible),
      item("view.extents", "Zoom Extents All", true, actions.zoomExtentsAll, key("zoom_extents_all")),
      separator,
      ...BARS.map((bar) => item(`view.${bar}`, BAR_LABELS[bar], true, () => actions.toggleBar(bar), undefined, state.bars[bar])),
      separator,
      item("view.hide", "Hide Selection", state.hasSelection, actions.hideSelection),
      item("view.hide_unselected", "Hide Unselected", state.hasObjects, actions.hideUnselected),
      item("view.unhide", "Unhide All", state.hasHidden, actions.unhideAll),
      item("view.freeze", "Freeze Selection", state.hasSelection, actions.freezeSelection),
      item("view.unfreeze", "Unfreeze All", state.hasFrozen, actions.unfreezeAll),
    ] },
    { id: "model", label: "Model", entries: [
      ...PRIMITIVE_KINDS.map((kind) => item(`model.${kind}`, PRIMITIVES[kind].label, true, () => actions.create(kind), undefined, state.creating === kind)),
      separator,
      ...(["target_spot", "spot", "target_direct", "directional", "target_area", "area", "omni", "sun"] as const).map((kind) =>
        item(`model.${kind}`, kind === "sun" ? placeLabel(kind) : `${placeLabel(kind)} Light`, true, () => actions.create(kind), undefined, state.creating === kind)),
      ...(["target_camera", CAMERA_KIND] as const satisfies readonly PlaceKind[]).map((kind) => item(`model.${kind}`, placeLabel(kind), true, () => actions.create(kind), undefined, state.creating === kind)),
      item("model.camera_from_view", "Create Camera From View", state.activeView === "perspective", actions.cameraFromView, key("camera_from_view")),
      item("model.dummy", placeLabel(DUMMY_KIND), true, () => actions.create(DUMMY_KIND), undefined, state.creating === DUMMY_KIND),
      item("model.bones", "Bones", true, () => actions.create(BONE_KIND), undefined, state.creating === BONE_KIND),
      ...[...PARTICLE_KINDS, ...WARP_KINDS].map((kind) => item(`model.${kind}`, placeLabel(kind), true, () => actions.create(kind), undefined, state.creating === kind)),
      separator,
      item("model.convert", "Convert to Editable Mesh", state.hasSelection, actions.convertToMesh),
      item("model.convert_spline", "Convert to Editable Spline", state.hasSelection, actions.convertToSpline),
    ] },
    { id: "animation", label: "Animation", entries: [
      item("animation.auto_key", "Auto Key", true, actions.toggleAutoKey, key("toggle_auto_key"), state.autoKey),
      separator,
      item("animation.play", state.playing ? "Stop" : "Play", true, actions.play, key("play")),
      item("animation.start", "Go to Start", true, actions.goToStart, key("go_to_start")),
      item("animation.previous", "Previous Frame", true, actions.previousFrame, key("previous_frame")),
      item("animation.next", "Next Frame", true, actions.nextFrame, key("next_frame")),
      item("animation.end", "Go to End", true, actions.goToEnd, key("go_to_end")),
      item("animation.previous_key", "Previous Key", state.selectionKeyed, actions.previousKey),
      item("animation.next_key", "Next Key", state.selectionKeyed, actions.nextKey),
      separator,
      item("animation.delete_keys", "Delete Selection's Keys at This Frame", state.keyedNow, actions.deleteKeysNow),
      item("animation.track_view", "Track View", true, actions.trackView, undefined, state.trackViewOpen),
      item("animation.time", "Time Configuration…", true, actions.timeConfig),
    ] },
    { id: "materials", label: "Materials", entries: [
      item("materials.editor", "Material Editor", true, actions.materialEditor, key("material_editor"), state.materialEditorOpen),
      item("materials.remove", "Remove Material from Selection", state.hasSelection, actions.removeMaterial),
    ] },
    { id: "rendering", label: "Rendering", entries: [
      item("rendering.render", "Render", !state.busy, actions.render, key("render")),
      item("rendering.setup", "Render Setup…", true, actions.renderSetup, key("render_setup")),
      item("rendering.last", "Show Last Rendering", state.hasRendering, actions.showLastRendering),
      separator,
      item("rendering.environment", "Environment…", true, actions.environment, key("environment")),
    ] },
    { id: "ai", label: "AI", entries: [
      item("ai.conversation", "Open Conversation", state.canOpenConversation, actions.openConversation),
    ] },
    { id: "help", label: "Help", entries: [
      item("help.shortcuts", "Keyboard Shortcuts", true, actions.shortcuts),
      item("help.system", "System Check", true, actions.systemCheck),
      separator,
      item("help.about", "About Shumbark Studio 3D", true, actions.about),
    ] },
  ];
}
