import { createSignal } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { SelectByNameDialog } from "../../src/dialogs/SelectByNameDialog";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import type { PivotMode } from "../../src/interaction/tools";
import { HierarchyPanel, type PivotCommands } from "../../src/panel/HierarchyPanel";
import { trackRows } from "../../src/animation/tracks";

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; });
const button = (label: string) => [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label)!;
const linked = () => [
  nodeFromJson({ id: "n1", kind: "box", name: "Body", color: "#1a9a70" }),
  nodeFromJson({ id: "n2", kind: "box", name: "Wheel", color: "#1a9a70", parent: "n1", animation: { position: [[0, [0, 0, 0]], [10, [5, 0, 0]]] } }),
];

describe("Hierarchy tab", () => {
  it("switches what transforms change, offers the alignments for it, and tells what the object hangs from", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", () => ({ ...newScene(), nodes: linked() }), ["n2"]);
    const [mode, setMode] = createSignal<PivotMode>("objects");
    const ran: string[] = [];
    const commands = new Proxy({}, { get: (_, name) => () => ran.push(String(name)) }) as PivotCommands;
    const root = document.body.appendChild(document.createElement("div"));
    dispose = render(() => <HierarchyPanel session={session} mode={mode()} onMode={setMode} commands={commands} />, root);
    expect([button("Center to Object").disabled, document.querySelector(".sb-link-info")!.textContent]).toEqual([true, "Wheel hangs from Body. Nothing hangs from it."]);
    button("Affect Pivot Only").click();
    expect([mode(), button("Affect Pivot Only").getAttribute("aria-pressed")]).toEqual(["pivot", "true"]);
    button("Center to Object").click();
    button("Affect Object Only").click();
    button("Center to Pivot").click();
    button("Align to World").click();
    button("Reset Pivot").click();
    expect([mode(), ran]).toEqual(["geometry", ["centerPivots", "centerObjects", "alignObjectsToWorld", "resetPivots"]]);
    button("Affect Object Only").click();
    expect(mode()).toBe("objects");
  });
});

describe("listing objects as they hang", () => {
  it("indents Select by Name's entries under their parents, and lists them by name without the subtree", () => {
    const root = document.body.appendChild(document.createElement("div"));
    let chosen: string[] = [];
    dispose = render(() => <SelectByNameDialog selected={[]} onClose={() => undefined} onSelect={(ids) => { chosen = ids; }}
      entries={[{ id: "n1", name: "Zeppelin", kind: "Box", depth: 0 }, { id: "n2", name: "Anchor", kind: "Box", depth: 1 }]} />, root);
    const names = () => [...document.querySelectorAll<HTMLElement>(".sb-name-list li")].map((item) => [item.textContent?.replace("Box", ""), item.style.paddingInlineStart]);
    expect(names()).toEqual([["Zeppelin", ""], ["Anchor", "12px"]]);
    const subtree = [...document.querySelectorAll<HTMLLabelElement>(".sb-check")].find((label) => label.textContent === "Display Subtree")!.querySelector("input")!;
    subtree.click();
    expect(names()).toEqual([["Anchor", ""], ["Zeppelin", ""]]);
    document.querySelector<HTMLInputElement>(".sb-name-list input")!.click();
    button("Select").click();
    expect(chosen).toEqual(["n2"]);
  });

  it("lists Track View's objects under the animated objects they hang from", () => {
    const nodes = linked();
    const keyed = nodeFromJson({ id: "n1", kind: "box", name: "Body", color: "#1a9a70", animation: { rotation: [[0, [0, 0, 0]], [10, [0, 0, 90]]] } });
    expect(trackRows({ ...newScene(), nodes }).map((row) => [row.label, row.within])).toEqual([["Wheel", []], ["Position", []]]);
    expect(trackRows({ ...newScene(), nodes: [keyed, nodes[1]!] }).map((row) => [row.label, row.within])).toEqual([
      ["Body", []], ["Rotation", []], ["Wheel", ["n1"]], ["Position", ["n1"]],
    ]);
  });
});
