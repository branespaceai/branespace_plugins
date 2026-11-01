// @vitest-environment node
/** The renderers' shaders where a graphics card cannot be asked: what they read, hold and weigh. */
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { describe, expect, it } from "vitest";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { heldOutput } from "../../src/render/render";
import { traceScene } from "../../src/render/traceScene";
import { FILTER_SHADER, PREPARE_SHADER, TRACE_SHADER } from "../../src/render/traceShader";
import { homeView } from "../../src/viewports/views";

/** The trace shader's integer hash, in 32-bit integers. */
function hash(value: number): number {
  value ^= value >>> 16;
  value = Math.imul(value, 0x7feb352d);
  value ^= value >>> 15;
  value = Math.imul(value, 0x846ca68b);
  value ^= value >>> 16;
  return value >>> 0;
}
const seedOf = (x: number, y: number, sample: number) => hash((x ^ hash((y ^ hash(sample)) >>> 0)) >>> 0);

describe("the Path Tracer's shaders", () => {
  it("start each pixel and sample on a stream of its own, never another pixel's a few samples on", () => {
    expect(TRACE_SHADER).toContain("value ^= value >> 16u; value *= 0x7feb352du; value ^= value >> 15u; value *= 0x846ca68bu; value ^= value >> 16u;");
    expect(TRACE_SHADER).toContain("seed = hash(pixel.x ^ hash(pixel.y ^ hash(uint(uSample))));");
    const seeds = new Set<number>();
    for (let sample = 0; sample < 32; sample += 1) for (let y = 0; y < 16; y += 1) for (let x = 0; x < 16; x += 1) seeds.add(seedOf(x, y, sample));
    expect(seeds.size).toBe(16 * 16 * 32);
    // Where the earlier seeding, linear in all three, repeated itself.
    expect(seedOf(653, 68, 12)).not.toBe(seedOf(100, 200, 7));
    expect(seedOf(50, 202, 10)).not.toBe(seedOf(100, 200, 7));
  });

  it("weigh a glowing face a bounce finds by the whole way from where the path last scattered", () => {
    expect(TRACE_SHADER).toContain("    segment += t;\n");
    expect(TRACE_SHADER).toContain("float light = edge1.w * segment * segment / ");
    // Passing through a light's back, a cut-out or a see-through surface goes on along the same segment.
    const through = TRACE_SHADER.indexOf("origin = point - g * uEpsilon;");
    expect(TRACE_SHADER.slice(through, TRACE_SHADER.indexOf("continue;", through))).not.toContain("segment");
    expect(TRACE_SHADER).toContain("    direction = wi;\n    segment = 0.0;\n");
  });

  it("keep the noise filter's spread within half floats, and taps that weigh nothing out of its sums", () => {
    expect(PREPARE_SHADER).toContain("min(max(0.0, albedo.a - mean * mean) / uSamples / (scale * scale), 60000.0)");
    const skip = FILTER_SHADER.indexOf("if (!(w > 0.0)) continue;");
    expect(skip).toBeGreaterThan(0);
    expect(skip).toBeLessThan(FILTER_SHADER.indexOf("total += other.rgb * w;"));
  });

  it("start rays off a surface well beyond the rounding of 32-bit positions, wherever the objects stand", () => {
    // A box 25 units a side 50,000 units out, as models from surveys and drawings often stand.
    const box = nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", transform: { position: [50000, 0, 0] } });
    const scene = { ...newScene(), nodes: [box] };
    const view = { ...homeView("perspective", scene.grid), target: [50000, 0, 0] as [number, number, number] };
    const traced = traceScene(scene, view, 4 / 3, { width: 64, height: 48, transparent: false, depthOfField: false, fStop: 2.8 });
    const farthest = traced.positions.reduce((most, value) => Math.max(most, Math.abs(value)), 0);
    const spacing = 2 ** (Math.floor(Math.log2(farthest)) - 23);
    expect(traced.epsilon).toBeGreaterThan(4 * spacing);
  });
});

describe("the scanline renderer's output", () => {
  it("holds the light it reads at the largest half float before tone mapping", () => {
    const shader = heldOutput(new OutputPass().material.fragmentShader);
    expect(shader).toContain("gl_FragColor = texture2D( tDiffuse, vUv );\n\t\t\tgl_FragColor.rgb = min( gl_FragColor.rgb, vec3( 65504.0 ) );");
    expect(shader.indexOf("65504.0")).toBeLessThan(shader.indexOf("ToneMapping("));
  });
});
