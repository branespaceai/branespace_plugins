// @vitest-environment node
import { describe, expect, it } from "vitest";
import { newScene } from "../../src/document/scene";
import { gridLines, gridPlaneFor } from "../../src/viewports/grid";
import { layoutSlots, toNdc } from "../../src/viewports/layout";
import { orbitView, panView, wheelFactor, zoomView } from "../../src/viewports/navigation";
import {
  cameraFrame, changeViewType, cross, homeDisplay, homeView, MAX_PITCH, ORTHO_AXES, pathTraced, pixelsPerUnit, SHADING_LABELS, SHADINGS, withDisplay, withShading,
  type Vec3, type ViewState,
} from "../../src/viewports/views";

const grid = newScene().grid;
const dot = (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const close = (a: Vec3, b: Vec3) => a.forEach((value, index) => expect(value).toBeCloseTo(b[index]!, 9));
/** World point under a normalised cursor position in an orthographic view. */
const under = (state: ViewState, ndc: { x: number; y: number }, aspect: number): Vec3 => {
  if (state.kind !== "ortho") throw new Error("ortho only");
  const { right, up } = cameraFrame(state);
  return [0, 1, 2].map((axis) => state.target[axis]! + right[axis]! * ndc.x * aspect * state.halfHeight + up[axis]! * ndc.y * state.halfHeight) as unknown as Vec3;
};

describe("views", () => {
  it("uses 3ds Max orientations in a Z-up world", () => {
    for (const [type, axes] of Object.entries(ORTHO_AXES)) {
      expect(dot(axes.right, axes.up), type).toBe(0);
      const { forward } = cameraFrame(homeView(type as keyof typeof ORTHO_AXES, grid));
      close(forward, cross(axes.right, axes.up).map((value) => -value) as unknown as Vec3);
    }
    expect(cameraFrame(homeView("top", grid)).forward).toEqual([-0, -0, -1]);
    expect(ORTHO_AXES.front).toEqual({ right: [1, 0, 0], up: [0, 0, 1] });
    expect(ORTHO_AXES.left).toEqual({ right: [0, -1, 0], up: [0, 0, 1] });
  });

  it("shows +X to the lower right and +Y to the upper right in the default Perspective view", () => {
    const frame = cameraFrame(homeView("perspective", grid));
    expect(dot([1, 0, 0], frame.right)).toBeGreaterThan(0);
    expect(dot([1, 0, 0], frame.up)).toBeLessThan(0);
    expect(dot([0, 1, 0], frame.right)).toBeGreaterThan(0);
    expect(dot([0, 1, 0], frame.up)).toBeGreaterThan(0);
    expect(frame.up[2]).toBeGreaterThan(0);
  });

  it("keeps the visible extent when switching between orthographic and perspective", () => {
    const top = homeView("top", grid);
    const perspective = changeViewType(top, "perspective");
    expect(pixelsPerUnit(perspective, 500)).toBeCloseTo(pixelsPerUnit(top, 500), 9);
    expect(changeViewType(perspective, "front")).toMatchObject({ kind: "ortho", type: "front", halfHeight: 100 });
  });
});

describe("Path Traced shading", () => {
  it("is a viewport's shading, kept under F3's wireframes, and one viewport's at a time", () => {
    expect([SHADINGS.map((shading) => SHADING_LABELS[shading]).at(-1), pathTraced(homeDisplay("perspective"))]).toEqual(["Path Traced", false]);
    const traced = withShading(homeDisplay("perspective"), "traced");
    expect([pathTraced(traced), pathTraced({ ...traced, wireframe: true })]).toEqual([true, false]);
    const displays = [homeDisplay("top"), { ...homeDisplay("front"), shaded: "traced" as const }, homeDisplay("left"), traced];
    // Choosing it in the Top viewport gives the others smooth shading, the wireframe Front viewport's remembered style too.
    const chosen = withDisplay(displays, 0, withShading(displays[0]!, "traced"));
    expect(chosen.map((display) => `${display.wireframe ? "wire/" : ""}${display.shaded}`)).toEqual(["traced", "wire/smooth", "wire/smooth", "smooth"]);
    expect(withDisplay(displays, 2, { ...displays[2]!, edgedFaces: true })[3]).toBe(traced);
  });
});

describe("navigation", () => {
  it("zooms an orthographic view about the cursor", () => {
    const start = homeView("front", grid);
    const ndc = { x: 0.6, y: -0.3 };
    const zoomed = zoomView(start, 0.5, ndc, 1.6);
    expect(zoomed.kind === "ortho" && zoomed.halfHeight).toBe(50);
    close(under(zoomed, ndc, 1.6), under(start, ndc, 1.6));
  });

  it("pans with the pointer and orbits Perspective within the pitch limits", () => {
    const top = homeView("top", grid);
    const moved = panView(top, 50, 25, 500);
    expect(moved.target[0]).toBeCloseTo(-20, 9);
    expect(moved.target[1]).toBeCloseTo(10, 9);
    const perspective = homeView("perspective", grid);
    const orbited = orbitView(perspective, 0, 1e6);
    expect(orbited.kind === "perspective" && orbited.pitch).toBe(MAX_PITCH);
    expect(orbitView(top, 10, 10)).toBe(top);
    expect(zoomView(perspective, 2, { x: 0, y: 0 }, 1)).toMatchObject({ distance: 600 });
  });

  it("normalises wheel deltas across wheel modes", () => {
    expect(wheelFactor(100, 0)).toBeGreaterThan(1);
    expect(wheelFactor(-100, 0)).toBeLessThan(1);
    expect(wheelFactor(3, 1)).toBeCloseTo(wheelFactor(48, 0), 12);
    expect(wheelFactor(1e9, 0)).toBe(wheelFactor(400, 0));
  });
});

describe("layout and grid", () => {
  it("splits the area into four whole-pixel viewports or one maximized", () => {
    const rects = layoutSlots(801, 601);
    expect(rects.map(({ slot }) => slot)).toEqual([0, 1, 2, 3]);
    expect(rects[0]).toEqual({ slot: 0, x: 0, y: 0, width: 399, height: 299 });
    expect(rects[3]).toEqual({ slot: 3, x: 401, y: 301, width: 400, height: 300 });
    expect(layoutSlots(500, 300, 2)).toEqual([{ slot: 2, x: 0, y: 0, width: 500, height: 300 }]);
    expect(layoutSlots(1, 1).every((rect) => rect.width >= 0 && rect.height >= 0)).toBe(true);
    expect(toNdc(rects[3]!, 401, 301)).toEqual({ x: -1, y: 1 });
  });

  it("draws the home grid in each view's plane with major lines and axes", () => {
    expect([gridPlaneFor("top"), gridPlaneFor("perspective"), gridPlaneFor("back"), gridPlaneFor("right")]).toEqual(["xy", "xy", "xz", "yz"]);
    const lines = gridLines({ spacing: 10, majorEvery: 10 }, "xz");
    expect(lines.extent).toBe(500);
    expect(lines.axes.length).toBe(2 * 2 * 3);
    expect(lines.major.length).toBe(10 * 2 * 2 * 3);
    expect(lines.minor.length).toBe(90 * 2 * 2 * 3);
    for (let index = 1; index < lines.minor.length; index += 3) expect(lines.minor[index]).toBe(0);
  });
});
