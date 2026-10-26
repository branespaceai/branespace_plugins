/**
 * The scene as a render sees it: every shown object as a physically based surface from its material (or its
 * wire colour), the scene's lights with their shadows, or else the default lights from the camera's side,
 * in front of the environment's background colour. Hidden objects do not render; hidden lights still shine.
 */
import {
  AmbientLight, Color, DirectionalLight, DoubleSide, Mesh, MeshPhysicalMaterial, OrthographicCamera, PerspectiveCamera, PointLight,
  Scene as ThreeScene, Sphere, SpotLight, Vector3, type Light,
} from "three";
import { nodeMesh } from "../document/evaluate";
import { MATERIAL_PARAMS, physical, type Material } from "../document/materials";
import { isGeometry, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import { transformMatrix } from "../document/transforms";
import { bool, defaults, type ParamValues } from "../geometry/objects/params";
import { sceneBounds } from "../viewports/extents";
import { aimDefaultLight, ambientLight, DEFAULT_LIGHTING, sceneLightNodes, threeLight } from "../viewports/lighting";
import { shadedGeometry } from "../viewports/objects";

export const SHADOW_MAP_SIZE = 2048;

export interface RenderScene {
  readonly scene: ThreeScene;
  /** A sphere around everything that renders, for camera ranges. */
  readonly bounds: Sphere;
  dispose(): void;
}

/** The physically based surface for a material; objects without one use the default material in their wire colour. */
export function surfaceFor(material: Material | undefined, wireColor: number): MeshPhysicalMaterial {
  const params: ParamValues = material?.params ?? { ...defaults(MATERIAL_PARAMS), diffuse: `#${wireColor.toString(16).padStart(6, "0")}` };
  const look = physical(params);
  const transparent = look.opacity < 1;
  return new MeshPhysicalMaterial({
    color: look.color, roughness: look.roughness, metalness: look.metalness, specularIntensity: look.specularIntensity,
    emissive: new Color(look.color).multiplyScalar(look.emissive), opacity: look.opacity, transparent, depthWrite: !transparent, side: DoubleSide,
  });
}

/** `frame` is the render camera's screen axes, which the default lights follow. */
export function buildRenderScene(scene: Scene, options: { shadows: boolean; frame: { right: Vec3; up: Vec3; forward: Vec3 } }): RenderScene {
  const root = new ThreeScene();
  root.background = new Color(scene.environment.background);
  const materials = new Map(scene.materials.map((material) => [material.id, material]));
  const disposables: { dispose(): void }[] = [];
  for (const node of scene.nodes) {
    if (!isGeometry(node) || node.hidden) continue;
    const geometry = shadedGeometry(nodeMesh(node));
    const surface = surfaceFor(node.material === undefined ? undefined : materials.get(node.material), node.color);
    const mesh = new Mesh(geometry, surface);
    mesh.matrixAutoUpdate = false;
    transformMatrix(node.transform, mesh.matrix);
    mesh.castShadow = mesh.receiveShadow = options.shadows;
    root.add(mesh);
    disposables.push(geometry, surface);
  }
  const box = sceneBounds({ ...scene, nodes: scene.nodes.filter(isGeometry) });
  const bounds = new Sphere();
  if (box) bounds.set(new Vector3(...box.min).add(new Vector3(...box.max)).multiplyScalar(0.5), new Vector3(...box.max).sub(new Vector3(...box.min)).length() / 2);
  const radius = Math.max(bounds.radius, 1e-3);

  const lights = sceneLightNodes(scene);
  if (lights.length > 0) {
    root.add(ambientLight(scene));
    for (const node of lights) {
      const light = threeLight(node);
      if (!light) continue;
      root.add(light);
      if (light instanceof SpotLight || light instanceof DirectionalLight) root.add(light.target);
      if (options.shadows && bool(node.params, "shadows")) castShadows(light, bounds.center, radius);
      disposables.push(light);
    }
  } else {
    const key = new DirectionalLight(0xffffff), fill = new DirectionalLight(0xffffff);
    aimDefaultLight(key, options.frame, "key");
    aimDefaultLight(fill, options.frame, "fill");
    root.add(new AmbientLight(0xffffff, DEFAULT_LIGHTING.ambient), key, fill);
  }
  return { scene: root, bounds: new Sphere(bounds.center, radius), dispose: () => { for (const item of disposables) item.dispose(); } };
}

/** Shadow maps that cover the objects from where the light stands, with biases scaled to their size. */
function castShadows(light: Light, center: Vector3, radius: number): void {
  if (!(light instanceof DirectionalLight || light instanceof SpotLight || light instanceof PointLight)) return;
  light.castShadow = true;
  const shadow = light.shadow;
  shadow.mapSize.set(SHADOW_MAP_SIZE, SHADOW_MAP_SIZE);
  shadow.radius = 2;
  shadow.bias = -0.0002;
  shadow.normalBias = (radius * 2 * 1.5) / SHADOW_MAP_SIZE;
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
  const distance = light.position.distanceTo(center);
  const camera = shadow.camera as PerspectiveCamera;
  camera.near = Math.max(radius * 2e-3, distance - radius);
  camera.far = distance + radius;
  camera.updateProjectionMatrix();
}
