/** One WebGL2 context drawing every viewport through scissor rectangles, only when something changed. */
import {
  BufferGeometry, Color, Float32BufferAttribute, LineBasicMaterial, LineSegments, OrthographicCamera,
  PerspectiveCamera, Scene, WebGLRenderer,
} from "three";
import type { GridSettings } from "../document/scene";
import { GRID_PLANES, gridLines, gridPlaneFor, MIN_MINOR_SPACING_PX, type GridPlane } from "./grid";
import type { SlotRect } from "./layout";
import { cameraFrame, pixelsPerUnit, viewType, type ViewState } from "./views";

/** Classic modeller viewport colours: a mid-grey ground with darker grid lines. */
export const VIEWPORT_COLORS = { background: 0x7d7d7d, minor: 0x6f6f6f, major: 0x5c5c5c, axes: 0x3d3d3d } as const;
const PLANE_LAYERS: Record<GridPlane, number> = { xy: 1, xz: 2, yz: 3 };

export interface RendererInfo {
  readonly renderer: string;
  readonly vendor: string;
  readonly version: string;
  readonly maxTextureSize: number;
  readonly maxSamples: number;
}

interface GridObjects { minor: LineSegments; major: LineSegments; axes: LineSegments }

export class ViewportRenderer {
  readonly #renderer: WebGLRenderer;
  readonly #scene = new Scene();
  readonly #grids = new Map<GridPlane, GridObjects>();
  readonly #ortho = new OrthographicCamera();
  readonly #perspective = new PerspectiveCamera();
  readonly #dirty = new Set<number>();
  #rects: readonly SlotRect[] = [];
  #states: readonly ViewState[] = [];
  #height = 0;
  #frame = 0;
  #clearAll = true;
  #lost = false;
  #gridVisible = true;
  #gridSpacing = 1;

  /** Throws when the browser cannot create a WebGL2 context. */
  constructor(private readonly canvas: HTMLCanvasElement, private readonly onContextChange?: (lost: boolean) => void) {
    this.#renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
    this.#renderer.autoClear = false;
    canvas.addEventListener("webglcontextlost", this.#onLost);
    canvas.addEventListener("webglcontextrestored", this.#onRestored);
  }

  info(): RendererInfo {
    const gl = this.#renderer.getContext() as WebGL2RenderingContext;
    let renderer = String(gl.getParameter(gl.RENDERER));
    let vendor = String(gl.getParameter(gl.VENDOR));
    // Some browsers report only a generic name; ask for the real GPU only then (Firefox warns on the extension).
    if (/^webkit webgl$/i.test(renderer)) {
      const debug = gl.getExtension("WEBGL_debug_renderer_info");
      if (debug) {
        renderer = String(gl.getParameter(debug.UNMASKED_RENDERER_WEBGL));
        vendor = String(gl.getParameter(debug.UNMASKED_VENDOR_WEBGL));
      }
    }
    return {
      renderer, vendor, version: String(gl.getParameter(gl.VERSION)),
      maxTextureSize: Number(gl.getParameter(gl.MAX_TEXTURE_SIZE)), maxSamples: Number(gl.getParameter(gl.MAX_SAMPLES)),
    };
  }

  /** Size the drawing buffer to the canvas's CSS size at the device pixel ratio. */
  resize(width: number, height: number, pixelRatio: number): void {
    this.#height = height;
    this.#renderer.setPixelRatio(pixelRatio);
    this.#renderer.setSize(width, height, false);
    this.#clearAll = true;
    this.invalidate();
  }

  setLayout(rects: readonly SlotRect[]): void { this.#rects = rects; this.#clearAll = true; this.invalidate(); }
  /** States are immutable values, so only the viewports whose state object changed are redrawn. */
  setStates(states: readonly ViewState[]): void {
    const previous = this.#states;
    this.#states = states;
    states.forEach((state, slot) => { if (state !== previous[slot]) this.invalidate(slot); });
  }

  setGrid(grid: GridSettings, visible: boolean): void {
    this.#gridVisible = visible;
    this.#gridSpacing = grid.spacing;
    this.#disposeGrids();
    for (const plane of GRID_PLANES) {
      const lines = gridLines(grid, plane);
      const make = (positions: Float32Array, color: number) => {
        const geometry = new BufferGeometry();
        geometry.setAttribute("position", new Float32BufferAttribute(positions, 3));
        const line = new LineSegments(geometry, new LineBasicMaterial({ color }));
        line.layers.set(PLANE_LAYERS[plane]);
        line.frustumCulled = false;
        this.#scene.add(line);
        return line;
      };
      this.#grids.set(plane, { minor: make(lines.minor, VIEWPORT_COLORS.minor), major: make(lines.major, VIEWPORT_COLORS.major), axes: make(lines.axes, VIEWPORT_COLORS.axes) });
    }
    this.invalidate();
  }

  /** Redraw one viewport, or all of them, on the next animation frame. */
  invalidate(slot?: number): void {
    if (slot === undefined) for (const rect of this.#rects) this.#dirty.add(rect.slot);
    else this.#dirty.add(slot);
    if (this.#frame === 0 && !this.#lost) this.#frame = requestAnimationFrame(this.#draw);
  }

  dispose(): void {
    cancelAnimationFrame(this.#frame);
    this.canvas.removeEventListener("webglcontextlost", this.#onLost);
    this.canvas.removeEventListener("webglcontextrestored", this.#onRestored);
    this.#disposeGrids();
    this.#renderer.dispose();
  }

  #disposeGrids(): void {
    for (const objects of this.#grids.values()) {
      for (const line of Object.values(objects)) { this.#scene.remove(line); line.geometry.dispose(); (line.material as LineBasicMaterial).dispose(); }
    }
    this.#grids.clear();
  }

  readonly #draw = (): void => {
    this.#frame = 0;
    if (this.#lost) return;
    const renderer = this.#renderer;
    if (this.#clearAll) {
      renderer.setScissorTest(false);
      renderer.setClearColor(0x000000, 0);
      renderer.clear();
      this.#clearAll = false;
    }
    renderer.setScissorTest(true);
    renderer.setClearColor(new Color(VIEWPORT_COLORS.background), 1);
    for (const rect of this.#rects) {
      const state = this.#states[rect.slot];
      if (!this.#dirty.has(rect.slot) || !state || rect.width < 1 || rect.height < 1) continue;
      const y = this.#height - rect.y - rect.height;
      renderer.setViewport(rect.x, y, rect.width, rect.height);
      renderer.setScissor(rect.x, y, rect.width, rect.height);
      renderer.clear();
      const plane = gridPlaneFor(viewType(state));
      const grid = this.#grids.get(plane);
      if (grid && this.#gridVisible) {
        grid.minor.visible = pixelsPerUnit(state, rect.height) * this.#gridSpacing >= MIN_MINOR_SPACING_PX;
        renderer.render(this.#scene, this.#camera(state, rect, PLANE_LAYERS[plane]));
      }
    }
    this.#dirty.clear();
  };

  #camera(state: ViewState, rect: SlotRect, layer: number): OrthographicCamera | PerspectiveCamera {
    const frame = cameraFrame(state);
    const aspect = rect.width / rect.height;
    const camera = state.kind === "ortho" ? this.#ortho : this.#perspective;
    if (state.kind === "ortho") {
      const ortho = camera as OrthographicCamera;
      ortho.left = -state.halfHeight * aspect; ortho.right = state.halfHeight * aspect;
      ortho.top = state.halfHeight; ortho.bottom = -state.halfHeight;
      const distance = Math.max(1e4, state.halfHeight * 100);
      ortho.near = 1; ortho.far = distance * 2;
    } else {
      const perspective = camera as PerspectiveCamera;
      perspective.fov = state.fov; perspective.aspect = aspect;
      perspective.near = Math.max(1e-4, state.distance * 1e-3); perspective.far = state.distance * 1e3;
    }
    camera.position.set(...frame.position);
    camera.up.set(...frame.up);
    camera.lookAt(...state.target);
    camera.updateProjectionMatrix();
    camera.layers.set(0);
    camera.layers.enable(layer);
    return camera;
  }

  readonly #onLost = (event: Event): void => {
    event.preventDefault();
    this.#lost = true;
    cancelAnimationFrame(this.#frame);
    this.#frame = 0;
    this.onContextChange?.(true);
  };

  readonly #onRestored = (): void => {
    this.#lost = false;
    this.#clearAll = true;
    this.onContextChange?.(false);
    this.invalidate();
  };
}
