/**
 * The scene as the Path Tracer reads it: every rendered triangle in world space with its corners' normals and its
 * surface, the lights with their sizes, what lies behind, the camera and a distance to nudge rays off surfaces.
 * It comes from the render scene the scanline renderer draws (without maps), so both agree on the geometry, the
 * surfaces three.js's physical material makes of each material, the lights and the framing.
 */
import { AmbientLight, Color, DirectionalLight, Matrix3, Mesh, MeshPhysicalMaterial, PointLight, SpotLight, Vector3, type BufferAttribute, type Matrix4, type Object3D } from "three";
import type { Vec3 } from "../document/nodes";
import type { RenderSettings, Scene } from "../document/scene";
import { num } from "../geometry/objects/params";
import { cameraFrame, type ViewState } from "../viewports/views";
import { sceneLightNodes, skyLight } from "./lighting";
import { renderCamera } from "./render";
import { buildRenderScene } from "./renderScene";

/** Texels of four floats each record takes in the shader's data textures. */
export const SURFACE_TEXELS = 4;
export const LIGHT_TEXELS = 4;
export const LIGHT_KINDS = { point: 0, spot: 1, directional: 2 } as const;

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
  /** Each triangle's surface. */
  readonly surfaceOf: Uint32Array;
  /** SURFACE_TEXELS × 4 floats a surface (see `surfaceValues`). */
  readonly surfaces: Float32Array;
  /** LIGHT_TEXELS × 4 floats a light (see `lightValues`). */
  readonly lights: Float32Array;
  readonly sky?: TraceSky;
  /** The background colour in linear light, which camera rays and mirrors see where there is no sky. */
  readonly background: Vec3;
  /** Light from every direction in linear light: the ambient light, which surfaces receive where nothing blocks it. */
  readonly ambient: Vec3;
  readonly cameraWorld: Matrix4;
  readonly projectionInverse: Matrix4;
  /** How far rays start off the surface they leave, in scene units. */
  readonly epsilon: number;
}

/**
 * A surface's four texels, as three.js's physical material works its terms out: the diffuse colour (none from
 * metal) and opacity; the reflectance head on and at grazing angles; the light it gives off and its roughness;
 * how much light it lets through, its index of refraction, and whether it is a thin pane (no thickness).
 */
export function surfaceValues(material: MeshPhysicalMaterial): number[] {
  const { color, metalness: metal, specularIntensity: level, specularColor, ior } = material;
  const dielectric = ((ior - 1) / (ior + 1)) ** 2;
  const base = [color.r, color.g, color.b];
  const f0 = [specularColor.r, specularColor.g, specularColor.b].map((tint, index) => {
    const reflectance = Math.min(dielectric * tint, 1) * level;
    return reflectance + (base[index]! - reflectance) * metal;
  });
  const emission = material.emissive.clone().multiplyScalar(material.emissiveIntensity);
  return [
    ...base.map((channel) => channel * (1 - metal)), material.transparent ? material.opacity : 1,
    ...f0, level + (1 - level) * metal,
    emission.r, emission.g, emission.b, material.roughness,
    material.transmission, ior, material.transmission > 0 && material.thickness === 0 ? 1 : 0, 0,
  ];
}

/** Builds the Path Tracer's view of the scene, framed as `view` shows it in a viewport of `viewportAspect`. */
export function traceScene(scene: Scene, view: ViewState, viewportAspect: number, settings: Pick<RenderSettings, "width" | "height" | "transparent">): TraceScene {
  const built = buildRenderScene(scene, { shadows: false, frame: cameraFrame(view), orthographic: view.kind === "ortho", transparent: settings.transparent });
  try {
    const camera = renderCamera(view, viewportAspect, settings.width / settings.height, built.bounds.center.length() + built.bounds.radius);
    built.scene.updateMatrixWorld(true);
    const meshes: Mesh[] = [];
    let total = 0;
    built.scene.traverse((object) => {
      if (!(object instanceof Mesh)) return;
      meshes.push(object);
      for (const group of groupsOf(object)) total += Math.floor(group.count / 3);
    });
    const positions = new Float32Array(total * 9), normals = new Float32Array(total * 9), surfaceOf = new Uint32Array(total);
    const surfaces: number[] = [];
    const known = new Map<string, number>();
    const surfaceIndex = (material: MeshPhysicalMaterial) => {
      const values = surfaceValues(material);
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
      const index = mesh.geometry.getIndex();
      const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      toWorld.getNormalMatrix(mesh.matrixWorld);
      for (const group of groupsOf(mesh)) {
        const material = materials[group.materialIndex];
        const surface = material instanceof MeshPhysicalMaterial ? surfaceIndex(material) : surfaceIndex(new MeshPhysicalMaterial());
        for (let corner = group.start; corner + 2 < group.start + group.count; corner += 3) {
          for (let k = 0; k < 3; k += 1) {
            const vertex = index ? index.getX(corner + k) : corner + k;
            point.fromBufferAttribute(position, vertex).applyMatrix4(mesh.matrixWorld);
            positions.set([point.x, point.y, point.z], triangle * 9 + k * 3);
            if (normalAttribute) normal.fromBufferAttribute(normalAttribute, vertex).applyMatrix3(toWorld).normalize();
            else normal.set(0, 0, 0);
            normals.set([normal.x, normal.y, normal.z], triangle * 9 + k * 3);
          }
          surfaceOf[triangle] = surface;
          triangle += 1;
        }
      }
    }
    const { lights, ambient } = lightValues(scene, built.scene);
    const { sky, background } = scene.environment;
    const lit = skyLight(scene);
    return {
      positions, normals, surfaceOf, surfaces: new Float32Array(surfaces), lights: new Float32Array(lights),
      ...(sky ? { sky: { zenith: stored(sky.zenith), horizon: stored(sky.horizon), ground: stored(sky.ground), light: lit ? lit.light / 100 : 0 } } : {}),
      background: linear(background), ambient,
      cameraWorld: camera.matrixWorld.clone(), projectionInverse: camera.projectionMatrixInverse.clone(),
      epsilon: Math.max(1e-6, built.bounds.radius * 1e-5),
    };
  } finally {
    built.dispose();
  }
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
 * The render scene's lights, four texels each: where an omni or spot light stands (or the direction a direct
 * light comes from) and its kind; its colour times its intensity, and its Light Radius (or half its Spread in
 * radians); a spot light's aim and the power of the distance its light falls with; the cosines of its falloff and
 * hotspot half-angles. Ambient lights become light from every direction, in radiance.
 */
function lightValues(scene: Scene, root: Object3D): { lights: number[]; ambient: Vec3 } {
  const nodes = new Map(sceneLightNodes(scene).map((node) => [node.id, node]));
  const lights: number[] = [];
  const ambient = new Color(0, 0, 0);
  const at = new Vector3(), aim = new Vector3();
  root.traverse((object) => {
    if (object instanceof AmbientLight) {
      ambient.add(object.color.clone().multiplyScalar(object.intensity / Math.PI));
      return;
    }
    if (!(object instanceof PointLight || object instanceof SpotLight || object instanceof DirectionalLight)) return;
    const node = nodes.get(object.name);
    const color = object.color.clone().multiplyScalar(object.intensity);
    object.getWorldPosition(at);
    if (object instanceof DirectionalLight) {
      const toward = at.clone().sub(object.target.getWorldPosition(aim)).normalize();
      const half = node ? (num(node.params, "spread") * Math.PI) / 360 : 0;
      lights.push(toward.x, toward.y, toward.z, LIGHT_KINDS.directional, color.r, color.g, color.b, half, 0, 0, 0, 0, -1, -1, 0, 0);
      return;
    }
    const radius = node ? num(node.params, "light_radius") : 0;
    if (object instanceof SpotLight) {
      object.target.getWorldPosition(aim).sub(at).normalize();
      lights.push(at.x, at.y, at.z, LIGHT_KINDS.spot, color.r, color.g, color.b, radius, aim.x, aim.y, aim.z, object.decay,
        Math.cos(object.angle), Math.cos(object.angle * (1 - object.penumbra)), 0, 0);
      return;
    }
    lights.push(at.x, at.y, at.z, LIGHT_KINDS.point, color.r, color.g, color.b, radius, 0, 0, 0, object.decay, -1, -1, 0, 0);
  });
  return { lights, ambient: [ambient.r, ambient.g, ambient.b] };
}
