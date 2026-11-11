/** One sub-object level at a time: an FFD's control points, or the editable mesh's or spline's own. */
import { createRoot } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../../src/app/App";
import { createEditing } from "../../src/app/editing";
import { DocumentSession } from "../../src/app/session";
import { addNode } from "../../src/document/edits";
import { collapseNodes } from "../../src/document/editmesh";
import { nodeFromJson } from "../../src/document/nodeJson";
import type { GeometryNode } from "../../src/document/nodes";
import { newScene } from "../../src/document/scene";
import { encodeSceneFile } from "../../src/files/scene/sceneFile";
import { ComputeClient } from "../../src/platform/compute/client";
import { fakeView } from "../support/support";

let disposers: (() => void)[] = [];
afterEach(() => { for (const dispose of disposers) dispose(); disposers = []; document.body.innerHTML = ""; });
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

/** An editable mesh box, selected, with the Studio's editing. */
function setup() {
  const session = new DocumentSession(new ComputeClient());
  const box = nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { length: 20, width: 20, height: 20 } });
  session.apply("Setup", (scene) => collapseNodes(addNode(scene, box), ["n1"]), ["n1"]);
  const prompts: string[] = [];
  const editing = createRoot((dispose) => { disposers.push(dispose); return createEditing(session, (text) => prompts.push(text)); });
  return { editing, prompts, node: () => session.scene().nodes[0] as GeometryNode };
}

describe("an FFD's control points and an editable mesh's own sub-objects", () => {
  it("take over from the mesh's level once chosen", () => {
    const { editing, prompts, node } = setup();
    editing.subs.toggleLevel("edge");
    // The shelf's FFD goes above the current entry and becomes the current one; 1 chooses its control points.
    expect(editing.stack.add(node(), "ffd2")).toBe(true);
    editing.lattice.toggle();
    expect(prompts.at(-1)).toMatch(/^Editing the control points of Box001/);
    expect([editing.lattice.on(), editing.subs.level(), editing.subContext()?.kind]).toEqual([true, undefined, "lattice"]);
  });

  it("end once one of the mesh's levels is chosen", () => {
    const { editing, node } = setup();
    editing.stack.add(node(), "ffd2");
    editing.lattice.toggle();
    editing.subs.toggleLevel("edge");
    expect([editing.lattice.on(), editing.subs.level()]).toEqual([false, "edge"]);
  });
});

describe("keys 2 to 5 while an FFD is the current stack entry", () => {
  it("say the FFD has only its control points, rather than make the object an editable mesh with the FFD baked in", async () => {
    HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext;
    const view = fakeView();
    const root = document.body.appendChild(document.createElement("div"));
    disposers.push(render(() => <App view={view.view} />, root));
    const prompt = () => root.querySelector(".sb-prompt")?.textContent;
    const key = (init: KeyboardEventInit) => window.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init }));
    await vi.waitFor(() => expect(prompt()).toBe("Ready."));
    const blob = await encodeSceneFile(addNode(newScene(), nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70",
      modifiers: [{ id: "m1", kind: "ffd2", params: {} }] })), [], new ComputeClient());
    view.push({ outcome: "opened", name: "a.shumbark", mediaType: "application/vnd.branespace.shumbark", target: "t1", blob });
    key({ key: "o", code: "KeyO", ctrlKey: true });
    await vi.waitFor(() => expect(prompt()).toBe("Opened a.shumbark."));
    key({ key: "a", code: "KeyA", ctrlKey: true });
    [...root.querySelectorAll<HTMLButtonElement>('[role="tab"]')].find((tab) => tab.textContent === "Modify")!.click();
    key({ key: "2", code: "Digit2" });
    expect(prompt()).toBe("An FFD has one level, its Control Points (1); choose the object below it in the stack for the object's own.");
    expect(root.querySelector('[data-id="edit.undo"]')?.getAttribute("aria-label")).not.toBe("Undo Convert Box001 to Editable Mesh");
  });
});
