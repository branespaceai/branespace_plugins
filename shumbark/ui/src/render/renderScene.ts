/**
 * The scene as a render sees it: every shown object as a physically based surface from its material (or its
 * wire colour) with its maps, and every renderable shape as its tubes, the scene's lights with their shadows
 * and the sky's light, or else the
 * default lights from the camera's side, in front of the environment's background colour, sky or fog.
 * Reflective, refractive and metal surfaces mirror the environment; reflective ones also get the other
 * objects (see reflections.ts). Hidden objects do not render; hidden lights still shine. An area light that
 * shows in renders adds its glowing face.
 */
import {
  AmbientLight, BackSide, Box3, Color, DirectionalLight, DoubleSide, Fog, FogExp2, LinearSRGBColorSpace, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, OrthographicCamera,
  PerspectiveCamera, PlaneGeometry, PointLight, Scene as ThreeScene, Sphere, SpotLight, SRGBColorSpace, Vector2, Vector3, type BufferAttribute,
  type BufferGeometry, type Light, type Texture,
} from "three";
import { MAP_AMOUNTS, MATERIAL_PARAMS, materialLooks, NORMAL_FLIP, physical, type Material } from "../document/materials";
import { isGeometry, type LightNode, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import { transformMatrix } from "../document/transforms";
import { geometryMatrix } from "../hierarchy/links";
import { shownMesh } from "../hierarchy/world";
import { bool, defaults, num, type ParamValues } from "../geometry/objects/params";
import type { MapTextures } from "../textures/cache";
import type { MapSlot } from "../textures/maps";
import { colorCube, pictureAt, pictureCube, pictureScale, skyColor, skyCube } from "../textures/environment";
import { sceneBounds } from "../viewports/extents";
import { aimDefaultLight, ambientLight, DEFAULT_LIGHTING, environmentPicture, panelGlow, sceneLightNodes, skyLight, threeLight } from "./lighting";
import { bumpScale, shadedGeometry } from "../viewports/objects";

export const SHADOW_MAP_SIZE = 2048;
/** The most a shadow quality above 1 grows a shadow map to, pixels a side, unless the light asks for more: an omni light's is six maps. */
export const SHADOW_GROWTH_LIMIT = { omni: 4096, other: 8192 } as const;
/** Sky cube texels a face; a gradient needs few. */
const SKY_SIZE = 128;

/** An object whose material reflects, which gets a cube map of the others. */
export interface Reflective {
  readonly mesh: Mesh<BufferGeometry, MeshPhysicalMaterial[]>;
  /** Its bounding box in the world, whose middle the reflections are seen from. */
  readonly box: Box3;
}

export interface RenderScene {
  readonly scene: ThreeScene;
  /** A sphere around everything that renders, for camera ranges. */
  readonly bounds: Sphere;
  readonly reflective: readonly Reflective[];
  /** What lies behind the objects, which reflections see even when the render leaves it out. */
  readonly behind: Color | Texture;
  dispose(): void;
}

export interface RenderOptions {
  readonly shadows: boolean;
  /** The render camera's screen axes, which the default lights follow. */
  readonly frame: { right: Vec3; up: Vec3; forward: Vec3 };
  /** Whether the camera sees along one direction only: its sky is then one colour, and it shows no fog. */
  readonly orthographic?: boolean;
  /** Leaves the background out, transparent. */
  readonly transparent?: boolean;
  /** The largest shadow map the renderer holds, pixels a side. */
  readonly maxShadowSize?: number;
  /** How many times its own size each light's shadow map is (see RenderSettings.shadowQuality). */
  readonly shadowQuality?: number;
  /** The decoded maps. */
  readonly textures?: MapTextures;
  /** False when nothing needs a cube of the picture the scene is lit by, as the Path Tracer reads the picture itself. */
  readonly cubes?: boolean;
}

export interface SurfaceOptions {
  readonly textures?: MapTextures;
  /** What reflective, refractive and metal surfaces mirror. */
  readonly environment?: Texture;
  /** How thick a refractive object is, in scene units, which sets how far it bends what lies behind. */
  readonly thickness?: number;
}

/**
 * The physically based surface for a material; objects without one use the default material in their wire
 * colour. Reflection turns the surface into a mirror: its reflectance rises to 1 at full Reflection, sharp at
 * full Glossiness, while its diffuse colour gives way to what it reflects. Refraction lets light through,
 * bent by the index of refraction and tinted by the diffuse colour's hue at full brightness, so a grey
 * material makes clear glass, which absorbs light on its way through at an Absorption Depth. Maps fill
 * three.js's channels: Glossiness as roughness and Metalness in place of their values, a Self-Illumination map
 * colouring the glow, an Opacity map cutting the surface away where it is darker than half (its shadows too),
 * and a Normal map, which three.js uses in place of a Bump map.
 */
export function surfaceFor(material: Material | undefined, wireColor: number, options: SurfaceOptions = {}): MeshPhysicalMaterial {
  const params: ParamValues = material?.params ?? { ...defaults(MATERIAL_PARAMS), diffuse: `#${wireColor.toString(16).padStart(6, "0")}` };
  const look = physical(params);
  const transparent = look.opacity < 1;
  const channel = (slot: MapSlot) => (material ? options.textures?.channel(material, slot) : undefined);
  const map = channel("diffuse"), bump = channel("bump"), normal = channel("normal");
  const gloss = channel("glossiness"), metal = channel("metalness"), glow = channel("self_illumination"), cut = channel("opacity");
  // A Diffuse Color map already holds the colour under it.
  const base = new Color(map ? 0xffffff : look.color);
  const { reflection, refraction } = look;
  const ior = refraction > 0 ? look.ior : 1.5;
  const f0 = ((ior - 1) / (ior + 1)) ** 2;
  const level = look.specularIntensity;
  const f90 = level + (1 - level) * reflection;
  const reflectance = f0 * level + (1 - f0 * level) * reflection;
  const mirrors = reflection > 0 || refraction > 0 || look.metalness > 0 || metal !== undefined;
  const brightest = Math.max(base.r, base.g, base.b);
  const tint = brightest > 0 ? base.clone().multiplyScalar(1 / brightest) : new Color(0xffffff);
  const strength = num(params, MAP_AMOUNTS.normal.key) / 100;
  return new MeshPhysicalMaterial({
    // Metals reflect in their own colour already, so only the rest gives way to the mirror.
    color: base.clone().lerp(tint, refraction).multiplyScalar(1 - reflection * (1 - look.metalness)),
    roughness: gloss ? 1 : look.roughness, metalness: metal ? 1 : look.metalness, ...(gloss ? { roughnessMap: gloss } : {}), ...(metal ? { metalnessMap: metal } : {}),
    specularIntensity: f90, specularColor: new Color().setScalar(f90 > 0 ? reflectance / (f0 * f90) : 1),
    emissive: glow ? new Color(0xffffff) : base.clone().multiplyScalar(look.emissive), ...(map ? { map } : {}),
    ...(glow ? { emissiveMap: glow } : map && look.emissive > 0 ? { emissiveMap: map } : {}),
    ...(bump && material ? { bumpMap: bump, bumpScale: bumpScale(material) } : {}),
    ...(normal ? { normalMap: normal, normalScale: new Vector2(strength, bool(params, NORMAL_FLIP.key) ? -strength : strength) } : {}),
    ...(cut ? { alphaMap: cut, alphaTest: look.opacity / 2 } : {}),
    clearcoat: look.coat, clearcoatRoughness: look.coatRoughness, sheen: look.sheen, sheenColor: new Color(look.sheenColor), sheenRoughness: look.sheenRoughness,
    ...(mirrors && options.environment ? { envMap: options.environment } : {}),
    transmission: refraction, ior, thickness: refraction > 0 ? options.thickness ?? 0 : 0,
    ...(refraction > 0 && look.absorptionDepth > 0 ? { attenuationColor: new Color(look.absorptionColor), attenuationDistance: look.absorptionDepth } : {}),
    opacity: look.opacity, transparent, depthWrite: !transparent, side: DoubleSide,
  });
}

export function buildRenderScene(scene: Scene, options: RenderOptions): RenderScene {
  const root = new ThreeScene();
  const disposables: { dispose(): void }[] = [];
  const { sky, background, fog } = scene.environment;
  // A Daylight's sky or an HDRI takes the place of the background colour and the sky, as a cube of half floats.
  const pictured = environmentPicture(scene), scale = pictured ? pictureScale(pictured.picture, pictured.strength) : 1;
  const environment = pictured && options.cubes !== false
    ? pictureCube(pictured.picture, Math.min(512, Math.max(32, Math.round(pictured.picture.width / 4))), pictured.turn, pictured.strength / scale)
    : sky && !pictured ? skyCube(sky, SKY_SIZE) : colorCube(background);
  disposables.push(environment);
  // As in the classic renderer, fog shows only where there is a viewpoint to measure from, and it hides what lies behind.
  const fogged = options.orthographic ? undefined : fog;
  if (fogged) root.fog = fogged.type === "linear" ? new Fog(fogged.color, fogged.near, fogged.far) : new FogExp2(fogged.color, 2 / fogged.far);
  // An orthographic view looks one way, so all of its sky is the colour in that direction.
  const forward = options.frame.forward;
  const behind = fogged ? new Color(fogged.color)
    : pictured ? (options.orthographic ? new Color().setRGB(...pictureAt(pictured.picture, ...forward, pictured.turn), LinearSRGBColorSpace).multiplyScalar(pictured.strength) : environment)
    : !sky ? new Color(background) : options.orthographic ? new Color().setRGB(...skyRgb(sky, forward[2]), SRGBColorSpace) : environment;
  root.background = options.transparent ? null : behind;
  // A picture brighter than half floats hold is kept scaled down, and shown and lit by scaled back up.
  root.backgroundIntensity = scale;
  const lit = skyLight(scene);
  if (lit || pictured) {
    root.environment = environment;
    root.environmentIntensity = pictured ? scale : lit!.light / 100;
  }
  const materials = new Map(scene.materials.map((material) => [material.id, material]));
  const reflective: Reflective[] = [];
  for (const node of scene.nodes) {
    if (!isGeometry(node) || node.hidden) continue;
    const shown = shownMesh(scene, node);
    if (!shown) continue;
    const looks = materialLooks(node.material === undefined ? undefined : materials.get(node.material), materials);
    const geometry = shadedGeometry(shown, looks.length);
    const mesh = new Mesh(geometry);
    mesh.matrixAutoUpdate = false;
    mesh.matrix.copy(geometryMatrix(scene, node.id));
    const box = new Box3().setFromBufferAttribute(geometry.getAttribute("position") as BufferAttribute).applyMatrix4(mesh.matrix);
    // Glass is as thick as half the object's thinnest side, so a flat pane bends nothing and a ball bends like a ball.
    const size = box.getSize(new Vector3());
    // One surface per look: a Multi/Sub-Object material's faces each draw with their sub-material.
    // Under a picture every surface mirrors the scene's environment at its intensity, but those that reflect take
    // the picture as their own, at the intensity it is kept at, for the reflections of the others to replace.
    const surfaces = looks.map((look) => {
      const surface = surfaceFor(look, node.color, {
        ...(options.textures ? { textures: options.textures } : {}), ...(pictured ? {} : { environment }), thickness: Math.min(size.x, size.y, size.z) / 2,
      });
      if (pictured && look && physical(look.params).reflection > 0) Object.assign(surface, { envMap: environment, envMapIntensity: scale });
      return surface;
    });
    mesh.material = surfaces;
    mesh.castShadow = mesh.receiveShadow = options.shadows;
    root.add(mesh);
    disposables.push(geometry, ...surfaces);
    if (looks.some((look) => look && physical(look.params).reflection > 0)) reflective.push({ mesh: mesh as Reflective["mesh"], box });
  }
  const box = sceneBounds(scene, new Set(scene.nodes.filter(isGeometry).map((node) => node.id)));
  const bounds = new Sphere();
  if (box) bounds.set(new Vector3(...box.min).add(new Vector3(...box.max)).multiplyScalar(0.5), new Vector3(...box.max).sub(new Vector3(...box.min)).length() / 2);
  const radius = Math.max(bounds.radius, 1e-3);

  const lights = sceneLightNodes(scene);
  // A sky that lights the scene counts as one of its lights, so the default lights go; so does a picture round it.
  if (lights.length > 0 || lit || pictured) {
    root.add(ambientLight(scene));
    for (const node of lights) {
      const light = threeLight(node);
      if (!light) continue;
      root.add(light);
      if (light instanceof SpotLight || light instanceof DirectionalLight) root.add(light.target);
      if (options.shadows && bool(node.params, "shadows")) castShadows(light, bounds.center, radius, node.params, options.maxShadowSize, options.shadowQuality);
      disposables.push(light);
      if (node.kind === "area" && bool(node.params, "visible")) {
        const face = panelFace(node);
        root.add(face);
        disposables.push(face.geometry, face.material);
      }
    }
  } else {
    const key = new DirectionalLight(0xffffff), fill = new DirectionalLight(0xffffff);
    aimDefaultLight(key, options.frame, "key");
    aimDefaultLight(fill, options.frame, "fill");
    root.add(new AmbientLight(0xffffff, DEFAULT_LIGHTING.ambient), key, fill);
  }
  return { scene: root, bounds: new Sphere(bounds.center, radius), reflective, behind, dispose: () => { for (const item of disposables) item.dispose(); } };
}

const skyRgb = (sky: NonNullable<Scene["environment"]["sky"]>, z: number) => skyColor(sky, z).map((channel) => channel / 255) as [number, number, number];

/**
 * An area light's face as renders see it: its panel glowing on the side it shines to. It casts no shadow, and the
 * Path Tracer, which shines the light from the panel itself, leaves it out (its user data says `panel`).
 */
function panelFace(node: LightNode): Mesh<PlaneGeometry, MeshBasicMaterial> {
  const face = new Mesh(new PlaneGeometry(num(node.params, "width"), num(node.params, "length")), new MeshBasicMaterial({ color: panelGlow(node), side: BackSide }));
  face.matrixAutoUpdate = false;
  face.matrix.copy(transformMatrix(node.transform));
  face.userData.panel = true;
  return face;
}

/**
 * Shadow maps of the light's Shadow Map Size times the render's shadow quality (grown at most to a limit the
 * light's own size may pass, and within what the renderer holds), softened across its Sample Range, that cover
 * the objects from where the light stands, with biases scaled to their size.
 */
function castShadows(light: Light, center: Vector3, radius: number, params: ParamValues, maxSize = Infinity, quality = 1): void {
  if (!(light instanceof DirectionalLight || light instanceof SpotLight || light instanceof PointLight)) return;
  light.castShadow = true;
  const shadow = light.shadow;
  const own = num(params, "shadow_map_size") || SHADOW_MAP_SIZE;
  const grown = quality > 1 ? Math.min(own * quality, Math.max(own, light instanceof PointLight ? SHADOW_GROWTH_LIMIT.omni : SHADOW_GROWTH_LIMIT.other)) : own * quality;
  const size = Math.min(Math.max(128, Math.round(grown)), maxSize);
  shadow.mapSize.set(size, size);
  shadow.radius = num(params, "sample_range");
  shadow.bias = -0.0002;
  shadow.normalBias = (radius * 2 * 1.5) / size;
  if (light instanceof DirectionalLight) {
    // Only its direction matters, so the shadow camera stands back from the objects along it.
    const direction = light.target.position.clone().sub(light.position).normalize();
    light.position.copy(center).addScaledVector(direction, -radius * 2);
    light.target.position.copy(center);
    const camera = shadow.camera as OrthographicCamera;
    Object.assign(camera, { left: -radius, right: radius, top: radius, bottom: -radius, near: radius * 0.5, far: radius * 3.5 });
    camera.updateProjectionMatrix();
    return;
  }
  const toward = center.clone().sub(light.position), distance = toward.length();
  // Shadow maps clip at planes across where they look (a spot light's aim, each of an omni light's cube faces), so
  // the near plane goes where the sphere around the objects begins along that way: an object beside the light lies
  // nearer along it than its distance, on a cube face as little as its distance over √3.
  let nearest = (distance - radius) / Math.sqrt(3);
  if (light instanceof SpotLight) {
    const along = light.target.position.clone().sub(light.position).normalize().dot(toward);
    nearest = along - radius;
    // An area light's spot spans a half turn, too wide for one shadow map: its map sees as wide as the objects need, under a half turn.
    if (light.angle >= Math.PI / 2) {
      const off = distance > 0 ? Math.acos(Math.min(1, Math.max(-1, along / distance))) : 0;
      light.shadow.focus = Math.min(0.9, (off + (distance > radius ? Math.asin(radius / distance) : Math.PI / 2)) / light.angle);
    }
  }
  const camera = shadow.camera as PerspectiveCamera;
  camera.near = Math.max(radius * 2e-3, nearest);
  camera.far = distance + radius;
  camera.updateProjectionMatrix();
}
