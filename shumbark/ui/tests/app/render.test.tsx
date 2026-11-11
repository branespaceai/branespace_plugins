import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { EnvironmentDialog, RenderSetupDialog } from "../../src/dialogs/RenderDialogs";
import { DEFAULT_ENVIRONMENT, DEFAULT_FOG, DEFAULT_RENDER, DEFAULT_SKY, type Environment, type RenderSettings } from "../../src/document/scene";

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; });
const mount = (make: () => ReturnType<typeof RenderSetupDialog>) => {
  const root = document.createElement("div");
  document.body.append(root);
  dispose = render(make, root);
};
const button = (label: string) => [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label)!;
const field = (label: string) => [...document.querySelectorAll<HTMLLabelElement>("label.sb-field")].find((item) => item.querySelector(".br-label")?.textContent === label)!.querySelector("input")!;
const check = (label: string) => [...document.querySelectorAll<HTMLLabelElement>("label.sb-check")].find((item) => item.textContent === label)!.querySelector("input")!;
const type = (input: HTMLInputElement, value: string) => { input.value = value; input.dispatchEvent(new InputEvent("input", { bubbles: true })); };
const error = () => document.querySelector(".sb-form-error")?.textContent;

describe("Render Setup", () => {
  it("applies every setting, leaves an emptied occlusion radius to the render, and refuses what is out of range", () => {
    const applied: [Omit<RenderSettings, "extra">, boolean][] = [];
    const { extra: _, ...initial } = DEFAULT_RENDER;
    mount(() => <RenderSetupDialog initial={{ ...initial, occlusionRadius: 5 }} time={{ start: 0, end: 100 }} viewLabel="Perspective" onApply={(settings, render) => applied.push([settings, render])} onClose={() => undefined} />);
    expect(field("Radius (scene units)").value).toBe("5");
    type(field("Exposure (stops)"), "12");
    button("Apply").click();
    expect([applied.length, error()]).toEqual([0, "Exposure must be from -10 to 10 stops."]);
    type(field("Exposure (stops)"), "1.5");
    type(field("Radius (scene units)"), "");
    check("Transparent background").click();
    button("Render").click();
    expect(applied).toEqual([[{ ...initial, exposure: 1.5, transparent: true }, true]]);
  });

  it("names the quality level the renderer's settings match, Custom once one of them is changed", () => {
    const applied: Omit<RenderSettings, "extra">[] = [];
    const { extra: _, ...initial } = DEFAULT_RENDER;
    mount(() => <RenderSetupDialog initial={{ ...initial, shadowQuality: 2 }} time={{ start: 0, end: 100 }} viewLabel="Perspective" onApply={(settings) => applied.push(settings)} onClose={() => undefined} />);
    const shown = (label: string) => document.querySelector(`[aria-label="${label}"]`)?.textContent;
    // Shadow maps twice their size, antialiasing and occlusion: High for the scanline renderer.
    expect([shown("Quality"), shown("Shadow maps")]).toEqual(["High", "Double size"]);
    check("Antialiasing").click();
    expect(shown("Quality")).toBe("Custom");
    check("Antialiasing").click();
    button("Apply").click();
    expect([shown("Quality"), applied[0]?.shadowQuality]).toEqual(["High", 2]);
  });
});

describe("Environment", () => {
  it("applies a sky that lights the scene and fog, and refuses fog that ends before it starts", () => {
    const applied: Omit<Environment, "extra">[] = [];
    mount(() => <EnvironmentDialog initial={DEFAULT_ENVIRONMENT} onApply={(environment) => applied.push(environment)} onClose={() => undefined} />);
    document.querySelectorAll<HTMLInputElement>('input[type="radio"]')[1]!.click();
    type(field("Level (%)"), "40");
    check("Fog (Perspective and camera views)").click();
    type(field("Near (scene units)"), "300");
    type(field("Far (scene units)"), "200");
    button("Apply").click();
    expect([applied.length, error()]).toEqual([0, "The fog must start at a distance of 0 or more and end farther away."]);
    type(field("Far (scene units)"), "900");
    button("Apply").click();
    expect(applied).toEqual([{ background: 0, ambient: 0, sky: { ...DEFAULT_SKY, light: 40 }, fog: { ...DEFAULT_FOG, near: 300, far: 900 } }]);
  });

  it("keeps a sky that only shows when its light is turned off", () => {
    const applied: Omit<Environment, "extra">[] = [];
    mount(() => <EnvironmentDialog initial={{ ...DEFAULT_ENVIRONMENT, sky: DEFAULT_SKY }} onApply={(environment) => applied.push(environment)} onClose={() => undefined} />);
    check("Sky lights the scene").click();
    button("Apply").click();
    expect(applied).toEqual([{ background: 0, ambient: 0, sky: { ...DEFAULT_SKY, light: 0 } }]);
  });
});
