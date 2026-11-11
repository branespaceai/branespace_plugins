import { afterEach, describe, expect, it } from "vitest";
import { render } from "solid-js/web";
import { createSignal, Show } from "solid-js";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { type LightNode, type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { DocumentSession } from "../../src/app/session";
import { defaults, type ParamValues } from "../../src/geometry/objects/params";
import { createSpecs, createStackEntries, type CreateKind } from "../../src/app/editing";
import { createSubObjects } from "../../src/app/subobjects";
import { createSplineEditing } from "../../src/app/splines";
import { collapseNodes } from "../../src/document/editmesh";
import { CommandPanel, type PanelTab } from "../../src/panel/CommandPanel";
import type { PivotCommands } from "../../src/panel/HierarchyPanel";
import type { LoftCommands } from "../../src/panel/LoftPanel";
import { Spinner } from "../../src/panel/Spinner";

const LOFT_STUB: LoftCommands = {
  mode: () => "instance", setMode: () => undefined, at: () => 0, setAt: () => undefined, getPath: () => undefined, getShape: () => undefined,
  picking: () => undefined, editCurve: () => undefined,
};

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; });
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

function mount(tab: PanelTab, creating?: CreateKind) {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Create Box001", (scene) => addNode(scene, nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70" })), ["n1"]);
  const [params, setParams] = createSignal<Partial<Record<CreateKind, ParamValues>>>({});
  const subs = createSubObjects(session, () => undefined, () => false);
  const splines = createSplineEditing(session, () => undefined, () => false);
  const stack = createStackEntries(session);
  const root = document.createElement("div");
  document.body.append(root);
  dispose = render(() => <CommandPanel session={session} tab={tab} onTab={() => undefined} creating={creating} lastCreated="n1"
    onCreate={() => undefined} creationParams={(kind) => params()[kind] ?? defaults(createSpecs(kind))}
    onCreationParams={(kind, values) => setParams({ ...params(), [kind]: values })} lengthRate={1}
    subs={subs} splines={splines} stack={stack} splineTool="select" loft={LOFT_STUB} motion={{ pick: () => undefined, picking: () => undefined }} onSplineTool={() => undefined} onCollapse={(id) => session.apply("Collapse", (scene) => collapseNodes(scene, [id]))}
    pivotMode="objects" onPivotMode={() => undefined} pivotCommands={new Proxy({}, { get: () => () => undefined }) as PivotCommands} />, root);
  return { root, session, params, subs };
}

const box = (session: DocumentSession) => session.scene().nodes[0] as PrimitiveNode;
const pointer = (type: string, y: number, buttons: number) =>
  new PointerEvent(type, { bubbles: true, pointerId: 1, button: type === "pointermove" ? -1 : 0, buttons, clientX: 5, clientY: y });

describe("Command Panel", () => {
  it("records a spinner drag as one undo step and remembers the value for the next object", () => {
    const { root, session, params } = mount("create", "box");
    const arrows = root.querySelectorAll(".sb-spinner-arrows")[0]!;
    arrows.dispatchEvent(pointer("pointerdown", 100, 1));
    for (const y of [99, 95, 90, 80]) arrows.dispatchEvent(pointer("pointermove", y, 1));
    expect(box(session).params.length).toBe(70);
    arrows.dispatchEvent(pointer("pointerup", 80, 0));
    expect([session.undoLabel(), params().box?.length]).toEqual(["Change Length", 70]);
    session.undo();
    expect([box(session).params.length, session.undoLabel()]).toEqual([50, "Create Box001"]);
  });

  it("drops a drag on Escape and steps on a click", () => {
    const { root, session } = mount("modify");
    const arrows = root.querySelectorAll(".sb-spinner-arrows")[1]!;
    arrows.dispatchEvent(pointer("pointerdown", 100, 1));
    arrows.dispatchEvent(pointer("pointermove", 60, 1));
    expect(box(session).params.width).toBe(90);
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    expect([box(session).params.width, session.undoLabel()]).toEqual([50, "Create Box001"]);
    // jsdom lays nothing out, so the arrows' box is empty at y = 0 and a press above it is on the up arrow.
    arrows.dispatchEvent(pointer("pointerdown", -1, 1));
    arrows.dispatchEvent(pointer("pointerup", -1, 0));
    expect([box(session).params.width, session.undoLabel()]).toEqual([51, "Change Width"]);
  });

  it("applies typed values and names, refusing invalid ones", () => {
    const { root, session } = mount("modify");
    const input = root.querySelectorAll<HTMLInputElement>(".sb-spinner-input")[2]!;
    input.focus();
    input.value = "-12.5";
    input.dispatchEvent(new InputEvent("input", { bubbles: true }));
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(box(session).params.height).toBe(-12.5);
    const name = root.querySelector<HTMLInputElement>(".sb-name-input")!;
    name.focus();
    name.value = "   ";
    name.dispatchEvent(new InputEvent("input", { bubbles: true }));
    name.dispatchEvent(new FocusEvent("blur"));
    expect([box(session).name, name.value]).toEqual(["Box001", "Box001"]);
    name.focus();
    name.value = "Desk";
    name.dispatchEvent(new InputEvent("input", { bubbles: true }));
    name.dispatchEvent(new FocusEvent("blur"));
    expect([box(session).name, session.undoLabel()]).toEqual(["Desk", "Rename Box001"]);
  });

  it("edits position, rotation and scale in the Transform rollout, one step each", () => {
    const { root, session } = mount("modify");
    // After the box's six parameter spinners: position, rotation and scale, X, Y and Z each.
    const inputs = root.querySelectorAll<HTMLInputElement>(".sb-spinner-input");
    const arrows = root.querySelectorAll(".sb-spinner-arrows");
    expect(inputs.length).toBe(15);
    inputs[6]!.focus();
    inputs[6]!.value = "25";
    inputs[6]!.dispatchEvent(new InputEvent("input", { bubbles: true }));
    inputs[6]!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect([box(session).transform.position, session.undoLabel()]).toEqual([[25, 0, 0], "Move Box001"]);
    arrows[11]!.dispatchEvent(pointer("pointerdown", 100, 1));
    arrows[11]!.dispatchEvent(pointer("pointermove", 70, 1));
    arrows[11]!.dispatchEvent(pointer("pointerup", 70, 0));
    expect([box(session).transform.rotation, session.undoLabel()]).toEqual([[0, 0, 30], "Rotate Box001"]);
    arrows[12]!.dispatchEvent(pointer("pointerdown", 100, 1));
    arrows[12]!.dispatchEvent(pointer("pointermove", 0, 1));
    arrows[12]!.dispatchEvent(pointer("pointerup", 0, 0));
    expect(box(session).transform.scale).toEqual([2, 1, 1]);
    arrows[12]!.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, pointerId: 2, button: 2, buttons: 2 }));
    expect([box(session).transform.scale, session.undoLabel()]).toEqual([[1, 1, 1], "Scale Box001"]);
  });

  it("adds modifiers above the current entry and edits, reorders, switches off and removes them", () => {
    const { root, session } = mount("modify");
    const button = (label: string) => [...root.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label)!;
    const stack = () => [...root.querySelectorAll(".sb-stack-row")].map((row) => `${row.textContent}${row.hasAttribute("data-current") ? "*" : ""}`);
    button("Bend").click();
    button("MeshSmooth").click();
    expect([stack(), session.undoLabel()]).toEqual([["MeshSmooth*", "Bend", "Box"], "Add MeshSmooth"]);
    button("Bend").click();
    // A new modifier goes just above the current one, and becomes current.
    expect(stack()).toEqual(["Bend*", "MeshSmooth", "Bend", "Box"]);
    expect(button("Up").disabled).toBe(true);
    button("Down").click();
    expect(stack()).toEqual(["MeshSmooth", "Bend*", "Bend", "Box"]);
    const angle = root.querySelector<HTMLInputElement>(".sb-spinner-input")!;
    angle.focus();
    angle.value = "90";
    angle.dispatchEvent(new InputEvent("input", { bubbles: true }));
    angle.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    const modifiers = () => (session.scene().nodes[0] as PrimitiveNode).modifiers;
    expect(modifiers().map((entry) => entry.type === "modifier" ? [entry.kind, entry.params.angle ?? "-"] : [])).toEqual([["bend", 0], ["bend", 90], ["meshsmooth", "-"]]);
    button("X").click();
    expect(session.undoLabel()).toBe("Change Bend Axis");
    const checks = root.querySelectorAll<HTMLInputElement>(".sb-stack-row input[type=checkbox]");
    checks[0]!.click();
    const top = modifiers().at(-1);
    expect([session.undoLabel(), top?.type === "modifier" && top.enabled]).toEqual(["Turn MeshSmooth Off", false]);
    button("Remove").click();
    expect([stack(), session.undoLabel()]).toEqual([["MeshSmooth", "Bend*", "Box"], "Remove Bend"]);
    // Undo brings the removed modifier back; the current entry stays where it moved.
    session.undo();
    expect(stack()).toEqual(["MeshSmooth", "Bend", "Bend*", "Box"]);
  });

  it("collapses an object into an editable mesh and extrudes its polygons live, as one undo step", () => {
    const { root, session, subs } = mount("modify");
    const button = (label: string) => [...root.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label)!;
    // On a parametric object the stack's Collapse reads Convert to Editable Mesh.
    button("Convert to Editable Mesh").click();
    expect([session.scene().nodes[0]!.type, session.undoLabel(), button("Collapse").disabled]).toEqual(["mesh", "Collapse", true]);
    expect([...root.querySelectorAll(".sb-stack-row")].map((row) => row.textContent)).toEqual(["Editable Mesh"]);
    button("Polygon").click();
    subs.context()!.select([0]);
    const spinners = [...root.querySelectorAll(".sb-spinner")];
    const extrude = spinners.find((spinner) => spinner.textContent?.startsWith("Extrude"))!;
    const arrows = extrude.querySelector(".sb-spinner-arrows")!;
    arrows.dispatchEvent(pointer("pointerdown", 100, 1));
    arrows.dispatchEvent(pointer("pointermove", 90, 1));
    const faces = () => (session.scene().nodes[0] as import("../../src/document/nodes").MeshNode).mesh.faceStarts.length - 1;
    expect(faces()).toBe(10);
    arrows.dispatchEvent(pointer("pointermove", 80, 1));
    arrows.dispatchEvent(pointer("pointerup", 80, 0));
    expect([faces(), session.undoLabel(), extrude.querySelector("input")!.value]).toEqual([10, "Extrude Polygon", "0"]);
    session.undo();
    expect([faces(), session.undoLabel()]).toEqual([6, "Collapse"]);
  });

  it("edits a light's General Parameters and offers lights and cameras for creating", () => {
    const { root, session } = mount("modify");
    session.apply("Create FSpot001", (scene) => addNode(scene, nodeFromJson({ id: "n2", kind: "spot_light", name: "FSpot001" })), ["n2"]);
    const titles = () => [...root.querySelectorAll(".sb-rollout-header")].map((title) => title.textContent?.replace(/^[−+]/, ""));
    expect(titles()).toEqual(["Name", "General Parameters", "Spotlight Parameters", "Attenuation", "Shadow Parameters", "Light Profile", "Transform"]);
    expect(root.querySelector('.sb-name-color input[type="color"]')).toBeNull();
    const inputs = root.querySelectorAll<HTMLInputElement>(".sb-spinner-input");
    // Kelvin, Intensity, Multiplier, Hotspot, Falloff, Decay Start, Shadow Map Size, Sample Range and Light Radius, then the transform's nine.
    expect(inputs.length).toBe(18);
    inputs[3]!.focus();
    inputs[3]!.value = "50";
    inputs[3]!.dispatchEvent(new InputEvent("input", { bubbles: true }));
    inputs[3]!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    const spot = () => session.scene().nodes[1] as LightNode;
    expect([spot().params.hotspot, spot().params.falloff, session.undoLabel()]).toEqual([50, 50.5, "Change Hotspot (degrees)"]);
    const checks = [...root.querySelectorAll<HTMLLabelElement>(".sb-command-panel .sb-check")];
    checks.find((label) => label.textContent === "Cast Shadows")!.querySelector("input")!.click();
    expect([spot().params.shadows, session.undoLabel()]).toEqual([true, "Change Cast Shadows"]);
  });

  it("commits nothing from a spinner the panel took away while it was being typed in", () => {
    const commits: number[] = [];
    const [shown, setShown] = createSignal(true);
    const root = document.body.appendChild(document.createElement("div"));
    dispose = render(() => <Show when={shown()}><Spinner label="Radius:" value={5} min={0} max={100} rate={1} onCommit={(value) => commits.push(value)} /></Show>, root);
    const input = root.querySelector<HTMLInputElement>(".sb-spinner-input")!;
    input.focus();
    input.value = "7";
    input.dispatchEvent(new InputEvent("input", { bubbles: true }));
    setShown(false);
    input.dispatchEvent(new FocusEvent("blur"));
    expect([input.isConnected, commits]).toEqual([false, []]);
  });

  it("switches the Create panel between geometry, lights and cameras", () => {
    const { root } = mount("create", "omni");
    const types = () => [...root.querySelectorAll(".sb-object-types button")].map((button) => button.textContent);
    expect(types()).toEqual(["Target Spot", "Free Spot", "Target Direct", "Free Direct", "Target Area", "Free Area", "Omni", "Daylight"]);
    expect([...root.querySelectorAll(".sb-rollout-header")].map((title) => title.textContent?.replace(/^[−+]/, ""))).toEqual(["Object Type", "Name", "General Parameters", "Attenuation", "Shadow Parameters"]);
    // The category is a dropdown, which names the one shown.
    const trigger = root.querySelector<HTMLButtonElement>(".sb-create-category [aria-label='Category']")!;
    expect(trigger.textContent).toBe("Lights");
    const press = (target: Element, type: string) => target.dispatchEvent(new PointerEvent(type, { bubbles: true, button: 0, pointerType: "mouse" }));
    press(trigger, "pointerdown");
    const options = [...document.querySelectorAll('[role="option"]')];
    expect(options.map((option) => option.textContent)).toEqual(["Geometry", "Shapes", "Compound", "Particles", "Lights", "Cameras", "Helpers", "Space Warps", "Systems"]);
    const cameras = options.find((option) => option.textContent === "Cameras")!;
    press(cameras, "pointerdown");
    press(cameras, "pointerup");
    expect([types(), trigger.textContent]).toEqual([["Target", "Free"], "Cameras"]);
  });

  it("lets a parametric object's vertices, edges and polygons be edited from the Modify panel", () => {
    const { root, session, subs } = mount("modify");
    const button = (label: string) => [...root.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label);
    expect(button("Convert to Editable Mesh")).toBeDefined();
    button("Polygon")!.click();
    expect([session.scene().nodes[0]!.type, subs.level(), session.undoLabel()]).toEqual(["mesh", "polygon", "Convert Box001 to Editable Mesh"]);
    // The mesh now shows its own Selection rollout, and the level buttons stop editing as before.
    expect(button("Collapse")).toBeDefined();
    session.undo();
    expect([session.scene().nodes[0]!.type, subs.level()]).toEqual(["primitive", undefined]);
  });
});
