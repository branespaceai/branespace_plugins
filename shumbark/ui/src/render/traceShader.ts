/**
 * The Path Tracer's shaders (GLSL ES 3.00). The trace shader adds one sample a pixel to the running sums: a ray
 * from the camera, jittered across the pixel (and across the lens for depth of field), bounces through the
 * scene's hierarchy of triangles. At each surface it reads the surface's maps (colour, and bump in texture space
 * as three.js's bump mapping does on screen), takes the light it gives off, then a shadow ray to a light or a
 * glowing triangle picked at random (a point on the light's ball, a direction within a direct light's spread, a
 * point on the triangle), the glow weighed against finding it by the bounce (multiple importance sampling), and
 * a new direction from the surface's diffuse and glossy reflection (three.js's physical terms, sampled by their
 * visible normals) or its glass (rough reflection and refraction about microfacets), opacity letting rays
 * through. Rays that leave see the sky or the background; after a diffuse bounce they gather the sky's light and
 * the ambient light instead. Fog lies over what the camera sees by its depth, as three.js's does. It also sums each pixel's
 * first surface colour and its normal and depth, which guide the noise filter: an edge-avoiding wavelet filter of
 * the light over the surface colour, as strong as the noise the samples' spread says is left. The display shader
 * applies the exposure and tone mapping three.js renders with and encodes sRGB. Data is read at texel centres.
 */
import { ShaderChunk } from "three";

/** Texels a row of the data textures holds, a power of two: a texel's place is a mask and a shift away. */
export const DATA_WIDTH = 2048;

export const VERTEX_SHADER = /* glsl */ `in vec3 position;
void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }`;

const COMMON = /* glsl */ `precision highp float;
precision highp int;
precision highp sampler2D;
precision highp sampler2DArray;
uniform vec2 uSize;
layout(location = 0) out vec4 outColor;
vec4 texel(sampler2D data, int index) {
  return texture(data, (vec2(index & ${DATA_WIDTH - 1}, index >> ${Math.log2(DATA_WIDTH)}) + 0.5) / vec2(textureSize(data, 0)));
}
float luminance(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
`;

export const TRACE_SHADER = COMMON + /* glsl */ `
layout(location = 1) out vec4 outAlbedo;
layout(location = 2) out vec4 outGuide;
uniform sampler2D uPrevious, uPreviousAlbedo, uPreviousGuide, uTriangles, uNormals, uUvs, uNodes, uSurfaces, uLights, uEmitters, uEnvironment, uEnvRows, uEnvColumns;
uniform sampler2DArray uMaps;
uniform int uLightCount, uEmitterCount, uSample, uBounces, uSky, uFog;
uniform mat4 uCameraWorld, uProjectionInverse;
uniform float uEpsilon, uSkyLight, uLensRadius, uFocus, uPixelSize, uPixelSpread, uFogNear, uFogFar, uExposure, uEnvTurn, uEnvStrength;
uniform vec2 uEnvGrid;
uniform vec3 uZenith, uHorizon, uGround, uBackground, uAmbient, uFogColor;
uniform bool uTransparent, uPerspective, uMapped, uEnv;
const float PI = 3.141592653589793, FAR = 1e30;
uint seed;
float random() {
  seed = seed * 747796405u + 2891336453u;
  uint word = ((seed >> ((seed >> 28u) + 4u)) ^ seed) * 277803737u;
  return float((word >> 22u) ^ word) / 4294967296.0;
}
vec3 decoded(vec3 c) { return mix(pow(c * 0.9478672986 + 0.0521327014, vec3(2.4)), c * 0.0773993808, vec3(lessThanEqual(c, vec3(0.04045)))); }
struct Surface {
  vec3 base; float opacity; vec3 f0; float level; vec3 emission; float roughness; float transmission; float ior; bool thin; float metal;
  int colorMap; vec2 colorTile; bool glows; bool face; bool hidden; int bumpMap; vec2 bumpTile; float bump;
};
Surface surfaceAt(int index) {
  int at = index * 6;
  vec4 a = texel(uSurfaces, at), b = texel(uSurfaces, at + 1), c = texel(uSurfaces, at + 2), d = texel(uSurfaces, at + 3), e = texel(uSurfaces, at + 4), f = texel(uSurfaces, at + 5);
  int flags = int(e.w + 0.5);
  return Surface(a.rgb, a.a, b.rgb, b.a, c.rgb, clamp(c.a, 0.0525, 1.0), d.x, max(d.y, 1.0), d.z > 0.5, d.w, int(e.x), e.yz, (flags & 1) != 0,
    (flags & 2) != 0, (flags & 4) != 0, int(f.x), f.yz, f.w);
}
/** What a surface does with light at one point; while it acts as glass, eta is the index on the ray's side over the other's. */
struct Look { vec3 diffuse; vec3 f0; float f90; vec3 glow; float roughness; float eta; bool thin; };
Look lookAt(Surface s, vec2 uv) {
  vec3 base = s.base, glow = s.emission;
  if (s.colorMap >= 0) {
    vec3 c = decoded(textureLod(uMaps, vec3(uv * s.colorTile, float(s.colorMap)), 0.0).rgb);
    base *= c;
    if (s.glows) glow *= c;
  }
  return Look(base * (1.0 - s.metal), mix(s.f0, base, s.metal), mix(s.level, 1.0, s.metal), glow, s.roughness, 0.0, s.thin);
}
vec2 uvAt(int triangle, vec2 at) {
  if (!uMapped) return vec2(0.0);
  vec4 a = texel(uUvs, triangle * 2), b = texel(uUvs, triangle * 2 + 1);
  return a.xy * (1.0 - at.x - at.y) + a.zw * at.x + b.xy * at.y;
}
vec3 inverseOf(vec3 d) { return 1.0 / mix(d, vec3(1e-20), lessThan(abs(d), vec3(1e-20))); }
float slab(vec4 low, vec4 high, vec3 origin, vec3 inverse, float limit) {
  vec3 a = (low.xyz - origin) * inverse, b = (high.xyz - origin) * inverse;
  vec3 near = min(a, b), far = max(a, b);
  float enter = max(max(near.x, near.y), max(near.z, 0.0)), leave = min(min(far.x, far.y), min(far.z, limit));
  return enter <= leave ? enter : FAR;
}
bool hitTriangle(int index, vec3 origin, vec3 direction, float limit, out float t, out vec2 uv) {
  vec3 v0 = texel(uTriangles, index * 3).xyz, e1 = texel(uTriangles, index * 3 + 1).xyz, e2 = texel(uTriangles, index * 3 + 2).xyz;
  vec3 p = cross(direction, e2);
  float det = dot(e1, p);
  if (det == 0.0) return false;
  vec3 s = origin - v0;
  float u = dot(s, p) / det;
  if (u < 0.0 || u > 1.0) return false;
  vec3 q = cross(s, e1);
  float v = dot(direction, q) / det;
  if (v < 0.0 || u + v > 1.0) return false;
  t = dot(e2, q) / det;
  uv = vec2(u, v);
  return t > 0.0 && t < limit;
}
int closest(vec3 origin, vec3 direction, out float best, out vec2 at) {
  vec3 inverse = inverseOf(direction);
  int stack[32];
  int top = 1, found = -1;
  stack[0] = 0;
  best = FAR;
  while (top > 0) {
    int node = stack[--top];
    vec4 low = texel(uNodes, node * 2), high = texel(uNodes, node * 2 + 1);
    if (slab(low, high, origin, inverse, best) == FAR) continue;
    int kind = int(high.w);
    if (kind >= 0) {
      for (int i = 0; i < kind; i++) {
        float t; vec2 uv;
        if (hitTriangle(int(low.w) + i, origin, direction, best, t, uv)) { best = t; at = uv; found = int(low.w) + i; }
      }
    } else if (top < 31) {
      bool ahead = direction[-kind - 1] > 0.0;
      stack[top++] = ahead ? int(low.w) : node + 1;
      stack[top++] = ahead ? node + 1 : int(low.w);
    }
  }
  return found;
}
vec3 transmittance(vec3 origin, vec3 direction, float limit) {
  vec3 inverse = inverseOf(direction), through = vec3(1.0);
  int stack[32];
  int top = 1;
  stack[0] = 0;
  while (top > 0) {
    int node = stack[--top];
    vec4 low = texel(uNodes, node * 2), high = texel(uNodes, node * 2 + 1);
    if (slab(low, high, origin, inverse, limit) == FAR) continue;
    int kind = int(high.w);
    if (kind >= 0) {
      for (int i = 0; i < kind; i++) {
        float t; vec2 uv;
        int index = int(low.w) + i;
        if (!hitTriangle(index, origin, direction, limit, t, uv)) continue;
        int surface = int(texel(uTriangles, index * 3).w);
        // A light's face lets shadows through.
        if ((int(texel(uSurfaces, surface * 6 + 4).w + 0.5) & 2) != 0) continue;
        vec4 colour = texel(uSurfaces, surface * 6), glass = texel(uSurfaces, surface * 6 + 3);
        through *= (1.0 - colour.a) + colour.a * glass.x * colour.rgb * (1.0 - glass.w);
        if (max(through.r, max(through.g, through.b)) < 1e-4) return vec3(0.0);
      }
    } else if (top < 31) {
      stack[top++] = int(low.w);
      stack[top++] = node + 1;
    }
  }
  return through;
}
void basis(vec3 n, out vec3 t, out vec3 b) {
  float s = n.z >= 0.0 ? 1.0 : -1.0, a = -1.0 / (s + n.z), c = n.x * n.y * a;
  t = vec3(1.0 + s * n.x * n.x * a, s * c, -s * n.x);
  b = vec3(c, s + n.y * n.y * a, -n.y);
}
vec3 around(vec3 axis, float cosine) {
  float sine = sqrt(max(0.0, 1.0 - cosine * cosine)), phi = 2.0 * PI * random();
  vec3 t, b;
  basis(axis, t, b);
  return normalize(t * (sine * cos(phi)) + b * (sine * sin(phi)) + axis * cosine);
}
float ggx(float alpha, float nh) { float a2 = alpha * alpha, d = nh * nh * (a2 - 1.0) + 1.0; return a2 / (PI * d * d); }
float visibility(float alpha, float nv, float nl) {
  float a2 = alpha * alpha;
  return 0.5 / max(nl * sqrt(a2 + (1.0 - a2) * nv * nv) + nv * sqrt(a2 + (1.0 - a2) * nl * nl), 1e-12);
}
float smith(float alpha, float nv) { float a2 = alpha * alpha; return 2.0 * nv / (nv + sqrt(a2 + (1.0 - a2) * nv * nv)); }
vec3 schlick(vec3 f0, float f90, float cosine) { return f0 + (vec3(f90) - f0) * pow(1.0 - cosine, 5.0); }
vec3 reflectance(Look l, vec3 n, vec3 wo, vec3 wi) {
  float nl = dot(n, wi), nv = dot(n, wo);
  if (nl <= 0.0 || nv <= 0.0) return vec3(0.0);
  vec3 h = normalize(wi + wo);
  float alpha = l.roughness * l.roughness;
  return l.diffuse / PI + schlick(l.f0, l.f90, max(dot(wo, h), 0.0)) * ggx(alpha, max(dot(n, h), 0.0)) * visibility(alpha, nv, nl);
}
float glossChance(Look l, float nv) {
  float gloss = luminance(schlick(l.f0, l.f90, nv)), matte = luminance(l.diffuse);
  if (matte < 1e-4) return 1.0;
  if (gloss < 1e-4) return 0.0;
  return clamp(gloss / (gloss + matte), 0.1, 0.9);
}
float scatterPdf(Look l, vec3 n, vec3 wo, vec3 wi) {
  float nl = dot(n, wi), nv = max(dot(n, wo), 1e-6);
  if (nl <= 0.0) return 0.0;
  float chance = glossChance(l, nv), alpha = l.roughness * l.roughness;
  return chance * smith(alpha, nv) * ggx(alpha, max(dot(n, normalize(wi + wo)), 0.0)) / (4.0 * nv) + (1.0 - chance) * nl / PI;
}
vec3 visibleNormal(vec3 v, float alpha) {
  vec3 vh = normalize(vec3(alpha * v.x, alpha * v.y, v.z));
  float lengthSquared = vh.x * vh.x + vh.y * vh.y;
  vec3 t1 = lengthSquared > 0.0 ? vec3(-vh.y, vh.x, 0.0) * inversesqrt(lengthSquared) : vec3(1.0, 0.0, 0.0), t2 = cross(vh, t1);
  float r = sqrt(random()), phi = 2.0 * PI * random(), p1 = r * cos(phi), blend = 0.5 * (1.0 + vh.z);
  float p2 = (1.0 - blend) * sqrt(1.0 - p1 * p1) + blend * r * sin(phi);
  vec3 nh = p1 * t1 + p2 * t2 + sqrt(max(0.0, 1.0 - p1 * p1 - p2 * p2)) * vh;
  return normalize(vec3(alpha * nh.x, alpha * nh.y, max(0.0, nh.z)));
}
float fresnel(float cosine, float eta) {
  float sine2 = eta * eta * (1.0 - cosine * cosine);
  if (sine2 >= 1.0) return 1.0;
  float cosT = sqrt(1.0 - sine2), rs = (eta * cosine - cosT) / (eta * cosine + cosT), rp = (cosine - eta * cosT) / (cosine + eta * cosT);
  return 0.5 * (rs * rs + rp * rp);
}
/**
 * Glass's light toward wo from wi on either side, and the chance its sampling picks wi: GGX reflection and
 * refraction about microfacets (Walter et al.), split by the facet's Fresnel term; a thin pane passes light
 * straight on as its reflection mirrored through the pane.
 */
vec3 glass(Look l, vec3 n, vec3 wo, vec3 wi, out float pdf) {
  float nv = dot(n, wo), nl = dot(n, wi), alpha = l.roughness * l.roughness;
  bool through = nl < 0.0, bends = through && !l.thin;
  vec3 v = through && l.thin ? wi - 2.0 * nl * n : wi, h = bends ? -(l.eta * wo + v) : wo + v;
  pdf = 0.0;
  if (nv <= 0.0 || nl == 0.0 || dot(h, h) == 0.0) return vec3(0.0);
  h = normalize(dot(h, n) < 0.0 ? -h : h);
  float oh = dot(wo, h), ih = dot(v, h);
  if (oh <= 0.0 || (bends ? ih >= 0.0 : ih <= 0.0)) return vec3(0.0);
  float f = fresnel(oh, l.eta), share = through ? 1.0 - f : f, d = ggx(alpha, dot(n, h)), g1 = smith(alpha, nv);
  // Refraction gathers or spreads directions with the change of index: wi's measure against the facet's, over a reflection's.
  float measure = bends ? -4.0 * oh * ih / ((l.eta * oh + ih) * (l.eta * oh + ih)) : 1.0;
  pdf = share * g1 * d * measure / (4.0 * nv);
  return (through ? l.diffuse : vec3(1.0)) * share * d * g1 * smith(alpha, abs(nl)) * measure / (4.0 * nv * abs(nl));
}
/** The surface's light toward wo from wi, and the chance its own sampling picks wi. */
vec3 bsdf(Look l, vec3 n, vec3 wo, vec3 wi, out float pdf) {
  if (l.eta > 0.0) return glass(l, n, wo, wi, pdf);
  pdf = scatterPdf(l, n, wo, wi);
  return reflectance(l, n, wo, wi);
}
/** A ray's start just off the surface, on the side it leaves towards. */
vec3 offset(vec3 point, vec3 g, vec3 towards) { return point + g * (dot(towards, g) > 0.0 ? uEpsilon : -uEpsilon); }
/** The share of fog over a surface this deep in front of the eye, as three.js's fog has it: Near to Far, or growing towards Far. */
float fogAt(float depth) {
  return uFog == 1 ? smoothstep(uFogNear, uFogFar, depth) : 1.0 - exp(-4.0 * depth * depth / (uFogFar * uFogFar));
}
vec3 bumped(Surface s, vec3 n, vec2 uv, vec3 e1, vec3 e2, vec2 d1, vec2 d2, float facing, float pixel) {
  float det = d1.x * d2.y - d2.x * d1.y;
  if (abs(det) < 1e-12) return n;
  vec3 pu = (e1 * d2.y - e2 * d1.y) / det, pv = (e2 * d1.x - e1 * d2.x) / det;
  vec2 t = uv * s.bumpTile;
  float layer = float(s.bumpMap), step = 1.0 / float(textureSize(uMaps, 0).x);
  vec2 slope = vec2(
    textureLod(uMaps, vec3(t + vec2(step, 0.0), layer), 0.0).r - textureLod(uMaps, vec3(t - vec2(step, 0.0), layer), 0.0).r,
    textureLod(uMaps, vec3(t + vec2(0.0, step), layer), 0.0).r - textureLod(uMaps, vec3(t - vec2(0.0, step), layer), 0.0).r
  ) / (2.0 * step) * s.bumpTile * s.bump * pixel;
  vec3 r1 = cross(pv, n), r2 = cross(n, pu);
  float area = dot(pu, r1) * facing;
  vec3 bent = abs(area) * n - sign(area) * (slope.x * r1 + slope.y * r2);
  return dot(bent, bent) > 0.0 ? normalize(bent) : n;
}
vec3 skyAt(float z) {
  return decoded(z >= 0.0 ? mix(uHorizon, uZenith, sqrt(z)) : mix(uHorizon, uGround, min(1.0, -z * 6.0)));
}
vec3 escape(vec3 direction, bool lighting) {
  if (!lighting) return uSky == 1 ? skyAt(direction.z) : uBackground;
  return (uSky == 1 ? skyAt(direction.z) * uSkyLight : vec3(0.0)) + uAmbient;
}
// A picture round the scene: equirectangular, rows from the zenith down, turned about +Z; tables choose its bright ways.
float tableAt(sampler2D table, int index) { return texel(table, index >> 2)[index & 3]; }
vec2 envUv(vec3 d) {
  float u = (atan(d.y, d.x) - uEnvTurn) / (2.0 * PI) + 0.5;
  return vec2(u - floor(u), acos(clamp(d.z, -1.0, 1.0)) / PI);
}
vec3 envAt(vec3 d) { return texture(uEnvironment, envUv(d)).rgb * uEnvStrength; }
/** How likely envDirection picks the way d, per steradian. */
float envPdf(vec3 d) {
  vec2 uv = envUv(d);
  int w = int(uEnvGrid.x), h = int(uEnvGrid.y), row = min(int(uv.y * uEnvGrid.y), h - 1), at = row * (w + 1) + min(int(uv.x * uEnvGrid.x), w - 1);
  return (tableAt(uEnvRows, row + 1) - tableAt(uEnvRows, row)) * (tableAt(uEnvColumns, at + 1) - tableAt(uEnvColumns, at)) * float(w * h)
    / (2.0 * PI * PI * sqrt(max(1.0 - d.z * d.z, 1e-8)));
}
/** Where a cumulative table of count + 1 values from start first passes x. */
int search(sampler2D table, int start, int count, float x) {
  int low = 0, high = count - 1;
  while (low < high) {
    int middle = (low + high + 1) / 2;
    if (tableAt(table, start + middle) <= x) low = middle; else high = middle - 1;
  }
  return low;
}
/** How many kinds of light direct() chooses among. */
int lightKinds() { return max(1, int(uLightCount > 0) + int(uEmitterCount > 0) + int(uEnv)); }
vec3 pointLight(Look l, vec3 point, vec3 g, vec3 n, vec3 wo) {
  int index = min(int(random() * float(uLightCount)), uLightCount - 1);
  vec4 a = texel(uLights, index * 4), b = texel(uLights, index * 4 + 1), c = texel(uLights, index * 4 + 2), d = texel(uLights, index * 4 + 3);
  vec3 wi = a.xyz;
  float reach = FAR, strength = 1.0, pdf;
  if (int(a.w) == 2) {
    if (b.w > 0.0) wi = around(a.xyz, 1.0 - random() * (1.0 - cos(b.w)));
  } else {
    vec3 target = a.xyz;
    if (b.w > 0.0) {
      vec3 t, u;
      basis(normalize(a.xyz - point), t, u);
      float r = b.w * sqrt(random()), phi = 2.0 * PI * random();
      target += t * (r * cos(phi)) + u * (r * sin(phi));
    }
    reach = length(target - point);
    wi = (target - point) / reach;
    strength = 1.0 / max(pow(reach, c.w), 0.01);
    if (int(a.w) == 1) strength *= smoothstep(d.x, d.y, dot(-wi, c.xyz));
  }
  vec3 f = bsdf(l, n, wo, wi, pdf);
  if (strength <= 0.0 || max(f.r, max(f.g, f.b)) <= 0.0) return vec3(0.0);
  return b.rgb * strength * f * abs(dot(n, wi)) * transmittance(offset(point, g, wi), wi, reach) * float(uLightCount);
}
vec3 glowLight(Look l, vec3 point, vec3 g, vec3 n, vec3 wo, float pick) {
  float u = random();
  int low = 0, high = uEmitterCount - 1;
  while (low < high) {
    int middle = (low + high) / 2;
    if (texel(uEmitters, middle).y < u) low = middle + 1; else high = middle;
  }
  int triangle = int(texel(uEmitters, low).x);
  vec4 a = texel(uTriangles, triangle * 3), b = texel(uTriangles, triangle * 3 + 1), c = texel(uTriangles, triangle * 3 + 2);
  float r = sqrt(random()), v = random();
  vec2 at = vec2(r * (1.0 - v), r * v);
  vec3 toward = a.xyz + b.xyz * at.x + c.xyz * at.y - point;
  float distance2 = dot(toward, toward), distance = sqrt(distance2);
  vec3 wi = toward / distance, normal = cross(b.xyz, c.xyz);
  float facing = dot(normal, wi) / length(normal), cosine = abs(facing), scatter;
  Surface emitter = surfaceAt(int(a.w));
  // A light's face shines only to the side its edges cross towards.
  if (cosine < 1e-6 || (emitter.face && facing >= 0.0)) return vec3(0.0);
  vec3 f = bsdf(l, n, wo, wi, scatter);
  if (max(f.r, max(f.g, f.b)) <= 0.0) return vec3(0.0);
  float light = pick * b.w * distance2 / cosine;
  vec3 glow = lookAt(emitter, uvAt(triangle, at)).glow;
  return glow * f * abs(dot(n, wi)) * (light / (light * light + scatter * scatter)) * transmittance(offset(point, g, wi), wi, distance - 4.0 * uEpsilon);
}
/** The picture's light from a way chosen by its brightness, weighed against the bounce that could find it. */
vec3 envLight(Look l, vec3 point, vec3 g, vec3 n, vec3 wo, float pick) {
  int w = int(uEnvGrid.x), h = int(uEnvGrid.y), row = search(uEnvRows, 0, h, random()), column = search(uEnvColumns, row * (w + 1), w, random());
  vec2 uv = (vec2(float(column), float(row)) + vec2(random(), random())) / uEnvGrid;
  float phi = (uv.x - 0.5) * 2.0 * PI + uEnvTurn, theta = uv.y * PI, scatter;
  vec3 wi = vec3(sin(theta) * cos(phi), sin(theta) * sin(phi), cos(theta));
  float light = envPdf(wi) * pick;
  vec3 f = bsdf(l, n, wo, wi, scatter);
  if (!(light > 0.0) || max(f.r, max(f.g, f.b)) <= 0.0) return vec3(0.0);
  return envAt(wi) * f * abs(dot(n, wi)) * (light / (light * light + scatter * scatter)) * transmittance(offset(point, g, wi), wi, FAR);
}
vec3 direct(Look l, vec3 point, vec3 g, vec3 n, vec3 wo) {
  int kinds = lightKinds();
  float pick = 1.0 / float(kinds), choice = random() * float(kinds);
  if (uEmitterCount > 0) { if (choice < 1.0) return glowLight(l, point, g, n, wo, pick); choice -= 1.0; }
  if (uEnv) { if (choice < 1.0) return envLight(l, point, g, n, wo, pick); choice -= 1.0; }
  return uLightCount > 0 ? pointLight(l, point, g, n, wo) * float(kinds) : vec3(0.0);
}
void main() {
  uvec2 pixel = uvec2(gl_FragCoord.xy);
  seed = (pixel.x * 1973u + pixel.y * 9277u + uint(uSample) * 26699u) | 1u;
  random();
  vec2 ndc = (floor(gl_FragCoord.xy) + vec2(random(), random())) / uSize * 2.0 - 1.0;
  vec4 near = uProjectionInverse * vec4(ndc, -1.0, 1.0), far = uProjectionInverse * vec4(ndc, 1.0, 1.0);
  vec3 origin = (uCameraWorld * vec4(near.xyz / near.w, 1.0)).xyz;
  vec3 direction = normalize((uCameraWorld * vec4(far.xyz / far.w, 1.0)).xyz - origin);
  if (uPerspective && uLensRadius > 0.0) {
    vec3 eye = uCameraWorld[3].xyz, focused = eye + direction * (uFocus / dot(direction, -normalize(uCameraWorld[2].xyz)));
    float r = uLensRadius * sqrt(random()), phi = 2.0 * PI * random();
    origin = eye + normalize(uCameraWorld[0].xyz) * (r * cos(phi)) + normalize(uCameraWorld[1].xyz) * (r * sin(phi));
    direction = normalize(focused - origin);
  }
  vec3 start = origin, radiance = vec3(0.0), throughput = vec3(1.0), albedo = vec3(1.0);
  vec4 guide = vec4(0.0);
  float alpha = 1.0, lastPdf = 0.0, travelled = 0.0, fog = 0.0;
  bool camera = true, diffused = false, sharp = true;
  int bounce = 0;
  for (int step = 0; step < 96; step++) {
    float t; vec2 at;
    int hit = closest(origin, direction, t, at);
    if (hit < 0) {
      if (camera && uTransparent) {
        alpha = 0.0;
      } else {
        if (uEnv) {
          vec3 seen = envAt(direction);
          if (!sharp) { float light = envPdf(direction) / float(lightKinds()); seen *= lastPdf * lastPdf / (lastPdf * lastPdf + light * light); }
          radiance += throughput * (seen + (diffused ? uAmbient : vec3(0.0)));
        } else radiance += throughput * escape(direction, diffused);
        // Fog hides what lies behind, as in the scanline renderer.
        if (camera) fog = 1.0;
      }
      break;
    }
    Surface s = surfaceAt(int(texel(uTriangles, hit * 3).w));
    vec3 point = origin + direction * t;
    travelled += t;
    vec4 edge1 = texel(uTriangles, hit * 3 + 1);
    vec3 e1 = edge1.xyz, e2 = texel(uTriangles, hit * 3 + 2).xyz, geometric = normalize(cross(e1, e2));
    vec3 shading = texel(uNormals, hit * 3).xyz * (1.0 - at.x - at.y) + texel(uNormals, hit * 3 + 1).xyz * at.x + texel(uNormals, hit * 3 + 2).xyz * at.y;
    shading = dot(shading, shading) > 1e-12 ? normalize(shading) : geometric;
    bool front = dot(shading, direction) < 0.0;
    vec3 n = front ? shading : -shading, g = dot(geometric, n) < 0.0 ? -geometric : geometric;
    // A light's face is seen only from the side it shines to, and by the camera only where it shows in renders.
    if ((s.face && (!front || (camera && s.hidden))) || random() >= s.opacity) { origin = point - g * uEpsilon; continue; }
    vec2 uv = uvAt(hit, at);
    Look look = lookAt(s, uv);
    if (s.bumpMap >= 0 && uMapped) {
      vec4 a = texel(uUvs, hit * 2), b = texel(uUvs, hit * 2 + 1);
      n = bumped(s, n, uv, e1, e2, a.zw - a.xy, b.xy - a.xy, front ? 1.0 : -1.0, uPixelSize + uPixelSpread * travelled);
    }
    if (camera) {
      albedo = s.transmission > 0.5 || s.face ? vec3(1.0) : clamp(look.diffuse + look.f0, 0.0, 1.0);
      guide = vec4(n, length(point - start));
      if (uFog > 0) fog = fogAt(dot(point - uCameraWorld[3].xyz, -normalize(uCameraWorld[2].xyz)));
    }
    camera = false;
    vec3 glow = look.glow;
    if (edge1.w > 0.0 && !sharp) {
      float light = edge1.w * t * t / max(abs(dot(geometric, direction)), 1e-6) / float(lightKinds());
      glow *= lastPdf * lastPdf / (lastPdf * lastPdf + light * light);
    }
    radiance += throughput * glow;
    // A light's face takes in what reaches it.
    if (s.face || bounce > uBounces) break;
    vec3 wo = -direction;
    if (dot(n, wo) <= 0.0) n = g;
    // Glass as often as the surface lets light through: entering, the index of the outside over the glass's.
    if (random() < s.transmission) look.eta = s.thin || front ? 1.0 / s.ior : s.ior;
    radiance += throughput * direct(look, point, g, n, wo);
    float nv = max(dot(n, wo), 1e-6), pdf;
    bool glossy = look.eta > 0.0 || random() < glossChance(look, nv);
    vec3 wi;
    if (glossy) {
      vec3 t1, t2;
      basis(n, t1, t2);
      vec3 h = visibleNormal(vec3(dot(wo, t1), dot(wo, t2), dot(wo, n)), look.roughness * look.roughness);
      h = t1 * h.x + t2 * h.y + n * h.z;
      wi = reflect(-wo, h);
      // Glass lets through what its facet does not reflect: bent, or straight on through a thin pane.
      if (look.eta > 0.0 && random() >= fresnel(dot(wo, h), look.eta)) wi = look.thin ? wi - 2.0 * dot(wi, n) * n : refract(-wo, h, look.eta);
    } else {
      wi = around(n, sqrt(random()));
    }
    vec3 f = bsdf(look, n, wo, wi, pdf);
    if (!(pdf > 0.0)) break;
    throughput *= f * abs(dot(n, wi)) / pdf;
    origin = offset(point, g, wi);
    direction = wi;
    lastPdf = pdf;
    sharp = false;
    if (!glossy) diffused = true;
    bounce++;
    if (bounce >= 3) {
      float keep = clamp(max(throughput.r, max(throughput.g, throughput.b)), 0.05, 0.95);
      if (random() >= keep) break;
      throughput /= keep;
    }
  }
  if (any(isnan(radiance)) || any(isinf(radiance))) radiance = vec3(0.0);
  if (uFog > 0) radiance = mix(radiance, uFogColor, fog);
  // Exposed here, so every sum stays in the range half floats hold, whatever units the lights are in.
  radiance = min(radiance * uExposure, vec3(64.0));
  vec2 here = gl_FragCoord.xy / uSize;
  float brightness = luminance(radiance);
  outColor = texture(uPrevious, here) + vec4(radiance, alpha);
  outAlbedo = texture(uPreviousAlbedo, here) + vec4(albedo, brightness * brightness);
  outGuide = texture(uPreviousGuide, here) + guide;
}`;

/** The noise filter's first pass: the light over the surface colour, and the spread of its mean. */
export const PREPARE_SHADER = COMMON + /* glsl */ `
uniform sampler2D uSum, uAlbedoSum;
uniform float uSamples;
void main() {
  vec2 at = gl_FragCoord.xy / uSize;
  vec4 sum = texture(uSum, at) / uSamples, albedo = texture(uAlbedoSum, at) / uSamples;
  vec3 base = max(albedo.rgb, vec3(0.01));
  float mean = luminance(sum.rgb), scale = max(luminance(base), 0.01);
  outColor = vec4(sum.rgb / base, max(0.0, albedo.a - mean * mean) / uSamples / (scale * scale));
}`;

/** One pass of the edge-avoiding wavelet filter, its taps uStep pixels apart. */
export const FILTER_SHADER = COMMON + /* glsl */ `
uniform sampler2D uInput, uGuideSum;
uniform float uSamples, uStep;
vec3 normalOf(vec4 guide) { return dot(guide.xyz, guide.xyz) > 1e-8 ? normalize(guide.xyz) : vec3(0.0); }
void main() {
  vec2 p = floor(gl_FragCoord.xy);
  vec4 centre = texture(uInput, (p + 0.5) / uSize), guide = texture(uGuideSum, (p + 0.5) / uSize) / uSamples;
  vec3 normal = normalOf(guide);
  float sigma = 4.0 * sqrt(max(centre.a, 0.0)) + 1e-4, weights = 0.0, spread = 0.0;
  vec3 total = vec3(0.0);
  for (int dy = -2; dy <= 2; dy++) {
    for (int dx = -2; dx <= 2; dx++) {
      vec2 q = p + vec2(float(dx), float(dy)) * uStep;
      if (q.x < 0.0 || q.y < 0.0 || q.x >= uSize.x || q.y >= uSize.y) continue;
      vec4 other = texture(uInput, (q + 0.5) / uSize), near = texture(uGuideSum, (q + 0.5) / uSize) / uSamples;
      vec3 otherNormal = normalOf(near);
      float w = (dx == 0 ? 0.375 : abs(dx) == 1 ? 0.25 : 0.0625) * (dy == 0 ? 0.375 : abs(dy) == 1 ? 0.25 : 0.0625);
      w *= exp(-abs(luminance(other.rgb) - luminance(centre.rgb)) / sigma);
      w *= dot(normal, normal) > 0.0 && dot(otherNormal, otherNormal) > 0.0 ? pow(max(0.0, dot(normal, otherNormal)), 64.0)
        : float(dot(normal, normal) == dot(otherNormal, otherNormal));
      if (guide.w > 0.0 && near.w > 0.0) w *= exp(-abs(guide.w - near.w) / (0.02 * guide.w * uStep + 1e-6));
      total += other.rgb * w;
      spread += other.a * w * w;
      weights += w;
    }
  }
  outColor = vec4(total / weights, spread / (weights * weights));
}`;

/** None, Neutral, AgX and Filmic, as the display shader numbers them. */
export const DISPLAY_SHADER = COMMON + ShaderChunk.tonemapping_pars_fragment + ShaderChunk.colorspace_pars_fragment + /* glsl */ `
uniform sampler2D uSum, uAlbedoSum, uFiltered;
uniform float uSamples;
uniform int uToneMapping;
uniform bool uDenoised;
void main() {
  vec2 at = gl_FragCoord.xy / uSize;
  vec4 sum = texture(uSum, at) / uSamples;
  vec3 color = uDenoised ? texture(uFiltered, at).rgb * max(texture(uAlbedoSum, at).rgb / uSamples, vec3(0.01)) : sum.rgb;
  float alpha = clamp(sum.a, 0.0, 1.0);
  color = alpha > 0.0 ? color / alpha : vec3(0.0);
  color = uToneMapping == 1 ? NeutralToneMapping(color) : uToneMapping == 2 ? AgXToneMapping(color) : uToneMapping == 3 ? ACESFilmicToneMapping(color) : LinearToneMapping(color);
  outColor = sRGBTransferOETF(vec4(color, alpha));
}`;
