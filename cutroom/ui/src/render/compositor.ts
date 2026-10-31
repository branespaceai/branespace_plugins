import type { ClipMask, MatteMode, TransitionType } from "../timeline/effects";
import type { ClipEffect, ClipTransform } from "../timeline/model";
import { webgl2, type RasterCanvas } from "./canvas";
import { BLUR_FRAGMENT, LAYER_FRAGMENT, QUAD_VERTEX } from "./shaders";

export type LayerImage = VideoFrame | HTMLCanvasElement | OffscreenCanvas | ImageBitmap;
export interface Layer {
  image: LayerImage;
  width: number;
  height: number;
  transform: ClipTransform;
  opacity: number;
  effects: readonly ClipEffect[];
  transition?: { type: TransitionType; progress: number };
  /** A rectangle or ellipse in the layer's own frame, evaluated at the current time. */
  mask?: ClipMask;
  /** Another layer drawn alone into a frame-sized target, then used as this layer's alpha or luma matte. */
  matte?: { layer: Layer; mode: MatteMode };
}
interface Target { framebuffer: WebGLFramebuffer; texture: WebGLTexture; width: number; height: number }
const MATTE_CODES: Record<MatteMode, number> = { alpha: 1, alpha_inverted: 2, luma: 3, luma_inverted: 4 };

function compile(gl: WebGL2RenderingContext, type: number, source: string): WebGLShader {
  const shader = gl.createShader(type)!;
  gl.shaderSource(shader, source); gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(`Shader failed: ${gl.getShaderInfoLog(shader) ?? "unknown"}`);
  return shader;
}
function link(gl: WebGL2RenderingContext, vertex: string, fragment: string): WebGLProgram {
  const program = gl.createProgram()!;
  gl.attachShader(program, compile(gl, gl.VERTEX_SHADER, vertex));
  gl.attachShader(program, compile(gl, gl.FRAGMENT_SHADER, fragment));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(`Program failed: ${gl.getProgramInfoLog(program) ?? "unknown"}`);
  return program;
}
/** Column-major 3x3 matrix mapping the unit quad to clip space: contain-fit, clip scale, rotation, offset, slide. */
export function layerMatrix(layer: Layer, outputWidth: number, outputHeight: number): Float32Array {
  const sourceAspect = layer.width / Math.max(1, layer.height);
  const outputAspect = outputWidth / Math.max(1, outputHeight);
  let baseWidth = outputWidth; let baseHeight = outputHeight;
  if (sourceAspect > outputAspect) baseHeight = outputWidth / sourceAspect; else baseWidth = outputHeight * sourceAspect;
  const scale = layer.transform.scale_milli / 1000;
  const halfWidth = (baseWidth / 2) * scale; const halfHeight = (baseHeight / 2) * scale;
  const angle = (-layer.transform.rotation_millideg / 1000) * (Math.PI / 180);
  const cos = Math.cos(angle); const sin = Math.sin(angle);
  let tx = (layer.transform.x_milli / 1000) * outputWidth;
  const ty = (layer.transform.y_milli / 1000) * outputHeight;
  if (layer.transition?.type === "slide_left") tx += (1 - layer.transition.progress) * outputWidth;
  if (layer.transition?.type === "slide_right") tx -= (1 - layer.transition.progress) * outputWidth;
  const sx = 2 / outputWidth; const sy = 2 / outputHeight;
  // ndc = S_ndc * (T * R * S) * corner, with y pointing up in clip space.
  return new Float32Array([
    cos * halfWidth * sx, -sin * halfWidth * sy, 0,
    sin * halfHeight * sx, cos * halfHeight * sy, 0,
    tx * sx, -ty * sy, 1,
  ]);
}
function effectValue(effects: readonly ClipEffect[], type: ClipEffect["type"], key: string, fallback = 0): number {
  const effect = effects.find((item) => item.type === type && item.enabled);
  return effect ? effect.params[key] ?? fallback : fallback;
}

/** Composites layers bottom to top onto a WebGL2 canvas with transforms, opacity, the effect chain and transitions. */
export class Compositor {
  readonly gl: WebGL2RenderingContext;
  private readonly layerProgram: WebGLProgram;
  private readonly blurProgram: WebGLProgram;
  private readonly uniforms = new Map<string, WebGLUniformLocation | null>();
  private readonly sourceTexture: WebGLTexture;
  private readonly vao: WebGLVertexArrayObject;
  private targets: [Target, Target] | null = null;
  private matteTarget: Target | null = null;
  private disposed = false;

  constructor(readonly canvas: RasterCanvas) {
    const gl = webgl2(canvas, { alpha: false, premultipliedAlpha: false, preserveDrawingBuffer: true, antialias: false });
    if (!gl) throw new Error("WebGL2 is not available.");
    this.gl = gl;
    this.layerProgram = link(gl, QUAD_VERTEX, LAYER_FRAGMENT);
    this.blurProgram = link(gl, QUAD_VERTEX, BLUR_FRAGMENT);
    const buffer = gl.createBuffer()!;
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    this.vao = gl.createVertexArray()!;
    gl.bindVertexArray(this.vao);
    for (const program of [this.layerProgram, this.blurProgram]) {
      const location = gl.getAttribLocation(program, "a_position");
      gl.enableVertexAttribArray(location);
      gl.vertexAttribPointer(location, 2, gl.FLOAT, false, 0, 0);
    }
    this.sourceTexture = this.createTexture();
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
  }
  private createTexture(): WebGLTexture {
    const gl = this.gl;
    const texture = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return texture;
  }
  private uniform(program: WebGLProgram, name: string): WebGLUniformLocation | null {
    const key = `${program === this.layerProgram ? "layer" : "blur"}:${name}`;
    if (!this.uniforms.has(key)) this.uniforms.set(key, this.gl.getUniformLocation(program, name));
    return this.uniforms.get(key) ?? null;
  }
  private ensureTargets(width: number, height: number): [Target, Target] {
    const gl = this.gl;
    if (this.targets && this.targets[0].width === width && this.targets[0].height === height) return this.targets;
    this.disposeTargets();
    const make = (): Target => {
      const texture = this.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      const framebuffer = gl.createFramebuffer()!;
      gl.bindFramebuffer(gl.FRAMEBUFFER, framebuffer);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
      return { framebuffer, texture, width, height };
    };
    this.targets = [make(), make()];
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return this.targets;
  }
  private disposeTargets(): void {
    if (!this.targets) return;
    for (const target of this.targets) { this.gl.deleteFramebuffer(target.framebuffer); this.gl.deleteTexture(target.texture); }
    this.targets = null;
  }
  /** A frame-sized target for track mattes, separate from the blur pair, which follows the layer's size. */
  private ensureMatteTarget(width: number, height: number): Target {
    const gl = this.gl;
    if (this.matteTarget && this.matteTarget.width === width && this.matteTarget.height === height) return this.matteTarget;
    this.disposeMatteTarget();
    const texture = this.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    const framebuffer = gl.createFramebuffer()!;
    gl.bindFramebuffer(gl.FRAMEBUFFER, framebuffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    this.matteTarget = { framebuffer, texture, width, height };
    return this.matteTarget;
  }
  private disposeMatteTarget(): void {
    if (!this.matteTarget) return;
    this.gl.deleteFramebuffer(this.matteTarget.framebuffer); this.gl.deleteTexture(this.matteTarget.texture);
    this.matteTarget = null;
  }
  /** Blurs the uploaded source texture into a render target at source resolution; returns the texture to sample. */
  private blur(radius: number, width: number, height: number): WebGLTexture {
    const gl = this.gl;
    const [a, b] = this.ensureTargets(width, height);
    gl.useProgram(this.blurProgram);
    gl.uniformMatrix3fv(this.uniform(this.blurProgram, "u_matrix"), false, new Float32Array([1, 0, 0, 0, 1, 0, 0, 0, 1]));
    gl.viewport(0, 0, width, height);
    gl.disable(gl.BLEND);
    let source = this.sourceTexture;
    const passes = Math.max(1, Math.ceil(radius / 6));
    const step = radius / passes / 2;
    for (let pass = 0; pass < passes; pass++) {
      for (const [target, direction] of [[a, [step / width, 0]], [b, [0, step / height]]] as const) {
        gl.bindFramebuffer(gl.FRAMEBUFFER, target.framebuffer);
        gl.bindTexture(gl.TEXTURE_2D, source);
        gl.uniform1i(this.uniform(this.blurProgram, "u_tex"), 0);
        gl.uniform2f(this.uniform(this.blurProgram, "u_step"), direction[0], direction[1]);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        source = target.texture;
      }
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.enable(gl.BLEND);
    return source;
  }
  /** Draws the layers in order onto the canvas over black; a layer with a matte first draws the matte layer alone into the matte target. */
  render(layers: readonly Layer[]): void {
    if (this.disposed) return;
    const gl = this.gl;
    const { width, height } = this.canvas;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, width, height);
    gl.clearColor(0, 0, 0, 1);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.bindVertexArray(this.vao);
    for (const layer of layers) {
      if (layer.opacity <= 0) continue;
      let matte: WebGLTexture | null = null;
      if (layer.matte) {
        const target = this.ensureMatteTarget(width, height);
        gl.bindFramebuffer(gl.FRAMEBUFFER, target.framebuffer);
        gl.viewport(0, 0, width, height);
        gl.clearColor(0, 0, 0, 0);
        gl.clear(gl.COLOR_BUFFER_BIT);
        this.drawLayer(layer.matte.layer, width, height, target.framebuffer, null, 0);
        gl.bindFramebuffer(gl.FRAMEBUFFER, null);
        gl.viewport(0, 0, width, height);
        matte = target.texture;
      }
      this.drawLayer(layer, width, height, null, matte, layer.matte ? MATTE_CODES[layer.matte.mode] : 0);
    }
  }
  /** Draws one layer into the bound target: upload, optional blur, then the layer pass with effects, mask and matte. */
  private drawLayer(layer: Layer, width: number, height: number, framebuffer: WebGLFramebuffer | null, matte: WebGLTexture | null, matteCode: number): void {
    const gl = this.gl;
    {
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, this.sourceTexture);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, layer.image);
      const radius = effectValue(layer.effects, "blur", "radius_px");
      let texture = this.sourceTexture;
      if (radius > 0) {
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
        texture = this.blur(radius, layer.width, layer.height);
        gl.bindFramebuffer(gl.FRAMEBUFFER, framebuffer);
        gl.viewport(0, 0, width, height);
      }
      const program = this.layerProgram;
      gl.useProgram(program);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.uniform1i(this.uniform(program, "u_tex"), 0);
      const mask = layer.mask;
      gl.uniform1i(this.uniform(program, "u_mask"), mask ? (mask.shape === "rectangle" ? 1 : 2) : 0);
      gl.uniform2f(this.uniform(program, "u_maskCenter"), 0.5 + (mask?.x_milli ?? 0) / 1000, 0.5 - (mask?.y_milli ?? 0) / 1000);
      gl.uniform2f(this.uniform(program, "u_maskHalf"), (mask?.width_milli ?? 0) / 2000, (mask?.height_milli ?? 0) / 2000);
      gl.uniform1f(this.uniform(program, "u_maskFeather"), (mask?.feather_milli ?? 0) / 1000);
      gl.uniform1f(this.uniform(program, "u_maskRotation"), ((mask?.rotation_millideg ?? 0) / 1000) * (Math.PI / 180));
      gl.uniform1i(this.uniform(program, "u_maskInvert"), mask?.invert ? 1 : 0);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, matte ?? texture);
      gl.activeTexture(gl.TEXTURE0);
      gl.uniform1i(this.uniform(program, "u_matteTex"), 1);
      gl.uniform1i(this.uniform(program, "u_matte"), matte ? matteCode : 0);
      gl.uniform2f(this.uniform(program, "u_resolution"), width, height);
      gl.uniformMatrix3fv(this.uniform(program, "u_matrix"), false, layerMatrix(layer, width, height));
      gl.uniform2f(this.uniform(program, "u_texSize"), layer.width, layer.height);
      gl.uniform1f(this.uniform(program, "u_opacity"), Math.max(0, Math.min(1, layer.opacity)));
      const pixel = effectValue(layer.effects, "pixelate", "size_px");
      gl.uniform1i(this.uniform(program, "u_pixelate"), pixel > 1 ? 1 : 0);
      gl.uniform1f(this.uniform(program, "u_pixelSize"), Math.max(2, pixel));
      const chroma = layer.effects.find((item) => item.type === "chroma_key" && item.enabled);
      gl.uniform1i(this.uniform(program, "u_chroma"), chroma ? 1 : 0);
      gl.uniform3f(this.uniform(program, "u_keyColor"), (chroma?.params.red ?? 0) / 255, (chroma?.params.green ?? 255) / 255, (chroma?.params.blue ?? 0) / 255);
      gl.uniform1f(this.uniform(program, "u_similarity"), ((chroma?.params.similarity_milli ?? 0) / 1000) * 1.2);
      gl.uniform1f(this.uniform(program, "u_smoothness"), ((chroma?.params.smoothness_milli ?? 0) / 1000) * 0.6);
      const color = layer.effects.find((item) => item.type === "color" && item.enabled);
      gl.uniform1i(this.uniform(program, "u_color"), color ? 1 : 0);
      gl.uniform1f(this.uniform(program, "u_brightness"), (color?.params.brightness_milli ?? 0) / 1000);
      gl.uniform1f(this.uniform(program, "u_contrast"), (color?.params.contrast_milli ?? 1000) / 1000);
      gl.uniform1f(this.uniform(program, "u_saturation"), (color?.params.saturation_milli ?? 1000) / 1000);
      gl.uniform1f(this.uniform(program, "u_hue"), ((color?.params.hue_millideg ?? 0) / 1000) * (Math.PI / 180));
      gl.uniform1f(this.uniform(program, "u_grayscale"), effectValue(layer.effects, "grayscale", "amount_milli") / 1000);
      gl.uniform1f(this.uniform(program, "u_sepia"), effectValue(layer.effects, "sepia", "amount_milli") / 1000);
      gl.uniform1f(this.uniform(program, "u_invert"), effectValue(layer.effects, "invert", "amount_milli") / 1000);
      gl.uniform1f(this.uniform(program, "u_sharpen"), effectValue(layer.effects, "sharpen", "amount_milli") / 1000);
      gl.uniform1f(this.uniform(program, "u_vignette"), effectValue(layer.effects, "vignette", "amount_milli") / 1000);
      gl.uniform1f(this.uniform(program, "u_vignetteSoft"), effectValue(layer.effects, "vignette", "softness_milli", 500) / 1000);
      const wipe = layer.transition?.type === "wipe_left" ? 1 : layer.transition?.type === "wipe_right" ? 2 : 0;
      gl.uniform1i(this.uniform(program, "u_wipe"), wipe);
      gl.uniform1f(this.uniform(program, "u_progress"), layer.transition?.progress ?? 1);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    }
  }
  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.disposeTargets();
    this.disposeMatteTarget();
    this.gl.deleteTexture(this.sourceTexture);
    this.gl.deleteProgram(this.layerProgram);
    this.gl.deleteProgram(this.blurProgram);
  }
}
