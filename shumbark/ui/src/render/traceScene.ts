/**
 * The scene as the Path Tracer reads it: every rendered triangle in world space with its corners' normals and
 * texture coordinates and its surface, the maps the surfaces wear, how brightly each triangle glows (area
 * lights' panels among them), the other lights with their sizes, what lies behind and the fog before it, the
 * camera with its lens and a distance to nudge rays off surfaces. It
 * comes from the render scene the scanline renderer draws, so both agree on the geometry, the surfaces three.js's
 * physical material makes of each material and its maps, the lights and the framing.
 */
import {
  AmbientLight, Color, DirectionalLight, Matrix3, Mesh, MeshPhysicalMaterial, PerspectiveCamera, PointLight, SpotLight, Vector3, type BufferAttribute, type Matrix4,
  type Object3D, type Texture,
} from "three";
import type { LightNode, Vec3 } from "../document/nodes";
import { METRES_PER_UNIT, type RenderSettings, type Scene, type Units } from "../document/scene";
import { rotationQuaternion, transformMatrix } from "../document/transforms";
import { bool, num } from "../geometry/objects/params";
import type { MapTextures } from "../textures/cache";
import { PROFILE_PHI, PROFILE_THETA, profileGrid, type ProfileGrid } from "../textures/ies";
import { pictureTables, type EnvironmentPicture, type EnvironmentTables } from "../textures/environment";
import { SUN_SPREAD } from "./daylight";
import { horizontalFov } from "../viewports/cameraViews";
import { cameraFrame, type ViewState } from "../viewports/views";
import { environmentPicture, panelGlow, sceneLightNodes, skyLight } from "./lighting";
import { renderCamera } from "./render";
import { buildRenderScene } from "./renderScene";

/** Texels of four floats each record takes in the shader's data textures. */
export const SURFACE_TEXELS = 14;
export const LIGHT_TEXELS = 5;
export const LIGHT_KINDS = { point: 0, spot: 1, directional: 2 } as const;
/**
 * A surface's flags: it is a light's face, which shines on one side and is seen only from that side, and which
 * shadows pass; the camera does not see it; it wears maps; it has a coat, sheen or absorption; its Normal map's
 * green points down.
 */
export const SURFACE_FLAGS = { face: 1, hidden: 2, maps: 4, layers: 8, flipGreen: 16 } as const;
/** The film the cameras' lenses are worked out for, in millimetres across, as the classic modeller's cameras assume. */
const FILM_WIDTH = 36;

/** The sky's colours as stored (sRGB, 0 to 1) and how strongly it lights the scene: 0 when it only shows. */
export interface TraceSky {
  readonly zenith: Vec3;
  readonly horizon: Vec3;
  readonly ground: Vec3;
  readonly light: number;
}

export interface TraceScene {
  /** Nine floats a triangle: its corners in world space. */
  readonly positions: Float32Array;
  /** Nine floats a triangle: its corners' normals in world space. */
  readonly normals: Float32Array;
  /** Six floats a triangle, its corners' texture coordinates, where any surface wears a map; empty otherwise. */
  readonly uvs: Float32Array;
  /** Each triangle's surface. */
  readonly surfaceOf: Uint32Array;
  /** SURFACE_TEXELS × 4 floats a surface (see `surfaceValues`). */
  readonly surfaces: Float32Array;
  /** The map textures the surfaces wear, by their layer. */
  readonly maps: readonly Texture[];
  /** Each triangle's area times its brightness where it glows, so the brightest glow is sampled most; empty when none does. */
  readonly glow: Float32Array;
  /** LIGHT_TEXELS × 4 floats a light (see `lightValues`). */
  readonly lights: Float32Array;
  /** The light profiles the lights shine by, PROFILE_PHI rows of PROFILE_THETA values each; empty when none does. */
  readonly profiles: Float32Array;
  /** How often direct light is sought from glowing triangles and from the picture round the scene; the other lights take the rest (see `lightPicks`). */
  readonly picks: { readonly glow: number; readonly env: number };
  readonly sky?: TraceSky;
  /** A picture round the scene (a Daylight's sky or an HDRI) in place of the sky and the background, with tables for choosing its brightest ways. */
  readonly environment?: { readonly picture: EnvironmentPicture; readonly turn: number; readonly strength: number; readonly tables: EnvironmentTables };
  /** The background colour in linear light, which camera rays and mirrors see where there is no sky. */
  readonly background: Vec3;
  /** Light from every direction in linear light: the ambient light, which surfaces receive where nothing blocks it. */
  readonly ambient: Vec3;
  /** Fog over what a view with a viewpoint sees, as the scanline renderer draws it, its colour in linear light. */
  readonly fog?: { readonly exponential: boolean; readonly color: Vec3; readonly near: number; readonly far: number };
  readonly cameraWorld: Matrix4;
  readonly projectionInverse: Matrix4;
  /**
   * How wide a pixel of the picture is, in scene units, at a distance from the camera: `size` plus `spread` times
   * the distance. Bumps tilt with the height across a pixel, as three.js's bump mapping does on screen.
   */
  readonly pixel: { readonly size: number; readonly spread: number };
  /** A perspective view's lens for depth of field: its radius and the distance it focuses at, in scene units. */
  readonly lens?: { readonly radius: number; readonly focus: number };
  /** How far rays start off the surface they leave, in scene units. */
  readonly epsilon: number;
  /** How far what renders reaches from the origin, which places the render camera. */
  readonly reach: number;
}

/** What of the traced scene follows the view: the camera, how wide its pixels are, its lens and the fog it sees. */
type TraceView = Pick<TraceScene, "cameraWorld" | "projectionInverse" | "pixel" | "lens" | "fog">;

/**
 * A surface's fourteen texels, three.js's physical material's terms before its maps: the base colour and
 * opacity; the reflectance a dielectric has head on and its Specular Level (metal takes its reflectance from the
 * mapped colour in the shader); the light it gives off and its roughness; how much light it lets through, its
 * index of refraction, whether it is a thin pane (no thickness) and its metalness; its coat and the coat's
 * roughness, its sheen's roughness and its flags (SURFACE_FLAGS); its sheen's colour; how much of the light
 * inside it each scene unit takes, by colour; then each map's layer (-1 for none) and tiling with a value of its
 * own: Diffuse Color, Bump (its scale), roughness, metalness, Normal (its scale), the glow and the Opacity map.
 */
export function surfaceValues(material: MeshPhysicalMaterial, layerOf: (texture: Texture | null) => number = () => -1): number[] {
  const { color, metalness, specularIntensity: level, specularColor, ior } = material;
  const dielectric = ((ior - 1) / (ior + 1)) ** 2;
  const emission = material.emissive.clone().multiplyScalar(material.emissiveIntensity);
  const map = (texture: Texture | null, own = 0) => [layerOf(texture), ...(texture ? [texture.repeat.x, texture.repeat.y, own] : [1, 1, 0])];
  const maps = [
    map(material.map), map(material.bumpMap, material.bumpScale), map(material.roughnessMap), map(material.metalnessMap),
    map(material.normalMap, material.normalScale.x), map(material.emissiveMap), map(material.alphaMap),
  ];
  // Light inside absorbing glass falls to its colour after its distance: by e to the minus this much a scene unit.
  const distance = material.attenuationDistance, absorbs = material.transmission > 0 && material.thickness > 0 && distance > 0 && Number.isFinite(distance);
  const absorption = [material.attenuationColor.r, material.attenuationColor.g, material.attenuationColor.b].map((channel) => (absorbs ? -Math.log(Math.max(channel, 1e-4)) / distance : 0));
  const sheen = material.sheenColor.clone().multiplyScalar(material.sheen);
  const flags = (maps.some(([layer]) => layer! >= 0) ? SURFACE_FLAGS.maps : 0) | (material.clearcoat > 0 || material.sheen > 0 || absorbs ? SURFACE_FLAGS.layers : 0)
    | (material.normalMap && material.normalScale.y < 0 ? SURFACE_FLAGS.flipGreen : 0);
  return [
    color.r, color.g, color.b, material.transparent ? material.opacity : 1,
    ...[specularColor.r, specularColor.g, specularColor.b].map((tint) => Math.min(dielectric * tint, 1) * level), level,
    emission.r, emission.g, emission.b, material.roughness,
    material.transmission, ior, material.transmission > 0 && material.thickness === 0 ? 1 : 0, metalness,
    material.clearcoat, material.clearcoatRoughness, material.sheenRoughness, flags,
    sheen.r, sheen.g, sheen.b, 0, ...absorption, 0, ...maps.flat(),
  ];
}

export type TraceSettings = Pick<RenderSettings, "width" | "height" | "transparent" | "depthOfField" | "fStop">;

/** Builds the Path Tracer's view of the scene, framed as `view` shows it in a viewport of `viewportAspect`; `textures` holds the decoded maps. */
const picked = new WeakMap<EnvironmentPicture, EnvironmentTables & { readonly mean: number }>();
export function traceScene(scene: Scene, view: ViewState, viewportAspect: number, settings: TraceSettings, textures?: MapTextures): TraceScene {
  const built = buildRenderScene(scene, {
    shadows: false, cubes: false, frame: cameraFrame(view), orthographic: view.kind === "ortho", transparent: settings.transparent, ...(textures ? { textures } : {}),
  });
  try {
    const reach = built.bounds.center.length() + built.bounds.radius;
    built.scene.updateMatrixWorld(true);
    const panels = sceneLightNodes(scene).filter((node) => node.kind === "area" && bool(node.params, "on"));
    const meshes: Mesh[] = [];
    let total = panels.length * 2;
    built.scene.traverse((object) => {
      // An area light's face in the render scene is the scanline renderer's; here the panel itself shines.
      if (!(object instanceof Mesh) || object.userData.panel) return;
      meshes.push(object);
      for (const group of groupsOf(object)) total += Math.floor(group.count / 3);
    });
    const maps: Texture[] = [];
    const layerOf = (texture: Texture | null) => {
      if (!texture) return -1;
      const index = maps.indexOf(texture);
      return index >= 0 ? index : maps.push(texture) - 1;
    };
    const positions = new Float32Array(total * 9), normals = new Float32Array(total * 9), uvs = new Float32Array(total * 6), surfaceOf = new Uint32Array(total);
    const surfaces: number[] = [];
    const known = new Map<string, number>();
    const surfaceIndex = (values: readonly number[]) => {
      const key = values.join(",");
      let index = known.get(key);
      if (index === undefined) {
        index = known.size;
        known.set(key, index);
        surfaces.push(...values);
      }
      return index;
    };
    const point = new Vector3(), normal = new Vector3(), toWorld = new Matrix3();
    let triangle = 0;
    for (const mesh of meshes) {
      const position = mesh.geometry.getAttribute("position") as BufferAttribute;
      const normalAttribute = mesh.geometry.getAttribute("normal") as BufferAttribute | undefined;
      const uvAttribute = mesh.geometry.getAttribute("uv") as BufferAttribute | undefined;
      const index = mesh.geometry.getIndex();
      const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      toWorld.getNormalMatrix(mesh.matrixWorld);
      for (const group of groupsOf(mesh)) {
        const material = materials[group.materialIndex];
        const surface = surfaceIndex(surfaceValues(material instanceof MeshPhysicalMaterial ? material : new MeshPhysicalMaterial(), layerOf));
        for (let corner = group.start; corner + 2 < group.start + group.count; corner += 3) {
          for (let k = 0; k < 3; k += 1) {
            const vertex = index ? index.getX(corner + k) : corner + k;
            point.fromBufferAttribute(position, vertex).applyMatrix4(mesh.matrixWorld);
            positions.set([point.x, point.y, point.z], triangle * 9 + k * 3);
            if (normalAttribute) normal.fromBufferAttribute(normalAttribute, vertex).applyMatrix3(toWorld).normalize();
            else normal.set(0, 0, 0);
            normals.set([normal.x, normal.y, normal.z], triangle * 9 + k * 3);
            if (uvAttribute) uvs.set([uvAttribute.getX(vertex), uvAttribute.getY(vertex)], triangle * 6 + k * 2);
          }
          surfaceOf[triangle] = surface;
          triangle += 1;
        }
      }
    }
    for (const node of panels) {
      const surface = surfaceIndex(panelValues(panelGlow(node, scene.units), !bool(node.params, "visible")));
      const [corners, shine] = panelCorners(node);
      // Wound so that each triangle's edges cross towards the side the panel shines to.
      const flipped = corners[3]!.clone().sub(corners[0]!).cross(corners[2]!.clone().sub(corners[0]!)).dot(shine) < 0;
      for (const order of flipped ? [[0, 2, 3], [0, 1, 2]] : [[0, 3, 2], [0, 2, 1]]) {
        order.forEach((corner, k) => {
          positions.set(corners[corner]!.toArray(), triangle * 9 + k * 3);
          normals.set(shine.toArray(), triangle * 9 + k * 3);
        });
        surfaceOf[triangle] = surface;
        triangle += 1;
      }
    }
    const surfaceData = new Float32Array(surfaces);
    const radius = Math.max(built.bounds.radius, 1e-3), profiles: ProfileGrid[] = [];
    const { lights, ambient, reach: shines } = lightValues(scene, built.scene, radius, profiles);
    const { sky, background } = scene.environment;
    const lit = skyLight(scene), pictured = environmentPicture(scene);
    let tables = pictured && picked.get(pictured.picture);
    if (pictured && !tables) { tables = { ...pictureTables(pictured.picture), mean: meanLight(pictured.picture) }; picked.set(pictured.picture, tables); }
    const glow = glowOf(positions, surfaceOf, surfaceData);
    // Each kind's light on what lies a scene radius away: glowing faces give π times their area and brightness, over the sphere round them.
    const picks = lightPicks(glow.length > 0 ? glow.reduce((sum, value) => sum + value, 0) / (4 * radius * radius) : undefined,
      pictured && tables ? Math.PI * pictured.strength * tables.mean : undefined, shines);
    picks.lights.forEach((share, index) => { lights[index * LIGHT_TEXELS * 4 + 14] = picks.lights.slice(0, index + 1).reduce((sum, value) => sum + value, 0); lights[index * LIGHT_TEXELS * 4 + 15] = share; });
    if (picks.lights.length > 0) lights[(picks.lights.length - 1) * LIGHT_TEXELS * 4 + 14] = 1;
    return {
      positions, normals, uvs: maps.length > 0 ? uvs : new Float32Array(0), surfaceOf, surfaces: surfaceData, maps, glow,
      lights: new Float32Array(lights), profiles: profileValues(profiles), picks: { glow: picks.glow, env: picks.env },
      ...(sky ? { sky: { zenith: stored(sky.zenith), horizon: stored(sky.horizon), ground: stored(sky.ground), light: lit ? lit.light / 100 : 0 } } : {}),
      ...(pictured && tables ? { environment: { ...pictured, tables } } : {}),
      background: linear(background), ambient, ...traceView(scene, view, viewportAspect, settings, reach),
      // Rays leave a surface by a step that grows with the scene and with how far it stands from the origin, where
      // 32-bit positions are coarser.
      epsilon: Math.max(1e-6, built.bounds.radius * 1e-5, reach * 1e-6), reach,
    };
  } finally {
    built.dispose();
  }
}

/** The camera for `view` in a viewport of `viewportAspect`, framed for the output, with its pixels, lens and fog. */
function traceView(scene: Scene, view: ViewState, viewportAspect: number, settings: TraceSettings, reach: number): TraceView {
  const camera = renderCamera(view, viewportAspect, settings.width / settings.height, reach);
  const fog = view.kind === "ortho" ? undefined : scene.environment.fog;
  const lens = settings.depthOfField && view.kind === "perspective" ? lensOf(view.fov, viewportAspect, settings.fStop, view.distance, scene.units) : undefined;
  return {
    cameraWorld: camera.matrixWorld.clone(), projectionInverse: camera.projectionMatrixInverse.clone(),
    pixel: camera instanceof PerspectiveCamera ? { size: 0, spread: (2 * Math.tan((camera.fov * Math.PI) / 360)) / settings.height }
      : { size: (camera.top - camera.bottom) / camera.zoom / settings.height, spread: 0 },
    ...(lens ? { lens } : {}),
    ...(fog ? { fog: { exponential: fog.type === "exponential", color: linear(fog.color), near: fog.near, far: fog.far } } : {}),
  };
}

/**
 * The traced scene seen from another view or at another size: only what follows the view is worked out again, so
 * the Path Tracer sends nothing else again. Where the light follows the view too (see `lightFollowsView`), another
 * view needs the scene traced again.
 */
export function retraced(traced: TraceScene, scene: Scene, view: ViewState, viewportAspect: number, settings: TraceSettings): TraceScene {
  return { ...traced, lens: undefined, fog: undefined, ...traceView(scene, view, viewportAspect, settings, traced.reach) };
}

/** Whether the scene's light follows the view, as the default lights of a scene without lights, sky light or picture do. */
export const lightFollowsView = (scene: Scene): boolean => sceneLightNodes(scene).length === 0 && !skyLight(scene) && !environmentPicture(scene);

/**
 * The lens of a camera on a 36 mm film with this view's horizontal field of view, opened to `fStop`: its radius
 * in scene units, focused at the distance the view looks at its target from.
 */
export function lensOf(verticalFov: number, viewportAspect: number, fStop: number, focus: number, units: Units): { radius: number; focus: number } {
  const half = (horizontalFov(verticalFov, viewportAspect) * Math.PI) / 360;
  const focal = FILM_WIDTH / 2 / Math.tan(half);
  return { radius: focal / (2 * fStop) / (METRES_PER_UNIT[units] * 1000), focus };
}

/**
 * How often direct light is sought from glowing triangles, from the picture round the scene and from each of the
 * other lights: in step with the light each gives (`glow` and `env` absent where there are none), a quarter of
 * the time evenly, so that a light that is weak overall but near something still lights it without much noise.
 */
export function lightPicks(glow: number | undefined, env: number | undefined, lights: readonly number[]): { glow: number; env: number; lights: number[] } {
  const shares = (weights: readonly number[]) => {
    const total = weights.reduce((sum, value) => sum + value, 0);
    return weights.map((value) => (total > 0 ? 0.75 * (value / total) + 0.25 / weights.length : 1 / weights.length));
  };
  const kinds = [glow, env, lights.length > 0 ? lights.reduce((sum, value) => sum + value, 0) : undefined];
  const present = kinds.flatMap((value, index) => (value === undefined ? [] : [index]));
  const kindShares = shares(present.map((index) => Math.max(0, kinds[index]!)));
  const share = (index: number) => kindShares[present.indexOf(index)] ?? 0;
  return { glow: share(0), env: share(1), lights: lights.length > 0 ? shares(lights.map((value) => Math.max(0, value))) : [] };
}

/** A picture's mean brightness over the sphere, each row weighed by the band of sky it covers. */
function meanLight(picture: EnvironmentPicture): number {
  let total = 0, weights = 0;
  for (let row = 0; row < picture.height; row += 1) {
    const weight = Math.sin(((row + 0.5) / picture.height) * Math.PI);
    for (let at = row * picture.width * 3; at < (row + 1) * picture.width * 3; at += 3) {
      total += (0.2126 * picture.data[at]! + 0.7152 * picture.data[at + 1]! + 0.0722 * picture.data[at + 2]!) * weight;
    }
    weights += weight * picture.width;
  }
  return weights > 0 ? total / weights : 0;
}

/** The profiles' grids one after another, or nothing. */
function profileValues(profiles: readonly ProfileGrid[]): Float32Array {
  const values = new Float32Array(profiles.length * PROFILE_THETA * PROFILE_PHI);
  profiles.forEach((profile, index) => values.set(profile.values, index * PROFILE_THETA * PROFILE_PHI));
  return values;
}

/** An area light's panel in the world, its corners round the way they go, and the way it shines. */
function panelCorners(node: LightNode): [Vector3[], Vector3] {
  const matrix = transformMatrix(node.transform), x = num(node.params, "width") / 2, y = num(node.params, "length") / 2;
  const corners = [[-x, -y], [x, -y], [x, y], [-x, y]].map(([u, v]) => new Vector3(u, v, 0).applyMatrix4(matrix));
  return [corners, new Vector3(0, 0, -1).applyQuaternion(rotationQuaternion(node.transform.rotation))];
}

/** An area light's face: black, giving off its glow on one side, hidden from the camera unless it shows in renders. */
function panelValues(glow: Color, hidden: boolean): number[] {
  return [
    0, 0, 0, 1, 0, 0, 0, 0, glow.r, glow.g, glow.b, 1, 0, 1, 0, 0, 0, 1, 1, SURFACE_FLAGS.face | (hidden ? SURFACE_FLAGS.hidden : 0),
    0, 0, 0, 0, 0, 0, 0, 0, ...Array.from({ length: 7 }, () => [-1, 1, 1, 0]).flat(),
  ];
}

/** Each triangle's area times the brightness of the light its surface gives off, or nothing when no surface glows. */
function glowOf(positions: Float32Array, surfaceOf: Uint32Array, surfaces: Float32Array): Float32Array {
  const glow = new Float32Array(surfaceOf.length);
  let any = false;
  for (let triangle = 0; triangle < surfaceOf.length; triangle += 1) {
    const at = surfaceOf[triangle]! * SURFACE_TEXELS * 4 + 8;
    const brightness = 0.2126 * surfaces[at]! + 0.7152 * surfaces[at + 1]! + 0.0722 * surfaces[at + 2]!;
    if (!(brightness > 0)) continue;
    const p = triangle * 9;
    const a = [positions[p + 3]! - positions[p]!, positions[p + 4]! - positions[p + 1]!, positions[p + 5]! - positions[p + 2]!];
    const b = [positions[p + 6]! - positions[p]!, positions[p + 7]! - positions[p + 1]!, positions[p + 8]! - positions[p + 2]!];
    const area = Math.hypot(a[1]! * b[2]! - a[2]! * b[1]!, a[2]! * b[0]! - a[0]! * b[2]!, a[0]! * b[1]! - a[1]! * b[0]!) / 2;
    glow[triangle] = area * brightness;
    any ||= glow[triangle]! > 0;
  }
  return any ? glow : new Float32Array(0);
}

/** A mesh's runs of corners by material, or all of it as its first material. */
function groupsOf(mesh: Mesh): { start: number; count: number; materialIndex: number }[] {
  const geometry = mesh.geometry;
  const corners = geometry.getIndex()?.count ?? geometry.getAttribute("position").count;
  if (geometry.groups.length === 0) return [{ start: 0, count: corners, materialIndex: 0 }];
  return geometry.groups.map((group) => {
    const start = Math.min(group.start, corners);
    return { start, count: Math.min(group.count, corners - start), materialIndex: group.materialIndex ?? 0 };
  });
}

const stored = (hex: number): Vec3 => [((hex >> 16) & 255) / 255, ((hex >> 8) & 255) / 255, (hex & 255) / 255];
const linear = (hex: number): Vec3 => {
  const color = new Color(hex);
  return [color.r, color.g, color.b];
};

/**
 * The render scene's lights, five texels each: where an omni or spot light stands (or the direction a direct
 * light comes from) and its kind; its colour times its intensity, and its Light Radius (or half its Spread in
 * radians); a spot light's aim, or the way down of its light profile, and the power of the distance its light
 * falls with; the cosines of its falloff and hotspot half-angles, then its running chance of being picked and its
 * own (filled in by `traceScene`); its profile's way across at 0° and its place in `profiles` (-1 for none).
 * Ambient lights become light from every direction, in radiance. `reach` is each light's light on what lies
 * `radius` away, which picks it.
 */
function lightValues(scene: Scene, root: Object3D, radius: number, profiles: ProfileGrid[]): { lights: number[]; ambient: Vec3; reach: number[] } {
  const nodes = new Map(sceneLightNodes(scene).map((node) => [node.id, node]));
  const lights: number[] = [], reach: number[] = [];
  const brightness = (color: Color) => 0.2126 * color.r + 0.7152 * color.g + 0.0722 * color.b;
  const ambient = new Color(0, 0, 0);
  const at = new Vector3(), aim = new Vector3();
  root.traverse((object) => {
    if (object instanceof AmbientLight) {
      ambient.add(object.color.clone().multiplyScalar(object.intensity / Math.PI));
      return;
    }
    if (!(object instanceof PointLight || object instanceof SpotLight || object instanceof DirectionalLight)) return;
    const node = nodes.get(object.name);
    // An area light shines from its panel, glowing triangles of the scene.
    if (node?.kind === "area") return;
    const color = object.color.clone().multiplyScalar(object.intensity);
    object.getWorldPosition(at);
    if (object instanceof DirectionalLight) {
      const toward = at.clone().sub(object.target.getWorldPosition(aim)).normalize();
      const half = node ? ((node.kind === "sun" ? SUN_SPREAD : num(node.params, "spread")) * Math.PI) / 360 : 0;
      lights.push(toward.x, toward.y, toward.z, LIGHT_KINDS.directional, color.r, color.g, color.b, half, 0, 0, 0, 0, -1, -1, 0, 0, 0, 0, 0, -1);
      reach.push(brightness(color));
      return;
    }
    const size = node ? num(node.params, "light_radius") : 0, falls = radius ** object.decay;
    if (object instanceof SpotLight) {
      object.target.getWorldPosition(aim).sub(at).normalize();
      const [outer, inner] = [Math.cos(object.angle), Math.cos(object.angle * (1 - object.penumbra))];
      lights.push(at.x, at.y, at.z, LIGHT_KINDS.spot, color.r, color.g, color.b, size, aim.x, aim.y, aim.z, object.decay, outer, inner, 0, 0, 0, 0, 0, -1);
      // A spot light's cone holds this share of the sphere, its falloff half of it.
      reach.push((brightness(color) / falls) * ((1 - (outer + inner) / 2) / 2));
      return;
    }
    // A light profile points the way the light looks (its local -Z), its 0° across along its local +X.
    const grid = node && (node.kind === "omni" || node.kind === "spot") ? profileGrid(node.profile) : undefined;
    let place = -1;
    if (grid && node) {
      place = profiles.indexOf(grid) >= 0 ? profiles.indexOf(grid) : profiles.push(grid) - 1;
      const turn = rotationQuaternion(node.transform.rotation);
      aim.set(0, 0, -1).applyQuaternion(turn);
      const across = new Vector3(1, 0, 0).applyQuaternion(turn);
      lights.push(at.x, at.y, at.z, LIGHT_KINDS.point, color.r, color.g, color.b, size, aim.x, aim.y, aim.z, object.decay, -1, -1, 0, 0, across.x, across.y, across.z, place);
    } else {
      lights.push(at.x, at.y, at.z, LIGHT_KINDS.point, color.r, color.g, color.b, size, 0, 0, 0, object.decay, -1, -1, 0, 0, 0, 0, 0, -1);
    }
    reach.push((brightness(color) / falls) * (grid ? grid.flux / (4 * Math.PI) : 1));
  });
  return { lights, ambient: [ambient.r, ambient.g, ambient.b], reach };
}
