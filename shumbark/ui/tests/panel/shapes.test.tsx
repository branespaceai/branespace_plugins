import { createSignal } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { createSpecs, type CreateKind } from "../../src/app/editing";
import { createSplineEditing } from "../../src/app/splines";
import { createSubObjects } from "../../src/app/subobjects";
import { ComputeClient } from "../../src/compute/client";
import { addNode } from "../../src/document/edits";
import { collapseNodes } from "../../src/document/editmesh";
import { nodeFromJson, type SceneNode } from "../../src/document/nodes";
import { DocumentSession } from "../../src/document/session";
import { defaults, type ParamValues } from "../../src/geometry/objects/params";
import { CommandPanel, type PanelTab } from "../../src/panel/CommandPanel";
import type { PivotCommands } from "../../src/panel/HierarchyPanel";

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; });
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

function mount(tab: PanelTab, node: SceneNode, creating?: CreateKind) {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Setup", (scene) => addNode(scene, node), [node.id]);
  const [params, setParams] = createSignal<Partial<Record<CreateKind, ParamValues>>>({});
  const subs = createSubObjects(session, () => undefined, () => false);
  const splines = createSplineEditing(session, () => undefined, () => false);
  const tools: string[] = [];
  const root = document.body.appendChild(document.createElement("div"));
  dispose = render(() => <CommandPanel session={session} tab={tab} onTab={() => undefined} creating={creating} lastCreated={node.id}
    onCreate={() => undefined} creationParams={(kind) => params()[kind] ?? defaults(createSpecs(kind))}
    onCreationParams={(kind, values) => setParams({ ...params(), [kind]: values })} lengthRate={1}
    subs={subs} splines={splines} splineTool="select" onSplineTool={(kind) => tools.push(kind)}
    onCollapse={(id) => session.apply("Collapse", (scene) => collapseNodes(scene, [id]))}
    pivotMode="objects" onPivotMode={() => undefined} pivotCommands={new Proxy({}, { get: () => () => undefined }) as PivotCommands} />, root);
  const buttons = () => [...root.querySelectorAll<HTMLButtonElement>("button")];
  const button = (label: string) => buttons().find((item) => item.textContent === label)!;
  const rollouts = () => [...root.querySelectorAll(".sb-rollout-header")].map((header) => header.textContent?.replace(/^[−+–-]\s*/, "").trim());
  return { root, session, splines, tools, button, buttons, rollouts };
}

const circle = () => nodeFromJson({ id: "n1", kind: "circle", name: "Circle001", color: "#3c73c8" });
const spline = () => nodeFromJson({
  id: "n1", kind: "editable_spline", name: "Line001", color: "#e5a50a", splines: [{ closed: false, knots: [["corner", [0, 0, 0]], ["corner", [10, 0, 0]]] }],
});

describe("shapes in the Command Panel", () => {
  it("lists the shapes and their classic rollouts in the Create tab", () => {
    const { button, root, rollouts } = mount("create", circle(), "line");
    button("Shapes").click();
    expect([...root.querySelectorAll(".sb-object-type")].map((item) => item.textContent)).toEqual(["Line", "Rectangle", "Circle", "Ellipse", "Arc", "Donut", "NGon", "Star", "Helix"]);
    expect(rollouts()).toEqual(["Object Type", "Name and Color", "Rendering", "Interpolation", "Creation Method"]);
  });

  it("offers the shape modifiers only where the stack carries a shape, and shows a shape's own parameters", () => {
    const { button, buttons, rollouts, session } = mount("modify", circle());
    expect(["Extrude", "Lathe", "Bevel", "Bend"].map((label) => button(label) !== undefined)).toEqual([true, true, true, true]);
    expect(rollouts()).toEqual(["Name and Color", "Modifiers", "Modifier Stack", "Selection", "Rendering", "Interpolation", "Parameters", "Transform"]);
    expect(button("Convert to Editable Spline")).toBeDefined();
    button("Extrude").click();
    expect([session.undoLabel(), buttons().some((item) => item.textContent === "Extrude" && item.closest(".sb-object-types"))]).toEqual(["Add Extrude", false]);
  });

  it("edits an editable spline's levels and geometry from its rollouts", () => {
    const { button, rollouts, splines, tools } = mount("modify", spline());
    expect(rollouts()).toEqual(["Name and Color", "Modifiers", "Modifier Stack", "Selection", "Geometry", "Rendering", "Interpolation", "Transform"]);
    button("Vertex").click();
    expect(splines.level()).toBe("vertex");
    expect(["Corner", "Smooth", "Bezier", "Bezier Corner", "Weld", "Break", "Make First"].every((label) => button(label) !== undefined)).toBe(true);
    button("Refine").click();
    button("Attach").click();
    expect(tools).toEqual(["refine", "attach_shape"]);
    button("Spline").click();
    expect(["Outline", "Close", "Reverse", "Detach"].every((label) => button(label) !== undefined)).toBe(true);
  });
});
