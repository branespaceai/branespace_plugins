/**
 * The open document and its file actions. Every action goes through the host's trusted file dialog;
 * outcomes are reported exactly (a download is never called a save) and nothing is retried.
 */
import { createSignal, type Accessor } from "solid-js";
import type { Compute } from "../compute/client";
import { decodeSceneFile, encodeSceneFile, sceneFileName, SCENE_MEDIA_TYPE } from "../format/sceneFile";
import type { ContainerChunk } from "../format/chunks";
import type { BraneView, FileActionOutcome } from "../host/view";
import { newScene, sceneToJson, type Scene } from "./scene";

export type FileAction = "open" | "save" | "save_as" | "export";
export interface LastWrite { readonly kind: "saved" | "downloaded"; readonly name: string }

export class DocumentSession {
  readonly scene: Accessor<Scene>;
  readonly fileName: Accessor<string | undefined>;
  readonly dirty: Accessor<boolean>;
  readonly busy: Accessor<FileAction | undefined>;
  readonly status: Accessor<string>;
  readonly lastWrite: Accessor<LastWrite | undefined>;
  readonly #setScene: (scene: Scene) => void;
  readonly #setFileName: (name: string | undefined) => void;
  readonly #setDirty: (dirty: boolean) => void;
  readonly #setBusy: (action: FileAction | undefined) => void;
  readonly #setStatus: (text: string) => void;
  readonly #setLastWrite: (write: LastWrite | undefined) => void;
  #target: string | undefined;
  #preserved: readonly ContainerChunk[] = [];
  #revision = 0;
  #view: BraneView | undefined;

  /** Pass `view` only once the host is ready; otherwise call `connect` after the host's handshake. */
  constructor(private readonly compute: Compute, view?: BraneView) {
    this.#view = view;
    [this.scene, this.#setScene] = createSignal<Scene>(newScene());
    [this.fileName, this.#setFileName] = createSignal<string | undefined>();
    [this.dirty, this.#setDirty] = createSignal(false);
    [this.busy, this.#setBusy] = createSignal<FileAction | undefined>();
    // Every report counts, even a repeat ("Save cancelled." twice), so it replaces any newer viewport hint.
    [this.status, this.#setStatus] = createSignal("Ready.", { equals: false });
    [this.lastWrite, this.#setLastWrite] = createSignal<LastWrite | undefined>();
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

  /** Applies an edit to the scene; it stays unsaved until a save or download completes. */
  edit(update: (scene: Scene) => Scene): void {
    this.#setScene(update(this.scene()));
    this.#revision += 1;
    this.#setDirty(true);
  }

  newDocument(): void {
    if (this.busy()) return;
    this.#forgetTarget();
    this.#preserved = [];
    this.#revision += 1;
    this.#setScene(newScene());
    this.#setFileName(undefined);
    this.#setDirty(false);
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
      this.#revision += 1;
      this.#setScene(file.scene);
      this.#setFileName(outcome.name);
      this.#setDirty(false);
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

  /** Save to the opened file when the host can write back to it; otherwise this is Save As. */
  save(): Promise<void> { return this.#write(this.#target ? "save" : "save_as"); }
  saveAs(): Promise<void> { return this.#write("save_as"); }

  /** Exports a readable JSON description of the scene; the document's file and state are unchanged. */
  async exportDescription(): Promise<void> {
    const view = this.#begin("export");
    if (!view) return;
    try {
      const name = sceneFileName(this.scene().name, this.fileName()).replace(/\.shumbark$/i, ".scene.json");
      const blob = new Blob([JSON.stringify(sceneToJson(this.scene()), null, 2), "\n"], { type: "application/json" });
      const outcome = await view.files.export({ name, mediaType: "application/json", blob });
      this.#setStatus(writeMessage("export", outcome, name, false));
    } catch (error) {
      this.#setStatus(`The export could not start. ${errorText(error)}`);
    } finally {
      this.#setBusy(undefined);
    }
  }

  async #write(action: "save" | "save_as"): Promise<void> {
    const view = this.#begin(action);
    if (!view) return;
    const revision = this.#revision;
    const target = action === "save" ? this.#target : undefined;
    // Browsers without native save handles never return a target, so "a file is open" is the file name.
    const fromFile = this.fileName() !== undefined;
    const name = sceneFileName(this.scene().name, this.fileName());
    try {
      const blob = await encodeSceneFile(this.scene(), this.#preserved, this.compute);
      const outcome = await view.files.save({ name, mediaType: SCENE_MEDIA_TYPE, blob, ...(target ? { target } : {}) });
      if (outcome.outcome === "saved") {
        if (outcome.target !== undefined && outcome.target !== this.#target) {
          this.#forgetTarget();
          this.#target = outcome.target;
        }
        this.#setFileName(outcome.name);
        this.#setLastWrite({ kind: "saved", name: outcome.name });
        this.#setDirty(this.#revision !== revision);
      } else if (outcome.outcome === "download_started") {
        this.#setLastWrite({ kind: "downloaded", name });
        this.#setDirty(this.#revision !== revision);
      }
      this.#setStatus(writeMessage(action, outcome, outcome.outcome === "saved" ? outcome.name : name, fromFile));
    } catch (error) {
      this.#setStatus(`The save could not start. ${errorText(error)}`);
    } finally {
      this.#setBusy(undefined);
    }
  }

  #begin(action: FileAction): BraneView | undefined {
    if (this.busy()) return undefined;
    const needed = action === "save_as" ? "save" : action;
    if (!this.#view || !this.can(needed)) {
      this.#setStatus("Files are available only when Branespace opens the Studio.");
      return undefined;
    }
    this.#setBusy(action);
    this.#setStatus(action === "open" ? "Choose a scene in the Branespace dialog…" : "Confirm in the Branespace dialog…");
    return this.#view;
  }

  /** Forget the save destination; this never deletes or changes the file itself. */
  #forgetTarget(): void {
    const target = this.#target;
    this.#target = undefined;
    if (target && this.#view) void this.#view.files.release(target).catch(() => undefined);
  }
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
