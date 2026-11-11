// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { decodeSceneFile, encodeSceneFile, SCENE_MEDIA_TYPE } from "../../src/files/scene/sceneFile";
import type { FileActionOutcome } from "../../src/platform/host/view";
import { fakeView } from "../support/support";

const compute = new ComputeClient();
const sceneBlob = async (name: string) => encodeSceneFile({ ...newScene(), name }, [], compute);
const rename = (session: DocumentSession, name: string) => session.apply("Rename", (scene) => ({ ...scene, name }));

describe("document session", () => {
  it("does nothing with files until the host is connected", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute);
    await session.save();
    expect(host.calls).toEqual([]);
    expect(session.status()).toMatch(/only when Branespace opens/);
  });

  it("saves a new scene through Save As, then saves back to the chosen file", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    rename(session, "Desk lamp");
    host.push({ outcome: "saved", name: "Desk lamp.shumbark", target: "t1" });
    await session.save();
    const first = host.calls[0]!;
    expect(first.snapshot).toMatchObject({ name: "Desk lamp.shumbark", mediaType: SCENE_MEDIA_TYPE });
    expect(first.snapshot!.target).toBeUndefined();
    expect((await decodeSceneFile(first.snapshot!.blob, compute)).scene.name).toBe("Desk lamp");
    expect([session.fileName(), session.dirty(), session.status()]).toEqual(["Desk lamp.shumbark", false, "Saved Desk lamp.shumbark."]);
    rename(session, "Desk lamp 2");
    host.push({ outcome: "saved", name: "Desk lamp.shumbark" });
    await session.save();
    expect(host.calls[1]!.snapshot!.target).toBe("t1");
    expect(session.dirty()).toBe(false);
  });

  it("calls a download a copy, never a save", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    host.push({ outcome: "opened", name: "lamp.shumbark", mediaType: SCENE_MEDIA_TYPE, blob: await sceneBlob("Lamp") });
    expect(await session.open()).toBe(true);
    rename(session, "Lamp, edited");
    host.push({ outcome: "download_started" });
    await session.save();
    expect(session.status()).toBe("Downloaded a copy as lamp.shumbark. The opened file is unchanged.");
    expect(session.lastWrite()).toEqual({ kind: "downloaded", name: "lamp.shumbark" });
    expect(session.dirty()).toBe(false);
  });

  it("keeps the draft and never retries after a cancelled, refused or uncertain save", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    rename(session, "Draft");
    for (const [outcome, text] of [["cancelled", /cancelled/], ["refused", /refused/], ["outcome_unknown", /not known/]] as const) {
      host.push({ outcome });
      await session.save();
      expect(session.dirty()).toBe(true);
      expect(session.status()).toMatch(text);
    }
    host.push(new Error("The view closed."));
    await session.save();
    expect(session.status()).toMatch(/could not start. The view closed./);
    expect(host.calls.filter((call) => call.action === "save")).toHaveLength(4);
  });

  it("stays unsaved when the scene changed while the save dialog was open", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    let release!: () => void;
    host.view.files.save = (snapshot) => {
      host.calls.push({ action: "save", snapshot });
      return new Promise((resolve) => { release = () => resolve({ outcome: "saved", name: "a.shumbark", target: "t" }); });
    };
    rename(session, "Before");
    const saving = session.save();
    // Encoding takes a few tasks, longer under load; wait until the dialog is actually open.
    while (host.calls.length === 0) await new Promise((resolve) => setTimeout(resolve, 0));
    rename(session, "After");
    release();
    await saving;
    expect(session.dirty()).toBe(true);
    expect((await decodeSceneFile(host.calls[0]!.snapshot!.blob, compute)).scene.name).toBe("Before");
  });

  it("runs one file action at a time", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    host.push({ outcome: "cancelled" });
    const first = session.save();
    await session.saveAs();
    await first;
    expect(host.calls).toHaveLength(1);
  });

  it("adopts an opened file, releases the previous destination and rejects a broken file", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    host.push({ outcome: "opened", name: "a.shumbark", mediaType: SCENE_MEDIA_TYPE, blob: await sceneBlob("A"), target: "ta" });
    await session.open();
    host.push({ outcome: "opened", name: "b.shumbark", mediaType: SCENE_MEDIA_TYPE, blob: await sceneBlob("B"), target: "tb" });
    await session.open();
    expect(session.scene().name).toBe("B");
    expect(host.calls).toContainEqual({ action: "release", target: "ta" });
    host.push({ outcome: "opened", name: "notes.txt", mediaType: "text/plain", blob: new Blob(["hello"]), target: "tc" });
    expect(await session.open()).toBe(false);
    expect(session.scene().name).toBe("B");
    expect(session.status()).toMatch(/^Could not open notes.txt\./);
    expect(host.calls).toContainEqual({ action: "release", target: "tc" });
    session.newDocument();
    expect(host.calls).toContainEqual({ action: "release", target: "tb" });
    expect([session.scene().name, session.fileName(), session.dirty()]).toEqual(["Untitled", undefined, false]);
  });

  it("exports the scene's description as text without touching the document's file or state", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    rename(session, "Lamp");
    host.push({ outcome: "download_started" });
    await session.exportDescription();
    const call = host.calls[0]!;
    expect(call.action).toBe("export");
    expect(call.snapshot).toMatchObject({ name: "Lamp.description.txt", mediaType: "text/plain" });
    expect(JSON.parse(await call.snapshot!.blob.text())).toMatchObject({ format: "shumbark.description", scene: { name: "Lamp" } });
    expect([session.dirty(), session.fileName(), session.status()]).toEqual([true, undefined, "Downloaded the export Lamp.description.txt."]);
  });

  it("refuses every change while a change set is under review, and shows its result without recording it", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    rename(session, "Base");
    expect(session.beginReview()).toBe(true);
    expect(session.reviewing()).toBe(true);
    expect(session.beginReview()).toBe(false);
    session.showReview((scene) => ({ ...scene, name: "Proposed" }));
    expect(session.scene().name).toBe("Proposed");
    expect(session.undoLabel()).toBe("Rename");
    expect(session.apply("Other", (scene) => ({ ...scene, name: "Other" }))).toBe(false);
    const gesture = session.gesture("Drag");
    gesture.update((scene) => ({ ...scene, name: "Dragged" }));
    gesture.commit();
    expect(gesture.isOpen()).toBe(false);
    expect([session.undo(), session.redo(), session.fetchHeld()]).toEqual([false, false, false]);
    session.hold();
    expect(session.holding()).toBe(false);
    session.newDocument();
    await session.save();
    await session.saveAs();
    await session.open();
    expect(host.calls).toEqual([]);
    expect(session.scene().name).toBe("Proposed");
    expect(session.status()).toMatch(/Close Apply Changes/);
    // Time can still be moved through.
    session.setFrame(5);
    expect(session.frame()).toBe(5);
    session.endReview();
    expect([session.reviewing(), session.scene().name, session.undoLabel()]).toEqual([false, "Base", "Rename"]);
    expect(session.apply("Later", (scene) => ({ ...scene, name: "Later" }))).toBe(true);
  });

  it("shows the scene itself when a review shows no result, and starts no review during a file action", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    rename(session, "Base");
    session.beginReview();
    session.showReview((scene) => ({ ...scene, name: "Proposed" }));
    session.showReview();
    expect(session.scene().name).toBe("Base");
    session.endReview();
    let finish: (outcome: FileActionOutcome) => void = () => undefined;
    host.view.files.open = () => new Promise((resolve) => { finish = resolve; });
    const opening = session.open();
    expect(session.beginReview()).toBe(false);
    finish({ outcome: "cancelled" });
    await opening;
    expect(session.beginReview()).toBe(true);
  });

  it("records an open gesture before a review begins, and writes the description of what is recorded", () => {
    const session = new DocumentSession(compute);
    const gesture = session.gesture("Drag");
    gesture.update((scene) => ({ ...scene, name: "Dragged" }));
    session.beginReview();
    expect(session.undoLabel()).toBe("Drag");
    session.showReview((scene) => ({ ...scene, name: "Proposed" }));
    expect(JSON.parse(session.describe()).scene.name).toBe("Dragged");
  });

  it("exports a rendered image under the scene's name, and reports a failed encoding", async () => {
    const host = fakeView();
    const session = new DocumentSession(compute, host.view);
    rename(session, "Lamp");
    host.push({ outcome: "saved", name: "Lamp.png" });
    await session.exportFile(session.exportName(".png"), "image/png", () => new Blob([new Uint8Array([137, 80, 78, 71])], { type: "image/png" }));
    expect(host.calls[0]!.snapshot).toMatchObject({ name: "Lamp.png", mediaType: "image/png" });
    expect([session.status(), session.busy()]).toEqual(["Exported Lamp.png.", undefined]);
    await session.exportFile("Lamp.png", "image/png", () => Promise.reject(new Error("The image could not be encoded as PNG.")));
    expect([host.calls.length, session.status()]).toEqual([1, "The export could not start. The image could not be encoded as PNG."]);
  });

  it("says while a gesture is open, which a Path Traced viewport waits for", () => {
    const session = new DocumentSession(compute);
    const moving = session.gesture("Move");
    const open = session.gesturing();
    moving.commit();
    expect([open, session.gesturing()]).toEqual([true, false]);
  });

  it("only offers the file actions the view declares", () => {
    const session = new DocumentSession(compute, fakeView({ fileAccess: ["open"] }).view);
    expect([session.can("open"), session.can("save"), session.can("export")]).toEqual([true, false, false]);
  });
});
