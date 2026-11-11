import { createSignal } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { createSpecs, createStackEntries, type CreateKind } from "../../src/app/editing";
import { createSplineEditing } from "../../src/app/splines";
import { createSubObjects } from "../../src/app/subobjects";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { collapseNodes } from "../../src/document/editmesh";
import { createLoft } from "../../src/document/compound";
import { type LoftNode, type SceneNode, type ShapeNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { defaults, type ParamValues } from "../../src/geometry/objects/params";
import { CommandPanel, type PanelTab } from "../../src/panel/CommandPanel";
import type { PivotCommands } from "../../src/panel/HierarchyPanel";
import type { LoftCommands } from "../../src/panel/LoftPanel";

const LOFT_STUB: LoftCommands = {
  mode: () => "instance", setMode: () => undefined, at: () => 0, setAt: () => undefined, getPath: () => undefined, getShape: () => undefined,
  picking: () => undefined, editCurve: () => undefined,
};

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; });
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

function mount(tab: PanelTab, node: SceneNode, creating?: CreateKind) {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Setup", (scene) => addNode(scene, node), [node.id]);
  const [params, setParams] = createSignal<Partial<Record<CreateKind, ParamValues>>>({});
  const subs = createSubObjects(session, () => undefined, () => false);
  const splines = createSplineEditing(session, () => undefined, () => false);
  const stack = createStackEntries(session);
  const tools: string[] = [];
  const root = document.body.appendChild(document.createElement("div"));
  dispose = render(() => <CommandPanel session={session} tab={tab} onTab={() => undefined} creating={creating} lastCreated={node.id}
    onCreate={() => undefined} creationParams={(kind) => params()[kind] ?? defaults(createSpecs(kind))}
    onCreationParams={(kind, values) => setParams({ ...params(), [kind]: values })} lengthRate={1}
    subs={subs} splines={splines} stack={stack} splineTool="select" loft={LOFT_STUB} motion={{ pick: () => undefined, picking: () => undefined }} onSplineTool={(kind) => tools.push(kind)}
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
    expect([...root.querySelectorAll(".sb-object-type")].map((item) => item.textContent)).toEqual(["Line", "Rectangle", "Circle", "Ellipse", "Arc", "Donut", "NGon", "Star", "Text", "Helix"]);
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

  it("keeps a shape's rollouts across its edits, so a typed radius commits once and the blur after adds nothing", () => {
    const { root, session } = mount("modify", circle());
    const radius = () => [...root.querySelectorAll<HTMLInputElement>(".sb-spinner-input")].find((input) => input.closest(".sb-spinner")?.textContent?.startsWith("Radius"))!;
    const input = radius();
    input.focus();
    input.value = "12";
    input.dispatchEvent(new InputEvent("input", { bubbles: true }));
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    input.dispatchEvent(new FocusEvent("blur"));
    expect([radius() === input, (session.scene().nodes[0] as ShapeNode).params.radius, session.undoLabel()]).toEqual([true, 12, "Change Radius"]);
    session.undo();
    expect(session.undoLabel()).toBe("Setup");
  });

  it("lists a loft's shapes along its path, moving one by a typed per cent in the same row and taking it off", () => {
    const sources = [spline(), nodeFromJson({ id: "n2", kind: "circle", name: "Circle001", color: "#3c73c8" })].reduce(addNode, newScene());
    const loft = createLoft(sources, "n1", "n2", 0, "copy")!.scene.nodes.find((node) => node.type === "loft")!;
    const { root, rollouts, session } = mount("modify", loft);
    expect(["Creation Method", "Path Parameters", "Shapes", "Skin Parameters", "Deformations"].every((title) => rollouts().includes(title))).toBe(true);
    const at = () => root.querySelector<HTMLInputElement>(".sb-loft-shape .sb-spinner-input")!;
    const input = at();
    input.focus();
    input.value = "40";
    input.dispatchEvent(new InputEvent("input", { bubbles: true }));
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    input.dispatchEvent(new FocusEvent("blur"));
    const stored = () => session.scene().nodes[0] as LoftNode;
    expect([at() === input, stored().sections.map((section) => section.at), session.undoLabel()]).toEqual([true, [40], "Move Loft Shape"]);
    root.querySelector<HTMLButtonElement>(".sb-loft-shape button")!.click();
    expect([stored().sections.length, root.textContent?.includes("Get a shape to loft along the path.")]).toEqual([0, true]);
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
