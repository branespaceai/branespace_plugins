/**
 * A saved scene shown live inside a conversation's card: read-only, in one GPU context, drawn only when something
 * changes, and navigated with the Studio's own view math. Contextual frames get no worker, so the file is decoded
 * and its objects evaluated in this frame's thread, which gives the page a turn every few milliseconds; the build
 * then reuses those evaluations. A scene past the face budget shows its objects' boxes instead. Nothing here
 * animates (a fit or a key press jumps), so reduced motion needs no switch of its own.
 */
import {
  ACESFilmicToneMapping, AgXToneMapping, BasicShadowMap, BoxGeometry, Color, DirectionalLight, EdgesGeometry, LinearToneMapping,
  LineBasicMaterial, LineSegments, NeutralToneMapping, Scene as ThreeScene, WebGLRenderer, type Light, type ToneMapping as ThreeToneMapping,
} from "three";
import { sceneAt } from "../document/animation";
import { isGeometry, type CameraNode } from "../document/nodes";
import { exposureScale, type Scene, type ToneMapping } from "../document/scene";
import { decodeSceneFile, SceneFileError } from "../files/scene/sceneFile";
import { faceCount } from "../geometry/mesh/polymesh";
import { inWorld } from "../hierarchy/links";
import { shownMesh } from "../hierarchy/world";
import { ComputeClient } from "../platform/compute/client";
import { MAX_PREVIEW_FILE_BYTES } from "../platform/host/view";
import { MapTextures } from "../textures/cache";
import { MAP_SLOTS } from "../textures/maps";
import { viewCamera, type ViewCamera } from "../viewports/camera";
import { cameraView } from "../viewports/cameraViews";
import { sceneBounds } from "../viewports/extents";
import { dragZoomFactor, gestureFor, orbitView, ORBIT_RATE, panView, wheelFactor, zoomView, type NavigationMode } from "../viewports/navigation";
import { cameraFrame, homeView, type Vec3, type ViewState } from "../viewports/views";
import { aimDefaultLight } from "./lighting";
import { buildRenderScene, fitSunShadows, type RenderScene } from "./renderScene";

/** Past this many faces a card shows each object as its box. */
export const PREVIEW_FACE_BUDGET = 2_000_000;
/** Picture maps in a card, pixels a side (the Studio's renders use 1,024). */
export const PREVIEW_MAP_SIZE = 512;
/** Shadow maps in a card, pixels a side at most; only one light keeps its shadows. */
export const PREVIEW_SHADOW_SIZE = 1024;
/** A card draws at most this many device pixels to a CSS pixel. */
export const MAX_PREVIEW_PIXEL_RATIO = 2;
/** How long the frame works before it gives the page a turn, in milliseconds. */
const SLICE_MS = 8;
/** An arrow key turns the view by 15 degrees, as so many pixels of an orbit drag. */
const KEY_TURN = (15 * Math.PI) / 180 / ORBIT_RATE;
const KEY_ZOOM = 1.25;
/** Room a fit leaves round the objects, as a factor of the distance that just fits them. */
const FIT_MARGIN = 1.08;
const BOX_COLOR = 0xd9d9d9;

/** The tone mappings as the Studio's renders apply them (render.ts); the record type keeps both tables complete. */
const TONE_MAPPERS: Readonly<Record<ToneMapping, ThreeToneMapping>> = {
  none: LinearToneMapping, neutral: NeutralToneMapping, agx: AgXToneMapping, filmic: ACESFilmicToneMapping,
};

export type PreviewRenderer = Pick<WebGLRenderer, "capabilities" | "shadowMap" | "toneMapping" | "toneMappingExposure" | "setPixelRatio"
  | "setSize" | "render" | "dispose" | "forceContextLoss">;

export interface CardPreviewOptions {
  /** Makes the GPU context on the preview's canvas; tests pass a stand-in. */
  readonly createRenderer?: (canvas: HTMLCanvasElement) => PreviewRenderer;
  readonly faceBudget?: number;
  /** Runs a draw before the next paint; tests run it at once. */
  readonly schedule?: (draw: () => void) => void;
}

interface Press { readonly button: number; readonly altKey: boolean; readonly ctrlKey: boolean; readonly metaKey: boolean; readonly shiftKey: boolean }

/** What a press does in a card, which has no tools: the Studio's Alt gestures, else a plain drag orbits, Shift pans and the right button zooms. */
export function previewGesture(press: Press): NavigationMode | undefined {
  const studio = gestureFor(press);
  if (studio) return studio;
  if (press.button === 0) return press.shiftKey ? "pan" : "orbit";
  return press.button === 2 ? "zoom" : undefined;
}

/** The objects' world bounds, or every shown thing's when the scene has no objects. */
function previewBounds(scene: Scene) {
  return sceneBounds(scene, new Set(scene.nodes.filter(isGeometry).map((node) => node.id))) ?? sceneBounds(scene);
}

/**
 * The view turned as it is, aimed at the middle of the objects' box and moved in until the box's corners just fit
 * the card: a room-wide, flat scene fills the card, where the Studio's sphere-based Zoom Extents leaves it small.
 */
export function fitted(scene: Scene, view: ViewState, aspect: number): ViewState {
  const bounds = previewBounds(scene);
  if (!bounds || view.kind !== "perspective") return view;
  const { min, max } = bounds;
  const target: Vec3 = [(min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2];
  const { right, up, forward } = cameraFrame({ ...view, target });
  const tanUp = Math.tan(((view.fov / 2) * Math.PI) / 180);
  const tanAcross = tanUp * (Number.isFinite(aspect) && aspect > 0 ? aspect : 1);
  let distance = 0;
  for (let index = 0; index < 8; index += 1) {
    const corner: Vec3 = [(index & 1 ? max[0] : min[0]) - target[0], (index & 2 ? max[1] : min[1]) - target[1], (index & 4 ? max[2] : min[2]) - target[2]];
    const along = (axis: Vec3) => corner[0] * axis[0] + corner[1] * axis[1] + corner[2] * axis[2];
    // The camera stands `distance` behind the target, so a corner lies `distance + along(forward)` in front of it.
    distance = Math.max(distance, Math.max(Math.abs(along(right)) / tanAcross, Math.abs(along(up)) / tanUp) - along(forward));
  }
  return distance > 0 ? { ...view, target, distance: distance * FIT_MARGIN } : { ...view, target };
}

/** Where a card starts: the scene's first shown camera as it stands, else the classic Perspective view fitted to the objects. */
export function initialView(scene: Scene, aspect: number): ViewState {
  const camera = scene.nodes.find((node): node is CameraNode => node.type === "camera" && !node.hidden);
  return camera ? cameraView(inWorld(scene, camera), aspect) : fitted(scene, homeView("perspective", scene.grid), aspect);
}

/** Each shown object as the outline of its box, for a scene too large to show in full. */
function boxesOf(scene: Scene): { readonly scene: ThreeScene; dispose(): void } {
  const root = new ThreeScene();
  root.background = new Color(scene.environment.background);
  const material = new LineBasicMaterial({ color: BOX_COLOR });
  const geometries: EdgesGeometry[] = [];
  for (const node of scene.nodes) {
    if (!isGeometry(node) || node.hidden) continue;
    const bounds = sceneBounds(scene, new Set([node.id]));
    if (!bounds) continue;
    const { min, max } = bounds;
    const box = new BoxGeometry(Math.max(max[0] - min[0], 1e-6), Math.max(max[1] - min[1], 1e-6), Math.max(max[2] - min[2], 1e-6));
    const edges = new EdgesGeometry(box);
    box.dispose();
    geometries.push(edges);
    const lines = new LineSegments(edges, material);
    lines.position.set((min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2);
    root.add(lines);
  }
  return { scene: root, dispose: () => { for (const geometry of geometries) geometry.dispose(); material.dispose(); } };
}

const pageTurn = () => new Promise<void>((resolve) => { setTimeout(resolve, 0); });
const nextPaint = (draw: () => void) => {
  if (typeof requestAnimationFrame === "function") requestAnimationFrame(() => draw());
  else setTimeout(draw, 16);
};
const faces = (count: number) => (count >= 1e6 ? `${(count / 1e6).toFixed(1)} million` : count.toLocaleString("en-US"));

export class CardPreview {
  readonly #host: HTMLElement;
  readonly #canvas = document.createElement("canvas");
  readonly #status = document.createElement("p");
  readonly #options: CardPreviewOptions;
  readonly #cleanups: (() => void)[] = [];
  #renderer: PreviewRenderer | undefined;
  #built: RenderScene | undefined;
  #shown: { readonly scene: ThreeScene; dispose(): void } | undefined;
  #textures: MapTextures | undefined;
  #scene: Scene | undefined;
  #view: ViewState | undefined;
  #camera: ViewCamera | undefined;
  #defaults: DirectionalLight[] = [];
  #drag: { readonly id: number; readonly mode: NavigationMode; x: number; y: number } | undefined;
  #size = { width: 1, height: 1 };
  #pending = false;
  #stale = false;
  #visible = true;
  #lost = false;
  #disposed = false;
  /** How many draws reached the GPU, for tests and the harness. */
  draws = 0;

  constructor(host: HTMLElement, options: CardPreviewOptions = {}) {
    this.#host = host;
    this.#options = options;
    Object.assign(host.style, { position: "relative", width: "100%", height: "100%", overflow: "hidden", background: "#1e1f22" });
    const canvas = this.#canvas;
    Object.assign(canvas.style, { display: "block", width: "100%", height: "100%", outline: "none", touchAction: "none" });
    canvas.tabIndex = 0;
    canvas.setAttribute("role", "application");
    canvas.setAttribute("aria-roledescription", "3D preview");
    const status = this.#status;
    status.setAttribute("role", "status");
    Object.assign(status.style, {
      position: "absolute", left: "8px", bottom: "8px", margin: "0", maxWidth: "calc(100% - 16px)", padding: "3px 8px", borderRadius: "6px",
      font: "12px/1.4 system-ui, sans-serif", color: "#f2f2f2", background: "rgb(16 16 20 / 0.72)", pointerEvents: "none",
    });
    status.hidden = true;
    host.append(canvas, status);
    this.#listen(canvas, "pointerdown", this.#press);
    this.#listen(canvas, "pointermove", this.#move);
    this.#listen(canvas, "pointerup", this.#release);
    this.#listen(canvas, "pointercancel", this.#release);
    this.#listen(canvas, "wheel", this.#wheel, { passive: false });
    this.#listen(canvas, "dblclick", this.#fit);
    this.#listen(canvas, "keydown", this.#key);
    this.#listen(canvas, "contextmenu", (event: Event) => event.preventDefault());
    this.#listen(canvas, "focus", () => { canvas.style.boxShadow = "inset 0 0 0 2px #5b9cff"; });
    this.#listen(canvas, "blur", () => { canvas.style.boxShadow = "none"; });
    // The graphics card may take the context away; the card then says so and never retries by itself.
    this.#listen(canvas, "webglcontextlost", () => this.#loseContext());
    this.#listen(document, "visibilitychange", () => { if (document.visibilityState === "visible" && this.#stale) this.requestDraw(); });
    if (typeof ResizeObserver === "function") {
      const sizes = new ResizeObserver(() => this.#resize());
      sizes.observe(host);
      this.#cleanups.push(() => sizes.disconnect());
    }
    if (typeof IntersectionObserver === "function") {
      // A card scrolled out of the list draws nothing until it is back.
      const seen = new IntersectionObserver((entries) => {
        this.#visible = entries.some((entry) => entry.isIntersecting);
        if (this.#visible && this.#stale) this.requestDraw();
      });
      seen.observe(canvas);
      this.#cleanups.push(() => seen.disconnect());
    }
  }

  get canvas(): HTMLCanvasElement { return this.#canvas; }
  get view(): ViewState | undefined { return this.#view; }
  get status(): string { return this.#status.hidden ? "" : this.#status.textContent ?? ""; }

  /** Decodes the file and shows it; a file that cannot be shown leaves the reason in the card. */
  async show(file: Blob, name: string): Promise<void> {
    this.#label(name);
    if (file.size > MAX_PREVIEW_FILE_BYTES) { this.fail("The file is larger than a card previews (16 MiB)."); return; }
    this.#setStatus(`Opening ${name}...`);
    let saved: Scene;
    try {
      saved = (await decodeSceneFile(file, new ComputeClient())).scene;
    } catch (error) {
      this.fail(error instanceof SceneFileError ? error.message : "The scene could not be shown.");
      return;
    }
    if (!this.#disposed) await this.present(saved, name);
  }

  /** Shows a scene already in memory: a file just decoded, or the scene a tool result's card builds. */
  async present(saved: Scene, name: string): Promise<void> {
    this.#label(name);
    try {
      // Keyed objects stand as at the start of the active time segment; the preview never plays.
      const scene = sceneAt(saved, saved.time.start);
      const total = await this.#evaluate(scene);
      if (this.#disposed) return;
      const renderer = this.#ensureRenderer();
      if (!renderer) return;
      this.#resize();
      const view = initialView(scene, this.#aspect());
      if (total > (this.#options.faceBudget ?? PREVIEW_FACE_BUDGET)) {
        this.#shown = boxesOf(scene);
        this.#setStatus(`Simplified preview: ${faces(total)} faces`);
      } else {
        const textures = new MapTextures({ size: PREVIEW_MAP_SIZE, anisotropy: Math.min(4, renderer.capabilities.getMaxAnisotropy()), onReady: () => this.requestDraw() });
        this.#textures = textures;
        for (const material of scene.materials) for (const slot of MAP_SLOTS) textures.channel(material, slot);
        await textures.ready();
        if (this.#disposed) return;
        this.#built = this.#build(scene, view, renderer, textures);
        this.#shown = this.#built;
        this.#setStatus("");
      }
      this.#scene = scene;
      this.#view = view;
      this.requestDraw();
    } catch {
      this.fail("The scene could not be shown.");
    }
  }

  #label(name: string): void {
    this.#canvas.setAttribute("aria-label", `${name} in 3D. Drag to turn, Shift-drag to move, click and scroll to zoom, double-click to fit.`);
  }

  /** Shows why there is nothing to see and lets the GPU context go. */
  fail(message: string): void {
    this.#releaseGpu();
    this.#setStatus(message);
  }

  requestDraw(): void {
    if (this.#pending || this.#disposed || this.#lost) return;
    this.#pending = true;
    (this.#options.schedule ?? nextPaint)(() => { this.#pending = false; this.#draw(); });
  }

  dispose(): void {
    if (this.#disposed) return;
    this.#disposed = true;
    for (const cleanup of this.#cleanups.splice(0)) cleanup();
    this.#releaseGpu();
    this.#canvas.remove();
    this.#status.remove();
  }

  /** Evaluates every shown object once, giving the page a turn between slices, and counts the faces. */
  async #evaluate(scene: Scene): Promise<number> {
    let total = 0, slice = performance.now();
    for (const node of scene.nodes) {
      if (!isGeometry(node) || node.hidden) continue;
      const mesh = shownMesh(scene, node);
      if (mesh) total += faceCount(mesh);
      if (performance.now() - slice > SLICE_MS) {
        await pageTurn();
        if (this.#disposed) return total;
        slice = performance.now();
      }
    }
    return total;
  }

  #build(scene: Scene, view: ViewState, renderer: PreviewRenderer, textures: MapTextures): RenderScene {
    const built = buildRenderScene(scene, {
      shadows: scene.render.shadows, frame: cameraFrame(view), orthographic: false, transparent: false,
      maxShadowSize: PREVIEW_SHADOW_SIZE, shadowQuality: 1, textures,
    });
    // A card is small: only the first light that casts shadows keeps them, so there is one shadow map at most.
    let caster = false;
    built.scene.traverse((object) => {
      const light = object as Light;
      if (!light.isLight || !light.castShadow) return;
      if (caster) light.castShadow = false;
      caster = true;
    });
    // Without lights of its own a scene has the default key and fill, which follow the view as in the Studio's viewports.
    this.#defaults = built.scene.children.filter((child): child is DirectionalLight => child instanceof DirectionalLight && child.name === "");
    renderer.shadowMap.enabled = scene.render.shadows && caster;
    renderer.shadowMap.type = BasicShadowMap;
    renderer.toneMapping = TONE_MAPPERS[scene.render.toneMapping];
    renderer.toneMappingExposure = exposureScale(scene.render);
    return built;
  }

  #ensureRenderer(): PreviewRenderer | undefined {
    if (this.#renderer) return this.#renderer;
    try {
      this.#renderer = this.#options.createRenderer?.(this.#canvas)
        ?? new WebGLRenderer({ canvas: this.#canvas, antialias: true, alpha: false, powerPreference: "low-power" });
    } catch {
      this.fail("This browser could not draw the scene in 3D.");
      return undefined;
    }
    return this.#renderer;
  }

  #draw(): void {
    const renderer = this.#renderer, shown = this.#shown, view = this.#view;
    if (!renderer || !shown || !view || this.#disposed || this.#lost) return;
    if (!this.#visible || document.visibilityState === "hidden") { this.#stale = true; return; }
    const built = this.#built;
    const reach = built ? built.bounds.center.length() + built.bounds.radius : 0;
    const { camera, frame } = viewCamera(view, this.#aspect(), reach, this.#camera);
    this.#camera = camera;
    if (this.#defaults[0]) aimDefaultLight(this.#defaults[0], frame, "key");
    if (this.#defaults[1]) aimDefaultLight(this.#defaults[1], frame, "fill");
    if (built && renderer.shadowMap.enabled) fitSunShadows(built, camera);
    renderer.render(shown.scene, camera);
    this.#stale = false;
    this.draws += 1;
  }

  #resize(): void {
    const rect = this.#host.getBoundingClientRect();
    this.#size = { width: Math.max(1, Math.round(rect.width)), height: Math.max(1, Math.round(rect.height)) };
    if (!this.#renderer) return;
    this.#renderer.setPixelRatio(Math.min(globalThis.devicePixelRatio || 1, MAX_PREVIEW_PIXEL_RATIO));
    this.#renderer.setSize(this.#size.width, this.#size.height, false);
    this.requestDraw();
  }

  #aspect(): number { return this.#size.width / this.#size.height; }

  #setView(view: ViewState): void {
    this.#view = view;
    this.requestDraw();
  }

  #ndc(event: { clientX: number; clientY: number }): { x: number; y: number } {
    const rect = this.#canvas.getBoundingClientRect();
    return { x: ((event.clientX - rect.left) / Math.max(1, rect.width)) * 2 - 1, y: 1 - ((event.clientY - rect.top) / Math.max(1, rect.height)) * 2 };
  }

  #navigate(mode: NavigationMode, dx: number, dy: number, at: { clientX: number; clientY: number }): void {
    const view = this.#view;
    if (!view) return;
    this.#setView(mode === "orbit" ? orbitView(view, dx, dy)
      : mode === "pan" ? panView(view, dx, dy, this.#size.height)
        : zoomView(view, dragZoomFactor(dx, dy), this.#ndc(at), this.#aspect()));
  }

  readonly #press = (event: PointerEvent) => {
    const mode = previewGesture(event);
    if (!this.#view || !mode) return;
    event.preventDefault();
    this.#canvas.focus({ preventScroll: true });
    this.#canvas.setPointerCapture?.(event.pointerId);
    this.#drag = { id: event.pointerId, mode, x: event.clientX, y: event.clientY };
  };

  readonly #move = (event: PointerEvent) => {
    const drag = this.#drag;
    if (!drag || drag.id !== event.pointerId) return;
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    drag.x = event.clientX;
    drag.y = event.clientY;
    if (dx !== 0 || dy !== 0) this.#navigate(drag.mode, dx, dy, event);
  };

  readonly #release = (event: PointerEvent) => {
    if (this.#drag?.id === event.pointerId) this.#drag = undefined;
  };

  /** Until a click puts the preview in focus, the wheel scrolls the list of cards around it. */
  readonly #wheel = (event: WheelEvent) => {
    const view = this.#view;
    if (!view || !document.hasFocus() || document.activeElement !== this.#canvas) return;
    event.preventDefault();
    this.#setView(zoomView(view, wheelFactor(event.deltaY, event.deltaMode), this.#ndc(event), this.#aspect()));
  };

  readonly #fit = () => {
    if (this.#scene && this.#view) this.#setView(fitted(this.#scene, this.#view, this.#aspect()));
  };

  readonly #key = (event: KeyboardEvent) => {
    const view = this.#view;
    if (!view || event.altKey || event.ctrlKey || event.metaKey) return;
    const turns: Readonly<Record<string, readonly [number, number]>> = {
      ArrowLeft: [-KEY_TURN, 0], ArrowRight: [KEY_TURN, 0], ArrowUp: [0, -KEY_TURN], ArrowDown: [0, KEY_TURN],
    };
    const turn = turns[event.key];
    const centre = { x: 0, y: 0 };
    if (turn) this.#setView(orbitView(view, turn[0], turn[1]));
    else if (event.key === "+" || event.key === "=") this.#setView(zoomView(view, 1 / KEY_ZOOM, centre, this.#aspect()));
    else if (event.key === "-" || event.key === "_") this.#setView(zoomView(view, KEY_ZOOM, centre, this.#aspect()));
    else if (event.key === "Home") this.#fit();
    else if (event.key === "Escape") this.#canvas.blur();
    else return;
    event.preventDefault();
  };

  #loseContext(): void {
    this.#lost = true;
    this.#setStatus("3D is unavailable: the graphics card stopped this preview.");
  }

  #releaseGpu(): void {
    // What is shown is the built scene or the boxes in its place, so disposing it once frees either.
    this.#shown?.dispose();
    this.#shown = undefined;
    this.#built = undefined;
    this.#textures?.dispose();
    this.#textures = undefined;
    this.#defaults = [];
    const renderer = this.#renderer;
    this.#renderer = undefined;
    if (renderer) {
      renderer.dispose();
      renderer.forceContextLoss();
    }
  }

  #setStatus(message: string): void {
    this.#status.textContent = message;
    this.#status.hidden = !message;
  }

  #listen<E extends Event>(target: EventTarget, type: string, handler: (event: E) => void, options?: AddEventListenerOptions): void {
    const listener = handler as EventListener;
    target.addEventListener(type, listener, options);
    this.#cleanups.push(() => target.removeEventListener(type, listener, options));
  }
}
