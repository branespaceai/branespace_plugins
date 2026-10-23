/** GLSL ES 3.00 sources for the compositor: one layer pass with the effect chain, one separable blur pass. */
export const QUAD_VERTEX = `#version 300 es
in vec2 a_position;
uniform mat3 u_matrix;
out vec2 v_uv;
void main() {
  v_uv = a_position * 0.5 + 0.5;
  vec3 p = u_matrix * vec3(a_position, 1.0);
  gl_Position = vec4(p.xy, 0.0, 1.0);
}`;

export const LAYER_FRAGMENT = `#version 300 es
precision highp float;
in vec2 v_uv;
out vec4 o;
uniform sampler2D u_tex;
uniform vec2 u_texSize;
uniform float u_opacity;
uniform int u_pixelate;
uniform float u_pixelSize;
uniform int u_chroma;
uniform vec3 u_keyColor;
uniform float u_similarity;
uniform float u_smoothness;
uniform int u_color;
uniform float u_brightness;
uniform float u_contrast;
uniform float u_saturation;
uniform float u_hue;
uniform float u_grayscale;
uniform float u_sepia;
uniform float u_invert;
uniform float u_sharpen;
uniform float u_vignette;
uniform float u_vignetteSoft;
uniform int u_wipe;
uniform float u_progress;
const vec3 LUMA = vec3(0.2126, 0.7152, 0.0722);
vec3 hueRotate(vec3 c, float a) {
  float cs = cos(a); float sn = sin(a);
  mat3 toYiq = mat3(0.299, 0.596, 0.211, 0.587, -0.274, -0.523, 0.114, -0.322, 0.312);
  mat3 toRgb = mat3(1.0, 1.0, 1.0, 0.956, -0.272, -1.106, 0.621, -0.647, 1.703);
  vec3 yiq = toYiq * c;
  float i = yiq.y * cs - yiq.z * sn;
  float q = yiq.y * sn + yiq.z * cs;
  return toRgb * vec3(yiq.x, i, q);
}
void main() {
  vec2 uv = v_uv;
  if (u_wipe == 1 && uv.x > u_progress) discard;
  if (u_wipe == 2 && uv.x < 1.0 - u_progress) discard;
  if (u_pixelate == 1) { vec2 blocks = max(u_texSize / u_pixelSize, vec2(1.0)); uv = (floor(uv * blocks) + 0.5) / blocks; }
  vec4 c = texture(u_tex, uv);
  if (u_sharpen > 0.0) {
    vec2 px = 1.0 / u_texSize;
    vec3 sum = texture(u_tex, uv + vec2(px.x, 0.0)).rgb + texture(u_tex, uv - vec2(px.x, 0.0)).rgb
      + texture(u_tex, uv + vec2(0.0, px.y)).rgb + texture(u_tex, uv - vec2(0.0, px.y)).rgb;
    c.rgb = c.rgb + (c.rgb - sum * 0.25) * u_sharpen * 2.0;
  }
  float alpha = c.a;
  if (u_chroma == 1) {
    float d = distance(c.rgb, u_keyColor);
    alpha *= smoothstep(u_similarity, u_similarity + u_smoothness + 0.0005, d);
  }
  if (u_color == 1) {
    c.rgb = (c.rgb - 0.5) * u_contrast + 0.5 + u_brightness;
    float l = dot(c.rgb, LUMA);
    c.rgb = mix(vec3(l), c.rgb, u_saturation);
    if (u_hue != 0.0) c.rgb = hueRotate(c.rgb, u_hue);
  }
  if (u_grayscale > 0.0) { float l = dot(c.rgb, LUMA); c.rgb = mix(c.rgb, vec3(l), u_grayscale); }
  if (u_sepia > 0.0) {
    vec3 s = vec3(dot(c.rgb, vec3(0.393, 0.769, 0.189)), dot(c.rgb, vec3(0.349, 0.686, 0.168)), dot(c.rgb, vec3(0.272, 0.534, 0.131)));
    c.rgb = mix(c.rgb, s, u_sepia);
  }
  if (u_invert > 0.0) c.rgb = mix(c.rgb, 1.0 - c.rgb, u_invert);
  if (u_vignette > 0.0) {
    float r = length(v_uv - 0.5) * 1.4142;
    float v = smoothstep(1.0 - u_vignetteSoft, 1.001, r);
    c.rgb *= 1.0 - v * u_vignette;
  }
  o = vec4(clamp(c.rgb, 0.0, 1.0), clamp(alpha, 0.0, 1.0) * u_opacity);
}`;

export const BLUR_FRAGMENT = `#version 300 es
precision highp float;
in vec2 v_uv;
out vec4 o;
uniform sampler2D u_tex;
uniform vec2 u_step;
void main() {
  vec4 sum = texture(u_tex, v_uv) * 0.2270270270;
  sum += texture(u_tex, v_uv + u_step * 1.3846153846) * 0.3162162162;
  sum += texture(u_tex, v_uv - u_step * 1.3846153846) * 0.3162162162;
  sum += texture(u_tex, v_uv + u_step * 3.2307692308) * 0.0702702703;
  sum += texture(u_tex, v_uv - u_step * 3.2307692308) * 0.0702702703;
  o = sum;
}`;
