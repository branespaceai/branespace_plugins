/**
 * Reflections of the other objects, made automatically as the classic Reflect/Refract map made them: each
 * object whose material reflects gets a cube map rendered from the middle of its bounding box with itself
 * hidden, which three.js then filters for the material's roughness. One bounce: a reflective object seen
 * in another's reflection mirrors only the environment.
 */
import { CubeCamera, HalfFloatType, Vector3, WebGLCubeRenderTarget, type WebGLRenderer } from "three";
import type { RenderScene } from "./renderScene";

/** Cube map texels a face. */
export const REFLECTION_SIZE = 512;

/** Renders the reflections into the reflective objects' materials; dispose them after the render. */
export function captureReflections(renderer: WebGLRenderer, built: RenderScene): { dispose(): void } {
  const targets: WebGLCubeRenderTarget[] = [];
  const reach = built.bounds.center.length() + built.bounds.radius;
  // Reflections see what lies behind the objects even when the render leaves it out.
  const background = built.scene.background;
  built.scene.background = built.behind;
  for (const { mesh, box } of built.reflective) {
    const target = new WebGLCubeRenderTarget(REFLECTION_SIZE, { type: HalfFloatType });
    targets.push(target);
    const camera = new CubeCamera(Math.max(reach * 1e-4, 1e-3), Math.max(1, reach * 4), target);
    camera.position.copy(box.getCenter(new Vector3()));
    camera.updateMatrixWorld();
    mesh.visible = false;
    try {
      camera.update(renderer, built.scene);
    } finally {
      mesh.visible = true;
    }
    // Each of its surfaces that reflects mirrors what the camera saw (a Multi/Sub-Object material has several).
    for (const surface of mesh.material) {
      if (!surface.envMap) continue;
      surface.envMap = target.texture;
      // The cube holds the light as the camera saw it, a picture round the scene at its full strength.
      surface.envMapIntensity = 1;
      surface.needsUpdate = true;
    }
  }
  built.scene.background = background;
  return { dispose: () => { for (const target of targets) target.dispose(); } };
}
