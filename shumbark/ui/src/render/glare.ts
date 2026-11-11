/**
 * Glare: bright light spreading round itself, as it does in a lens and in the eye. The picture, in linear light
 * before tone mapping, is halved again and again, each half a blur of the last, then built back up, each level
 * adding the one below blurred again: a sum of blurs each twice as wide as the last, which spreads light over a
 * falloff wide at its foot and narrow at its peak, as light scattered in a lens falls off. A share of the light (the
 * render's Glare) takes that spread; only light far above white shows much of it, the rest spreading into
 * surroundings as bright as itself.
 */
import { GLSL3, HalfFloatType, LinearFilter, RawShaderMaterial, RGBAFormat, WebGLRenderTarget, type IUniform, type Texture, type WebGLRenderer } from "three";
import { FullScreenQuad, Pass } from "three/examples/jsm/postprocessing/Pass.js";

/** Halvings of the picture the spread reaches down to. */
export const GLARE_LEVELS = 6;
/** The share of the light a Glare of 100 percent spreads. */
export const GLARE_SHARE = 0.2;

const VERTEX = /* glsl */ `in vec3 position;
void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const HEAD = /* glsl */ `precision highp float;
uniform vec2 uSize, uTexel;
out vec4 color;
`;
/** A half-size level: each texel the mean of the sixteen under it and round it, the four under it counting most. */
const DOWN = HEAD + /* glsl */ `uniform sampler2D uSource;
void main() {
  vec2 at = gl_FragCoord.xy / uSize;
  vec4 sum = texture(uSource, at) * 4.0;
  for (int k = 0; k < 4; k++) sum += texture(uSource, at + vec2(k < 2 ? -1.0 : 1.0, k % 2 == 0 ? -1.0 : 1.0) * uTexel);
  color = vec4(min(sum.rgb / 8.0, vec3(65504.0)), 1.0);
}`;
/** A level built back up: its own light and the level below, blurred again by a tent of nine taps. */
const UP = HEAD + /* glsl */ `uniform sampler2D uLevel, uLower;
void main() {
  vec2 at = gl_FragCoord.xy / uSize;
  vec3 sum = vec3(0.0);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) sum += texture(uLower, at + vec2(float(x), float(y)) * uTexel).rgb * float((2 - abs(x)) * (2 - abs(y)));
  color = vec4(min(texture(uLevel, at).rgb + sum / 16.0, vec3(65504.0)), 1.0);
}`;
/** The picture with a share of its light spread as glare; its transparency kept. */
const MIX = HEAD + /* glsl */ `uniform sampler2D uPicture, uSpread;
uniform float uShare;
void main() {
  vec2 at = gl_FragCoord.xy / uSize;
  vec4 picture = texture(uPicture, at);
  color = vec4(mix(picture.rgb, texture(uSpread, at).rgb / ${GLARE_LEVELS}.0, uShare), picture.a);
}`;

/** The levels a picture's glare spreads through, with their passes; one size of picture, kept for every frame. */
export class Glare {
  readonly #downs: WebGLRenderTarget[] = [];
  readonly #ups: WebGLRenderTarget[] = [];
  readonly #passes: { material: RawShaderMaterial; quad: FullScreenQuad }[] = [];
  readonly #down: { material: RawShaderMaterial; quad: FullScreenQuad };
  readonly #up: { material: RawShaderMaterial; quad: FullScreenQuad };
  readonly mix: { material: RawShaderMaterial; quad: FullScreenQuad };

  constructor(readonly width: number, readonly height: number) {
    for (let level = 1; level <= GLARE_LEVELS; level += 1) {
      const [w, h] = [Math.max(1, Math.ceil(width / 2 ** level)), Math.max(1, Math.ceil(height / 2 ** level))];
      const target = () => new WebGLRenderTarget(w, h, { type: HalfFloatType, format: RGBAFormat, minFilter: LinearFilter, magFilter: LinearFilter, depthBuffer: false, generateMipmaps: false });
      this.#downs.push(target());
      this.#ups.push(target());
    }
    const pass = (fragmentShader: string, uniforms: Record<string, IUniform>) => {
      const material = new RawShaderMaterial({
        glslVersion: GLSL3, vertexShader: VERTEX, fragmentShader, depthTest: false, depthWrite: false, uniforms: { uSize: { value: [1, 1] }, uTexel: { value: [1, 1] }, ...uniforms },
      });
      const made = { material, quad: new FullScreenQuad(material) };
      this.#passes.push(made);
      return made;
    };
    this.#down = pass(DOWN, { uSource: { value: null } });
    this.#up = pass(UP, { uLevel: { value: null }, uLower: { value: null } });
    this.mix = pass(MIX, { uPicture: { value: null }, uSpread: { value: null }, uShare: { value: 0 } });
  }

  /** The picture's light spread through every level, at half its size: `GLARE_LEVELS` times the mean of its blurs. */
  spread(renderer: WebGLRenderer, picture: Texture): Texture {
    let source = picture, [w, h] = [this.width, this.height];
    for (const target of this.#downs) {
      this.#draw(renderer, this.#down, target, { uSource: source, uTexel: [1 / w, 1 / h] });
      [source, w, h] = [target.texture, target.width, target.height];
    }
    let lower = this.#downs[GLARE_LEVELS - 1]!;
    for (let level = GLARE_LEVELS - 2; level >= 0; level -= 1) {
      this.#draw(renderer, this.#up, this.#ups[level]!, { uLevel: this.#downs[level]!.texture, uLower: lower.texture, uTexel: [1 / lower.width, 1 / lower.height] });
      lower = this.#ups[level]!;
    }
    return lower.texture;
  }

  /** Draws the picture with `share` of its light spread as glare into `into` (the screen when null). */
  apply(renderer: WebGLRenderer, picture: Texture, share: number, into: WebGLRenderTarget | null): void {
    const spread = this.spread(renderer, picture);
    this.#draw(renderer, this.mix, into, { uPicture: picture, uSpread: spread, uShare: share }, [this.width, this.height]);
  }

  #draw(renderer: WebGLRenderer, pass: { material: RawShaderMaterial; quad: FullScreenQuad }, into: WebGLRenderTarget | null, values: Record<string, unknown>, size?: number[]): void {
    for (const [key, value] of Object.entries(values)) pass.material.uniforms[key]!.value = value;
    pass.material.uniforms.uSize!.value = size ?? (into ? [into.width, into.height] : [this.width, this.height]);
    renderer.setRenderTarget(into);
    pass.quad.render(renderer);
  }

  dispose(): void {
    for (const target of [...this.#downs, ...this.#ups]) target.dispose();
    for (const { material, quad } of this.#passes) { material.dispose(); quad.dispose(); }
  }
}

/** Glare as a step of a scanline render's passes, before its tone mapping. */
export class GlarePass extends Pass {
  readonly #glare: Glare;

  constructor(width: number, height: number, readonly share: number) {
    super();
    this.#glare = new Glare(width, height);
  }

  override render(renderer: WebGLRenderer, writeBuffer: WebGLRenderTarget, readBuffer: WebGLRenderTarget): void {
    this.#glare.apply(renderer, readBuffer.texture, this.share, this.renderToScreen ? null : writeBuffer);
  }

  override dispose(): void { this.#glare.dispose(); }
}
