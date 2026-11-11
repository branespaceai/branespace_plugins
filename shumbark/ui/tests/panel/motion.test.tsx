import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import type { MotionSlot } from "../../src/document/animation";
import { addNode } from "../../src/document/edits";
import { type ObjectNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { DocumentSession } from "../../src/app/session";
import { setController } from "../../src/hierarchy/controllers";
import { MotionPanel } from "../../src/panel/MotionPanel";

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; });

describe("the Motion tab", () => {
  it("assigns a controller by Pick, shows its parameters and keys, and gives keys back", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => [
      nodeFromJson({ id: "n1", kind: "editable_spline", name: "Line001", color: "#e5a50a", splines: [{ closed: false, knots: [["corner", [0, 0, 0]], ["corner", [100, 0, 0]]] }] }),
      nodeFromJson({ id: "n2", kind: "box", name: "Box001", color: "#1a9a70" }),
    ].reduce(addNode, scene), ["n2"]);
    const picks: MotionSlot[] = [];
    const root = document.body.appendChild(document.createElement("div"));
    dispose = render(() => <MotionPanel session={session} commands={{ pick: (slot) => picks.push(slot), picking: () => undefined }} lengthRate={1} />, root);
    const titles = () => [...root.querySelectorAll(".sb-rollout-header")].map((header) => header.textContent?.replace(/^[−+–-]\s*/, "").trim());
    const button = (label: string) => [...root.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label)!;
    expect([titles(), button("Bezier").getAttribute("aria-pressed")]).toEqual([["Assign Controller"], "true"]);
    button("Path").click();
    button("Look At").click();
    expect(picks).toEqual(["position", "rotation"]);
    // What Pick Path does once a shape is clicked.
    session.apply("Pick Path Line001", (scene) => setController(scene, "n2", "position", "n1"));
    expect(titles()).toEqual(["Assign Controller", "Path Parameters"]);
    expect(root.querySelector(".sb-motion-source")?.textContent).toBe("Path: Line001Pick Path");
    const percent = [...root.querySelectorAll(".sb-spinner")].find((spinner) => spinner.textContent?.startsWith("% Along Path"))!;
    // Keyed at frame 0, where the time slider stands.
    expect([percent.querySelector("input")?.value, percent.hasAttribute("data-keyed")]).toEqual(["0", true]);
    button("Bezier").click();
    const box = session.scene().nodes[1] as ObjectNode;
    expect([box.motion, box.animation, session.undoLabel(), titles()]).toEqual([undefined, undefined, "Remove Path from Box001", ["Assign Controller"]]);
  });
});
