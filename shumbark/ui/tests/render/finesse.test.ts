/** The renderers' finesse: soft scanline shadows, sun shadow maps fitted to the view, adaptive sampling, the firefly clamp and glare. */
import { Box3, DataTexture, DirectionalLight, MeshPhysicalMaterial, OrthographicCamera, PerspectiveCamera, PointLight, Vector3, Vector4, type WebGLProgramParametersWithUniforms, type WebGLRenderer } from "three";
import { Pass } from "three/examples/jsm/postprocessing/Pass.js";
import { describe, expect, it } from "vitest";
import { addNode } from "../../src/document/edits";
import type { SceneNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { Glare, GLARE_LEVELS, GlarePass } from "../../src/render/glare";
import { buildRenderScene, fitSunShadows } from "../../src/render/renderScene";
import { patchSurface, pointLightOrder, shadowSoftness } from "../../src/render/softShadows";
import { leastSamples, lightTable } from "../../src/render/trace";
import { CONVERGE_SHADER, DISPLAY_SHADER, FILTER_SHADER, FIREFLY_LIMIT, PREPARE_SHADER, REDUCE_BLOCK, REDUCE_SHADER, TRACE_SHADER } from "../../src/render/traceShader";
import { cameraFrame, homeView } from "../../src/viewports/views";

const node = (kind: string, params: Record<string, unknown>, position: [number, number, number] = [0, 0, 0], id = kind) =>
  nodeFromJson({ id, kind, name: `${kind}001`, color: "#808080", params, transform: { position, rotation: [0, 0, 0], scale: [1, 1, 1] } }) as SceneNode;
const sceneOf = (...nodes: SceneNode[]) => nodes.reduce(addNode, newScene());
const built = (...nodes: SceneNode[]) => {
  const scene = sceneOf(...nodes);
  return buildRenderScene(scene, { shadows: true, frame: cameraFrame(homeView("perspective", scene.grid)) });
};

describe("soft scanline shadows", () => {
  it("soften with a light's size, sharpening where objects touch, and with its Sample Range when it has none", () => {
    const render = built(node("box", { length: 20, width: 20, height: 20 }), node("plane", { length: 200, width: 200 }),
      node("omni_light", { shadows: true, light_radius: 10 }, [0, 0, 100], "sized"), node("omni_light", { shadows: true, sample_range: 3 }, [50, 0, 100], "plain"));
    const [sized, plain] = ["sized", "plain"].map((id) => render.scene.getObjectByName(id) as PointLight);
    expect([sized!.shadow.radius < 0, sized!.shadow.radius === shadowSoftness(sized!, 10, 4), plain!.shadow.radius]).toEqual([true, true, 3]);
    // Offsets in real distances: a texel where the objects are, and a point light's depth a share of its distance.
    const size = sized!.shadow.mapSize.x;
    expect([sized!.shadow.bias, sized!.shadow.normalBias > 0, sized!.shadow.normalBias < 1]).toEqual([-1 / size, true, true]);
    render.dispose();
  });

  it("give area lights, direct lights with a Spread and a Daylight's sun their size", () => {
    const render = built(node("box", { length: 20, width: 20, height: 20 }), node("area_light", { shadows: true, width: 40, length: 10 }, [0, 0, 80], "panel"),
      node("directional_light", { shadows: true, spread: 4 }, [0, 0, 100], "direct"), node("daylight", {}, [0, 0, 100], "sun"));
    const radii = ["panel", "direct", "sun"].map((id) => (render.scene.getObjectByName(id) as DirectionalLight).shadow.radius);
    expect(radii.every((radius) => radius < 0)).toBe(true);
    const direct = render.scene.getObjectByName("direct") as DirectionalLight, lens = direct.shadow.camera as OrthographicCamera;
    const texel = (lens.right - lens.left) / direct.shadow.mapSize.x;
    expect([direct.shadow.normalBias, direct.shadow.bias, radii[1]]).toEqual([texel, (-0.5 * texel) / (lens.far - lens.near), -Math.tan((4 * Math.PI) / 360) * ((lens.far - lens.near) / (lens.right - lens.left))]);
    render.dispose();
  });

  it("take the place of three.js's shadow tests in renders' surfaces, and shape point lights by their profiles in three.js's order", () => {
    const shader = () => ({ fragmentShader: "#include <shadowmap_pars_fragment>\n#include <lights_pars_begin>\nvoid main() {\n#include <lights_fragment_begin>\n}", uniforms: {} }) as unknown as WebGLProgramParametersWithUniforms;
    const plain = new MeshPhysicalMaterial(), profiled = new MeshPhysicalMaterial();
    patchSurface(plain);
    const profiles = { shumbarkProfiles: { value: new DataTexture() }, shumbarkProfileDown: { value: [new Vector4(0, 0, -1, 0)] }, shumbarkProfileZero: { value: [new Vector3(1, 0, 0)] } };
    patchSurface(profiled, profiles);
    const [a, b] = [shader(), shader()];
    plain.onBeforeCompile(a, undefined as unknown as WebGLRenderer);
    profiled.onBeforeCompile(b, undefined as unknown as WebGLRenderer);
    expect([a.fragmentShader.includes("#define getShadow softShadow"), a.fragmentShader.includes("#define getPointShadow softPointShadow"), a.fragmentShader.includes("shumbarkProfile(")])
      .toEqual([true, true, false]);
    expect([/getPointLightInfo\( pointLight, geometryPosition, directLight \);\s+if \( shumbarkProfileDown\[ i \]\.w >= 0\.0 \)/.test(b.fragmentShader), b.uniforms.shumbarkProfiles === profiles.shumbarkProfiles])
      .toEqual([true, true]);
    expect(plain.customProgramCacheKey()).not.toBe(profiled.customProgramCacheKey());
    const lights = [false, true, false, true].map((casts, index) => Object.assign(new PointLight(), { castShadow: casts, name: String(index) }));
    expect(pointLightOrder(lights).map((light) => light.name)).toEqual(["1", "3", "0", "2"]);
  });

  it("fit a sun's shadow map across to what the camera sees of a large scene, keeping what it sees inside", () => {
    const render = built(node("plane", { length: 2000, width: 2000 }), node("box", { length: 10, width: 10, height: 10 }), node("daylight", { hour: 10 }, [0, 0, 100], "sun"));
    const sun = render.scene.getObjectByName("sun") as DirectionalLight, lens = sun.shadow.camera as OrthographicCamera;
    const before = lens.right - lens.left;
    const camera = new PerspectiveCamera(30, 4 / 3, 1, 10000);
    camera.up.set(0, 0, 1);
    camera.position.set(40, -40, 30);
    camera.lookAt(0, 0, 0);
    fitSunShadows(render, camera);
    const box = new Box3(new Vector3(-5, -5, 0), new Vector3(5, 5, 10));
    const corners = [0, 1, 2, 3, 4, 5, 6, 7].map((k) => new Vector3(k & 1 ? box.max.x : box.min.x, k & 2 ? box.max.y : box.min.y, k & 4 ? box.max.z : box.min.z).applyMatrix4(lens.matrixWorldInverse));
    const inside = corners.every((corner) => corner.x >= lens.left && corner.x <= lens.right && corner.y >= lens.bottom && corner.y <= lens.top);
    expect([lens.right - lens.left < before / 2, inside, sun.shadow.normalBias]).toEqual([true, true, (lens.right - lens.left) / sun.shadow.mapSize.x]);
    render.dispose();
  });
});

describe("the Path Tracer's finesse", () => {
  it("stops pixels whose noise is below the threshold, after their least samples, keeping their sums", () => {
    expect([leastSamples(16), leastSamples(64), leastSamples(256), leastSamples(1024), leastSamples(16384)]).toEqual([16, 32, 64, 128, 512]);
    expect(TRACE_SHADER).toContain("if (texture(uStopped, here).r > 0.0) {\n    outColor = texture(uPrevious, here);");
    expect(CONVERGE_SHADER).toContain("outColor = vec4(stopped > 0.0 ? stopped : worst < uThreshold ? uSamples : 0.0, 0.0, 0.0, 1.0);");
    expect(REDUCE_SHADER).toContain(`floor(gl_FragCoord.xy) * ${REDUCE_BLOCK}.0`);
    // Each pixel is averaged over its own samples, filtered and shown.
    expect([PREPARE_SHADER, FILTER_SHADER, DISPLAY_SHADER].every((shader) => shader.includes("samplesAt("))).toBe(true);
  });

  it("holds rare bright light that came by a rough surface before the last, sparing direct light", () => {
    expect(FIREFLY_LIMIT).toBe(16);
    expect(TRACE_SHADER).toContain("radiance += exposed(throughput * direct(look, point, g, n, wo), rough || last);");
    expect(TRACE_SHADER).toContain("radiance += exposed(throughput * glow, rough);");
    expect(TRACE_SHADER).not.toContain("vec3(64.0)");
  });

  it("keeps its light profiles after its lights, a value a texel, within sixteen textures", () => {
    const table = lightTable({ lights: new Float32Array([1, 2, 3, 4]), profiles: new Float32Array([0.5, 0.25]) });
    expect([...table]).toEqual([1, 2, 3, 4, 0.5, 0, 0, 0, 0.25, 0, 0, 0]);
    const samplers = TRACE_SHADER.match(/uniform sampler2D[^;]+;/)![0].split(",").length + (TRACE_SHADER.match(/uniform sampler2DArray/g) ?? []).length;
    expect(samplers).toBe(15);
  });
});

describe("glare", () => {
  it("spreads a share of the light through halvings of the picture, in both renderers", () => {
    const glare = new Glare(640, 480);
    expect([glare.width, glare.height, GLARE_LEVELS]).toEqual([640, 480, 6]);
    glare.dispose();
    const pass = new GlarePass(320, 240, 0.1);
    expect([pass instanceof Pass, pass.share]).toEqual([true, 0.1]);
    pass.dispose();
    expect(DISPLAY_SHADER).toContain(`if (uGlare > 0.0) color = mix(color, texture(uGlared, at).rgb / ${GLARE_LEVELS}.0, uGlare);`);
  });
});
