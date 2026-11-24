/**
 * The open document: its undo history, selection, current frame and file actions. Every file action goes
 * through the host's trusted file dialog; outcomes are reported exactly (a download is never called a save)
 * and nothing is retried. Every change is one undo step; a gesture (dragging a spinner, creating an object)
 * shows its changes live and records one step when it ends. What the Studio shows and edits is the scene as
 * it stands at the current frame; edits are written back into the stored scene as keys or as plain changes
 * (see keying.ts), and what follows other objects is brought up to date (see compound.ts).
 */
import { createSignal, type Accessor } from "solid-js";
import type { Compute } from "../platform/compute/client";
import { sceneDescription } from "../changes/description";
import { decodeSceneFile, encodeSceneFile, sceneFileName, SCENE_MEDIA_TYPE } from "../files/scene/sceneFile";
import type { ContainerChunk } from "../files/scene/chunks";
import type { BraneView, FileActionOutcome } from "../platform/host/view";
import { sceneAt } from "../document/animation";
import { History } from "../document/history";
import { expandUnits } from "../hierarchy/groups";
import { keepDerived } from "../document/compound";
import { applyAtFrame, type Keying } from "../document/keying";
import { libraryImages } from "../document/materials";
import { isGeometry, isObject, type SceneNode } from "../document/nodes";
import { newScene, type Scene } from "../document/scene";

export type FileAction = "open" | "save" | "save_as" | "export";
export interface LastWrite { readonly kind: "saved" | "downloaded"; readonly name: string }

/** `autoKey: false` makes an edit that holds at every frame (a pivot moving) never key, whatever Auto Key says. */
export interface EditOptions { readonly autoKey?: false }

/** What an undo step restores: the scene and the selection that went with it (the selection is never saved). */
interface DocState { readonly scene: Scene; readonly selection: readonly string[] }

/** A change in progress. Only the gesture that is currently open has any effect. */
export interface Gesture {
  /** Show `update(base)`, where `base` is the scene when the gesture began; nothing is recorded yet. */
  update(update: (base: Scene) => Scene): void;
  /** Record the result as one undo step; nothing is recorded when nothing changed. */
  commit(): void;
  /** Go back to the scene and selection as they were when the gesture began. */
  cancel(): void;
  /** Whether this is still the open gesture; another edit, an undo or a new gesture closes it. */
  isOpen(): boolean;
}

export class DocumentSession {
  /** The scene as it stands at the current frame. */
  readonly scene: Accessor<Scene>;
  /** The scene as stored, with its keys: what a save writes. */
  readonly stored: Accessor<Scene>;
  readonly #epoch = createSignal(0);
  readonly documentEpoch = this.#epoch[0];
  agentScene(): Scene { return this.#review?.scene ?? this.stored(); }
  readonly frame: Accessor<number>;
  /** Whether edits key the current frame. */
  readonly autoKey: Accessor<boolean>;
  readonly #setFrame: (frame: number) => void;
  readonly #setAutoKey: (on: boolean) => void;
  readonly selection: Accessor<readonly string[]>;
  readonly fileName: Accessor<string | undefined>;
  readonly busy: Accessor<FileAction | undefined>;
  readonly status: Accessor<string>;
  readonly lastWrite: Accessor<LastWrite | undefined>;
  /** Whether Hold has kept a scene for Fetch. */
  readonly holding: Accessor<boolean>;
  readonly #setScene: (scene: Scene) => void;
  readonly #setSelection: (ids: readonly string[]) => void;
  readonly #setFileName: (name: string | undefined) => void;
  readonly #setBusy: (action: FileAction | undefined) => void;
  readonly #setStatus: (text: string) => void;
  readonly #setLastWrite: (write: LastWrite | undefined) => void;
  readonly #setHolding: (holding: boolean) => void;
  /** Bumped whenever the history or the open gesture changes, which neither can signal by itself. */
  readonly #version: Accessor<number>;
  readonly #setVersion: (update: (version: number) => number) => void;
  readonly #history = new History<DocState>({ scene: newScene(), selection: [] }, 200, UNDO_BYTES);
  /** The history entry that the last save or download wrote. */
  #savedId = this.#history.id;
  #gesture: { readonly label: string; readonly base: DocState; readonly keying: Keying } | undefined;
  #target: string | undefined;
  #preserved: readonly ContainerChunk[] = [];
  #view: BraneView | undefined;
  #held: Scene | undefined;
  /** The document as a change set under review found it; while it is set, nothing may change the document. */
  #review: DocState | undefined;
  /** What the status line says while a review forbids editing: how to end the review. */
  #reviewHint = "";

  /** Unsaved: the scene differs from what the last save or download wrote, or a gesture is changing it. */
  readonly dirty: Accessor<boolean> = () => {
    this.#version();
    const gesture = this.#gesture;
    return this.#history.id !== this.#savedId || (gesture !== undefined && this.stored() !== gesture.base.scene);
  };
  /** What Undo would take back; while a gesture is open, Undo cancels it. */
  readonly undoLabel: Accessor<string | undefined> = () => {
    this.#version();
    return this.#gesture?.label ?? this.#history.undoLabel;
  };
  readonly redoLabel: Accessor<string | undefined> = () => {
    this.#version();
    return this.#gesture ? undefined : this.#history.redoLabel;
  };
  /** Whether a gesture is open: a drag, a creation or another change in progress. */
  readonly gesturing: Accessor<boolean> = () => {
    this.#version();
    return this.#gesture !== undefined;
  };

  /** Whether a change set is under review, when the scene shown may be what it would make and nothing can be edited. */
  readonly reviewing: Accessor<boolean> = () => {
    this.#version();
    return this.#review !== undefined;
  };

  /** Pass `view` only once the host is ready; otherwise call `connect` after the host's handshake. */
  constructor(private readonly compute: Compute, view?: BraneView) {
    this.#view = view;
    [this.stored, this.#setScene] = createSignal<Scene>(this.#history.value.scene);
    [this.frame, this.#setFrame] = createSignal(this.#history.value.scene.time.start);
    [this.autoKey, this.#setAutoKey] = createSignal(false);
    this.scene = () => sceneAt(this.stored(), this.frame());
    [this.selection, this.#setSelection] = createSignal<readonly string[]>([], { equals: sameIds });
    [this.fileName, this.#setFileName] = createSignal<string | undefined>();
    [this.busy, this.#setBusy] = createSignal<FileAction | undefined>();
    // Every report counts, even a repeat ("Save cancelled." twice), so it replaces any newer viewport hint.
    [this.status, this.#setStatus] = createSignal("Ready.", { equals: false });
    [this.lastWrite, this.#setLastWrite] = createSignal<LastWrite | undefined>();
    [this.holding, this.#setHolding] = createSignal(false);
    [this.#version, this.#setVersion] = createSignal(0);
  }

  /** Attach the host API once `braneView.ready` has resolved. */
  connect(view: BraneView | undefined): void {
    this.#view = view;
    this.#setStatus(view ? "Ready." : "Files are available only when Branespace opens the Studio.");
  }

  /** Whether the connected host offers a file action at all (Core declares them per view). */
  can(action: "open" | "save" | "export"): boolean {
    return this.#view?.fileAccess.includes(action) ?? false;
  }

  /**
   * Applies an edit as one undo step and says whether it changed the scene; `selection` replaces the
   * selection. A gesture that is still open is recorded first.
   */
  apply(label: string, update: (scene: Scene) => Scene, selection?: readonly string[], options?: EditOptions): boolean {
    if (this.#locked()) return false;
    this.#closeGesture(true);
    const base = this.#history.value.scene;
    return this.#record(label, keepDerived(base, applyAtFrame(base, this.#keying(options), update)), selection ?? this.selection());
  }

  /** Shows the scene at `frame`, within the active time segment; moving in time is not an undo step. */
  setFrame(frame: number): void {
    const { start, end } = this.#history.value.scene.time;
    this.#setFrame(Math.min(end, Math.max(start, Math.round(frame))));
  }

  setAutoKey(on: boolean): void { this.#setAutoKey(on); }

  #keying(options?: EditOptions): Keying { return { frame: this.frame(), autoKey: this.autoKey() && options?.autoKey !== false }; }

  /** Starts a gesture, recording any gesture that is still open; `selection` applies while it runs. */
  gesture(label: string, selection?: readonly string[], options?: EditOptions): Gesture {
    if (this.#locked()) return NO_GESTURE;
    this.#closeGesture(true);
    // The frame and Auto Key hold for the whole gesture.
    const gesture = { label, base: this.#history.value, keying: this.#keying(options) };
    this.#gesture = gesture;
    if (selection) this.#setSelection(selection);
    this.#bump();
    const open = () => this.#gesture === gesture;
    return {
      update: (update) => { if (open()) this.#setScene(keepDerived(gesture.base.scene, applyAtFrame(gesture.base.scene, gesture.keying, update))); },
      commit: () => { if (open()) this.#closeGesture(true); },
      cancel: () => { if (open()) this.#closeGesture(false); },
      isOpen: open,
    };
  }

  /** Selecting is not an undo step of its own, but every undo step brings back the selection it had. */
  select(ids: readonly string[]): void {
    if (this.#locked()) return;
    const selection = selectable(this.scene(), ids);
    this.#setSelection(selection);
    if (!this.#gesture) this.#history.replace({ scene: this.#history.value.scene, selection });
  }

  /** Keeps the scene as it is now, in memory only, so Fetch can bring it back. */
  hold(): void {
    if (this.#locked()) return;
    this.#closeGesture(true);
    this.#held = this.#history.value.scene;
    this.#setHolding(true);
    this.#setStatus("Held the scene. Fetch brings this state back.");
  }

  /** Brings back the held scene as one undo step, so even a Fetch can be taken back. */
  fetchHeld(): boolean {
    const held = this.#held;
    if (!held || this.#locked()) return false;
    const changed = this.apply("Fetch", () => held, []);
    this.#setStatus(changed ? "Fetched the held scene." : "The scene is already as it was held.");
    return changed;
  }

  /** Takes back the last step; an open gesture is cancelled instead. */
  undo(): boolean {
    if (this.#locked()) return false;
    if (this.#gesture) {
      this.#closeGesture(false);
      return true;
    }
    const label = this.#history.undoLabel;
    if (!this.#history.undo()) return false;
    this.#show(this.#history.value);
    this.#setStatus(`Undone: ${label}.`);
    return true;
  }

  redo(): boolean {
    if (this.#locked() || this.#gesture) return false;
    const label = this.#history.redoLabel;
    if (!this.#history.redo()) return false;
    this.#show(this.#history.value);
    this.#setStatus(`Redone: ${label}.`);
    return true;
  }

  newDocument(): void {
    if (this.busy() || this.#locked()) return;
    this.#forgetTarget();
    this.#preserved = [];
    this.#reset(newScene());
    this.#setFileName(undefined);
    this.#setLastWrite(undefined);
    this.#setStatus("New scene.");
  }

  /** Resolves true when a scene was opened and replaced the current one. */
  async open(): Promise<boolean> {
    const view = this.#begin("open");
    if (!view) return false;
    try {
      const outcome = await view.files.open();
      if (outcome.outcome !== "opened") { this.#setStatus(openMessage(outcome)); return false; }
      let file;
      try {
        file = await decodeSceneFile(outcome.blob, this.compute);
      } catch (error) {
        if (outcome.target) void view.files.release(outcome.target).catch(() => undefined);
        this.#setStatus(`Could not open ${outcome.name}. ${errorText(error)}`);
        return false;
      }
      if (this.#target && this.#target !== outcome.target) this.#forgetTarget();
      this.#target = outcome.target;
      this.#preserved = file.preserved;
      this.#reset(file.scene);
      this.#setFileName(outcome.name);
      this.#setLastWrite(undefined);
      this.#setStatus(file.dropped > 0
        ? `Opened ${outcome.name}. ${file.dropped} part${file.dropped === 1 ? "" : "s"} from a newer release will not be saved again.`
        : `Opened ${outcome.name}.`);
      return true;
    } catch (error) {
      this.#setStatus(`The file could not be opened. ${errorText(error)}`);
      return false;
    } finally {
      this.#setBusy(undefined);
    }
  }

  /**
   * Asks Branespace for a file to read in, such as a model to import or a picture for a map; the document,
   * and the file it came from, stay as they are.
   */
  async chooseFile(what: { readonly prompt: string; readonly cancelled: string } = IMPORT_PROMPTS): Promise<{ readonly name: string; readonly blob: Blob } | undefined> {
    const view = this.#begin("open", what.prompt);
    if (!view) return undefined;
    try {
      const outcome = await view.files.open();
      if (outcome.outcome !== "opened") {
        this.#setStatus(outcome.outcome === "cancelled" ? what.cancelled : openMessage(outcome));
        return undefined;
      }
      // Reading a file in never writes back, so Branespace may forget the file at once.
      if (outcome.target) void view.files.release(outcome.target).catch(() => undefined);
      this.#setStatus(`Reading ${outcome.name}…`);
      return { name: outcome.name, blob: outcome.blob };
    } catch (error) {
      this.#setStatus(`The file could not be opened. ${errorText(error)}`);
      return undefined;
    } finally {
      this.#setBusy(undefined);
    }
  }

  /** Save to the opened file when the host can write back to it; otherwise this is Save As. */
  save(): Promise<void> { return this.#write(this.#target ? "save" : "save_as"); }
  saveAs(): Promise<void> { return this.#write("save_as"); }

  /** The scene described for an agent, as it stands at the current frame. */
  describe(): string { return sceneDescription(this.#history.value.scene, this.frame()); }

  /** Exports that description as a text file, which more models take than JSON; the document's file and state are unchanged. */
  exportDescription(): Promise<void> {
    return this.exportFile(this.exportName(".description.txt"), "text/plain", () => new Blob([this.describe(), "\n"], { type: "text/plain" }));
  }

  /**
   * Begins reviewing a change set: until endReview nothing can change the document, though time and the views can
   * still move; an attempt shows `hint` in the status line. Says whether it began.
   */
  beginReview(hint = "Close Apply Changes to edit the scene."): boolean {
    if (this.busy() || this.#review) return false;
    this.#closeGesture(true);
    this.#review = this.#history.value;
    this.#reviewHint = hint;
    this.#bump();
    return true;
  }

  /** Shows what `update` would make of the scene as it stands at this frame, or with none the scene itself. Nothing is recorded. */
  showReview(update?: (scene: Scene) => Scene): void {
    const review = this.#review;
    if (!review) return;
    this.#setScene(update ? keepDerived(review.scene, applyAtFrame(review.scene, { frame: this.frame(), autoKey: false }, update)) : review.scene);
  }

  /**
   * Shows `scene`, a whole stored scene made from the document under review, keys and all, exactly as it is: it does not
   * depend on the frame, so moving in time shows the same scene at another frame. Nothing is recorded.
   */
  showReviewScene(scene: Scene): void {
    if (this.#review) this.#setScene(scene);
  }

  /**
   * Ends the review by recording the scene it shows, exactly as shown at any frame, as one undo step; `selection`
   * replaces the selection. Says whether that changed the document.
   */
  applyReview(label: string, selection?: readonly string[]): boolean {
    if (!this.#review) return false;
    this.#review = undefined;
    return this.#record(label, this.stored(), selection ?? this.selection());
  }

  /** Ends the review, showing the document as it was. */
  endReview(): void {
    if (!this.#review) return;
    this.#review = undefined;
    this.#show(this.#history.value);
  }

  /** Whether a review forbids changing the document just now; the status line says so. */
  #locked(): boolean {
    if (!this.#review) return false;
    this.#setStatus(this.#reviewHint);
    return true;
  }

  /** Exports a file the Studio makes, such as a rendered image; the document's file and state are unchanged. */
  async exportFile(name: string, mediaType: string, make: () => Blob | Promise<Blob>): Promise<void> {
    const view = this.#begin("export");
    if (!view) return;
    try {
      const blob = await make();
      const outcome = await view.files.export({ name, mediaType, blob });
      this.#setStatus(writeMessage("export", outcome, name, false));
    } catch (error) {
      this.#setStatus(`The export could not start. ${errorText(error)}`);
    } finally {
      this.#setBusy(undefined);
    }
  }

  /** The scene file's name with `extension` in place of .shumbark, for exports. */
  exportName(extension: string): string {
    return sceneFileName(this.#history.value.scene.name, this.fileName()).replace(/\.shumbark$/i, extension);
  }

  /** Writes the last recorded step; a gesture still in progress is not part of the file. */
  async #write(action: "save" | "save_as"): Promise<void> {
    const view = this.#begin(action);
    if (!view) return;
    const id = this.#history.id;
    const scene = this.#history.value.scene;
    const target = action === "save" ? this.#target : undefined;
    // Browsers without native save handles never return a target, so "a file is open" is the file name.
    const fromFile = this.fileName() !== undefined;
    const name = sceneFileName(scene.name, this.fileName());
    try {
      const blob = await encodeSceneFile(scene, this.#preserved, this.compute);
      const outcome = await view.files.save({ name, mediaType: SCENE_MEDIA_TYPE, blob, ...(target ? { target } : {}) });
      if (outcome.outcome === "saved") {
        if (outcome.target !== undefined && outcome.target !== this.#target) {
          this.#forgetTarget();
          this.#target = outcome.target;
        }
        this.#setFileName(outcome.name);
        this.#setLastWrite({ kind: "saved", name: outcome.name });
        this.#markSaved(id);
      } else if (outcome.outcome === "download_started") {
        this.#setLastWrite({ kind: "downloaded", name });
        this.#markSaved(id);
      }
      this.#setStatus(writeMessage(action, outcome, outcome.outcome === "saved" ? outcome.name : name, fromFile));
    } catch (error) {
      this.#setStatus(`The save could not start. ${errorText(error)}`);
    } finally {
      this.#setBusy(undefined);
    }
  }

  #begin(action: FileAction, prompt?: string): BraneView | undefined {
    if (this.busy() || this.#locked()) return undefined;
    const needed = action === "save_as" ? "save" : action;
    if (!this.#view || !this.can(needed)) {
      this.#setStatus("Files are available only when Branespace opens the Studio.");
      return undefined;
    }
    this.#setBusy(action);
    this.#setStatus(prompt ?? (action === "open" ? "Choose a scene in the Branespace dialog…" : "Confirm in the Branespace dialog…"));
    return this.#view;
  }

  /** Forget the save destination; this never deletes or changes the file itself. */
  #forgetTarget(): void {
    const target = this.#target;
    this.#target = undefined;
    if (target && this.#view) void this.#view.files.release(target).catch(() => undefined);
  }

  #closeGesture(keep: boolean): void {
    const gesture = this.#gesture;
    if (!gesture) return;
    this.#gesture = undefined;
    if (keep) this.#record(gesture.label, this.stored(), this.selection());
    else this.#show(gesture.base);
  }

  /** Records `scene` as one step; a scene identical to the present one only updates the selection. */
  #record(label: string, scene: Scene, selection: readonly string[]): boolean {
    const state = { scene, selection: selectable(scene, selection) };
    const changed = scene !== this.#history.value.scene;
    if (changed) this.#history.push(label, state, undoCost(this.#history.value.scene, scene));
    else this.#history.replace(state);
    this.#show(state);
    return changed;
  }

  #reset(scene: Scene): void {
    this.#epoch[1](n => n + 1);
    this.#gesture = undefined;
    // A held scene belongs to the document it was held from.
    this.#held = undefined;
    this.#setHolding(false);
    this.#history.reset({ scene, selection: [] });
    this.#markSaved(this.#history.id);
    // A new document starts at the beginning of its time, without Auto Key.
    this.#setFrame(scene.time.start);
    this.#setAutoKey(false);
    this.#show(this.#history.value);
  }

  #markSaved(id: number): void {
    this.#savedId = id;
    this.#bump();
  }

  #show(state: DocState): void {
    this.#setScene(state.scene);
    // The current frame stays within the active time segment, also when undo changes the segment.
    const { start, end } = state.scene.time;
    if (this.frame() < start || this.frame() > end) this.#setFrame(Math.min(end, Math.max(start, this.frame())));
    this.#setSelection(state.selection);
    this.#bump();
  }

  #bump(): void { this.#setVersion((version) => version + 1); }
}

const NO_GESTURE: Gesture = { update: () => undefined, commit: () => undefined, cancel: () => undefined, isOpen: () => false };
const IMPORT_PROMPTS = { prompt: "Choose a file to import in the Branespace dialog…", cancelled: "Import cancelled." } as const;

/** Memory undo steps may hold in edited meshes and pictures before the oldest steps go. */
const UNDO_BYTES = 256 * 1024 * 1024;

/** Bytes of mesh arrays, pictures and other arrays `next` holds that `previous` does not: what one undo step keeps alive. */
function undoCost(previous: Scene, next: Scene): number {
  return meshCost(previous, next) + imageCost(previous, next) + arrayCost(previous, next);
}

/** A node's skin weights, Unwrap coordinates and Morph channels. */
const nodeArrays = (node: SceneNode): ArrayBufferView[] => (!isGeometry(node) ? [] : [
  ...(node.skin?.weights ? [node.skin.weights.bones, node.skin.weights.amounts] : []),
  ...node.modifiers.flatMap((entry) => (entry.type === "modifier" ? [...(entry.uvs ? [entry.uvs] : []), ...(entry.channels ?? []).map((channel) => channel.deltas)] : [])),
]);

function arrayCost(previous: Scene, next: Scene): number {
  if (previous.nodes === next.nodes) return 0;
  const before = new Set(previous.nodes.flatMap(nodeArrays));
  return next.nodes.flatMap(nodeArrays).reduce((bytes, array) => bytes + (before.has(array) ? 0 : array.byteLength), 0);
}

function imageCost(previous: Scene, next: Scene): number {
  if (previous.materials === next.materials) return 0;
  const before = new Set(libraryImages(previous.materials).map((image) => image.bytes));
  return libraryImages(next.materials).reduce((bytes, image) => bytes + (before.has(image.bytes) ? 0 : image.bytes!.byteLength), 0);
}

function meshCost(previous: Scene, next: Scene): number {
  const before = new Map(previous.nodes.flatMap((node) => (node.type === "mesh" ? [[node.id, node.mesh] as const] : [])));
  let bytes = 0;
  for (const node of next.nodes) {
    if (node.type !== "mesh") continue;
    const old = before.get(node.id);
    if (old === node.mesh) continue;
    if (node.mesh.positions !== old?.positions) bytes += node.mesh.positions.byteLength;
    if (node.mesh.faceVertices !== old?.faceVertices) bytes += node.mesh.faceVertices.byteLength + node.mesh.faceStarts.byteLength + node.mesh.smoothing.byteLength;
  }
  return bytes;
}

/**
 * Only visible, unfrozen objects of known kinds can be selected; each id is kept once, in order. Selecting any
 * part of a closed group selects the whole group: its head and every member.
 */
function selectable(scene: Scene, ids: readonly string[]): readonly string[] {
  if (ids.length === 0) return ids;
  const open = new Set<string>();
  for (const node of scene.nodes) if (isObject(node) && !node.hidden && !node.frozen) open.add(node.id);
  return expandUnits(scene, ids).filter((id) => open.delete(id));
}

function sameIds(a: readonly string[], b: readonly string[]): boolean {
  return a.length === b.length && a.every((id, index) => id === b[index]);
}

export function openMessage(outcome: FileActionOutcome): string {
  switch (outcome.outcome) {
    case "cancelled": return "Open cancelled.";
    case "refused": return "Branespace did not open the file.";
    default: return "The file could not be opened.";
  }
}

export function writeMessage(action: FileAction, outcome: FileActionOutcome, name: string, hasFile: boolean): string {
  const verb = action === "export" ? "export" : "save";
  switch (outcome.outcome) {
    case "saved": return action === "export" ? `Exported ${name}.` : `Saved ${name}.`;
    case "download_started":
      return action === "export" ? `Downloaded the export ${name}.`
        : hasFile ? `Downloaded a copy as ${name}. The opened file is unchanged.` : `Downloaded a copy as ${name}.`;
    case "cancelled": return action === "export" ? "Export cancelled." : "Save cancelled. Your changes are still here.";
    case "refused": return `Branespace refused the ${verb}. Your changes are still here.`;
    case "outcome_unknown": return `It is not known whether ${name} was written. Check the file before trying again.`;
    default: return `The ${verb} did not complete.`;
  }
}

function errorText(error: unknown): string {
  return error instanceof Error && error.message ? error.message : "Something went wrong.";
}
