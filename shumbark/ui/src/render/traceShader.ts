/**
 * The Path Tracer's shaders (GLSL ES 3.00). The trace shader adds one sample a pixel to the running sums: a ray
 * from the camera, jittered across the pixel (and across the lens for depth of field), bounces through the
 * scene's hierarchy of triangles. At each surface it reads the surface's maps as three.js does (colour, glow,
 * roughness, metalness, an Opacity map's cut-outs, and a Normal or else a Bump map bending the normal in texture
 * space), takes the light it gives off, then a shadow ray to a light or a glowing triangle picked by its share of
 * the light (a point on the light's ball, a direction within a direct light's spread, a point on the triangle), the glow
 * weighed against finding it by the bounce (multiple importance sampling), and a new direction from the
 * surface's coat, glossy and diffuse reflection (three.js's physical terms with sheen, the light rough facets lose
 * between them given back, sampled by their visible normals) or its glass (rough reflection and refraction about
 * microfacets), opacity letting rays through and absorbing glass taking light by the way through it. Rays that
 * leave see the sky or the background; after a diffuse bounce they gather the sky's light and
 * the ambient light instead. Fog lies over what the camera sees by its depth, as three.js's does. It also sums each pixel's
 * first surface colour and its normal and depth, which guide the noise filter: an edge-avoiding wavelet filter of
 * the light over the surface colour, as strong as the noise the samples' spread says is left. The display shader
 * applies the exposure and tone mapping three.js renders with and encodes sRGB. Data is read at texel centres.
 */
import { ShaderChunk } from "three";
import { GLARE_LEVELS } from "./glare";
import { SCATTER_SIZE } from "./energy";
import { PROFILE_PHI, PROFILE_THETA } from "../textures/ies";
import { LIGHT_TEXELS, SURFACE_FLAGS, SURFACE_TEXELS } from "./traceScene";

/** Texels a row of the data textures holds, a power of two: a texel's place is a mask and a shift away. */
export const DATA_WIDTH = 2048;
/**
 * The most light, in the picture's range after exposure (1 is white), that a path brings in by way of a rough
 * surface before the one the light reached it by: rarer paths are held there, which takes the brightest specks
 * (fireflies) out of what diffuse surfaces gather by chance. Light seen directly or reflected straight back, and a
 * surface's own direct light, are held only within half floats.
 */
export const FIREFLY_LIMIT = 16;
/** Pixels a side of the blocks whose pixels still refining are counted together, for the trace to know when all have stopped. */
export const REDUCE_BLOCK = 32;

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
// Sixteen textures at most, as some graphics cards hold: the picture's tables share one, the light profiles the lights'.
uniform sampler2D uPrevious, uPreviousAlbedo, uPreviousGuide, uStopped, uTriangles, uNormals, uUvs, uNodes, uSurfaces, uLights, uEmitters, uEnvironment, uEnvTables, uScatter;
uniform sampler2DArray uMaps;
uniform int uLightCount, uEmitterCount, uSample, uBounces, uSky, uFog, uProfileStart, uEnvColumnsAt;
uniform mat4 uCameraWorld, uProjectionInverse;
uniform float uEpsilon, uSkyLight, uLensRadius, uFocus, uPixelSize, uPixelSpread, uFogNear, uFogFar, uExposure, uEnvTurn, uEnvStrength, uPickGlow, uPickEnv;
uniform vec2 uEnvGrid;
uniform vec3 uZenith, uHorizon, uGround, uBackground, uAmbient, uFogColor;
uniform bool uTransparent, uPerspective, uMapped, uEnv;
const float PI = 3.141592653589793, FAR = 1e30;
uint seed;
/** An integer hash (Wellons' lowbias32), so that each pixel and each sample starts a stream of its own. */
uint hash(uint value) {
  value ^= value >> 16u; value *= 0x7feb352du; value ^= value >> 15u; value *= 0x846ca68bu; value ^= value >> 16u;
  return value;
}
float random() {
  seed = seed * 747796405u + 2891336453u;
  uint word = ((seed >> ((seed >> 28u) + 4u)) ^ seed) * 277803737u;
  return float((word >> 22u) ^ word) / 4294967296.0;
}
vec3 decoded(vec3 c) { return mix(pow(c * 0.9478672986 + 0.0521327014, vec3(2.4)), c * 0.0773993808, vec3(lessThanEqual(c, vec3(0.04045)))); }
const int FACE = ${SURFACE_FLAGS.face}, HIDDEN = ${SURFACE_FLAGS.hidden}, MAPS = ${SURFACE_FLAGS.maps}, LAYERS = ${SURFACE_FLAGS.layers}, FLIP_GREEN = ${SURFACE_FLAGS.flipGreen};
/** A map's layer (-1 for none), its tiling and a value of its own. */
const vec4 NO_MAP = vec4(-1.0, 1.0, 1.0, 0.0);
struct Surface {
  vec3 base; float opacity; vec3 f0; float level; vec3 emission; float roughness; float transmission; float ior; bool thin; float metal;
  float coat; float coatRoughness; float sheenRoughness; int flags; bool face; bool hidden; vec3 sheen; vec3 absorption;
  vec4 colorMap; vec4 bumpMap; vec4 roughMap; vec4 metalMap; vec4 normalMap; vec4 glowMap; vec4 cutMap;
};
Surface surfaceAt(int index) {
  int at = index * ${SURFACE_TEXELS};
  vec4 a = texel(uSurfaces, at), b = texel(uSurfaces, at + 1), c = texel(uSurfaces, at + 2), d = texel(uSurfaces, at + 3), e = texel(uSurfaces, at + 4);
  int flags = int(e.w + 0.5);
  Surface s = Surface(a.rgb, a.a, b.rgb, b.a, c.rgb, clamp(c.a, 0.0525, 1.0), d.x, max(d.y, 1.0), d.z > 0.5, d.w, e.x, clamp(e.y, 0.0525, 1.0),
    clamp(e.z, 0.07, 1.0), flags, (flags & FACE) != 0, (flags & HIDDEN) != 0, vec3(0.0), vec3(0.0), NO_MAP, NO_MAP, NO_MAP, NO_MAP, NO_MAP, NO_MAP, NO_MAP);
  // A coat, sheen and absorption, and maps, are read only where the surface has them.
  if ((flags & LAYERS) != 0) { s.sheen = texel(uSurfaces, at + 5).rgb; s.absorption = texel(uSurfaces, at + 6).rgb; }
  if ((flags & MAPS) != 0) {
    s.colorMap = texel(uSurfaces, at + 7); s.bumpMap = texel(uSurfaces, at + 8); s.roughMap = texel(uSurfaces, at + 9); s.metalMap = texel(uSurfaces, at + 10);
    s.normalMap = texel(uSurfaces, at + 11); s.glowMap = texel(uSurfaces, at + 12); s.cutMap = texel(uSurfaces, at + 13);
  }
  return s;
}
vec4 mapAt(vec4 map, vec2 uv) { return textureLod(uMaps, vec3(uv * map.yz, map.x), 0.0); }
/** What a surface does with light at one point; while it acts as glass, eta is the index on the ray's side over the other's. */
struct Look {
  vec3 diffuse; vec3 f0; float f90; vec3 glow; float roughness; float eta; bool thin; float coat; float coatRoughness; vec3 sheen; float sheenRoughness;
};
Look lookAt(Surface s, vec2 uv) {
  vec3 base = s.base, glow = s.emission;
  float roughness = s.roughness, metal = s.metal;
  // As three.js reads them: colours in sRGB, roughness from green, metalness from blue.
  if (s.colorMap.x >= 0.0) base *= decoded(mapAt(s.colorMap, uv).rgb);
  if (s.glowMap.x >= 0.0) glow *= decoded(mapAt(s.glowMap, uv).rgb);
  if (s.roughMap.x >= 0.0) roughness = max(roughness * mapAt(s.roughMap, uv).g, 0.0525);
  if (s.metalMap.x >= 0.0) metal *= mapAt(s.metalMap, uv).b;
  return Look(base * (1.0 - metal), mix(s.f0, base, metal), mix(s.level, 1.0, metal), glow, roughness, 0.0, s.thin, s.coat, s.coatRoughness, s.sheen,
    s.sheenRoughness);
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
  vec3 inverse = inverseOf(direction), through = vec3(1.0), optical = vec3(0.0);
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
        int at = int(texel(uTriangles, index * 3).w) * ${SURFACE_TEXELS}, flags = int(texel(uSurfaces, at + 4).w + 0.5);
        // A light's face lets shadows through, as does what an Opacity map cuts away.
        if ((flags & FACE) != 0) continue;
        if ((flags & MAPS) != 0) { vec4 cut = texel(uSurfaces, at + 13); if (cut.x >= 0.0 && mapAt(cut, uvAt(index, uv)).g < 0.5) continue; }
        vec4 colour = texel(uSurfaces, at), glass = texel(uSurfaces, at + 3);
        through *= (1.0 - colour.a) + colour.a * glass.x * colour.rgb * (1.0 - glass.w);
        if (max(through.r, max(through.g, through.b)) < 1e-4) return vec3(0.0);
        // Absorbing glass takes light by the way through it: from where the ray leaves it back to where it enters, in any order.
        if ((flags & LAYERS) != 0 && glass.x > 0.0) {
          vec3 e1 = texel(uTriangles, index * 3 + 1).xyz, e2 = texel(uTriangles, index * 3 + 2).xyz;
          optical += texel(uSurfaces, at + 6).rgb * (dot(cross(e1, e2), direction) < 0.0 ? -t : t);
        }
      }
    } else if (top < 31) {
      stack[top++] = int(low.w);
      stack[top++] = node + 1;
    }
  }
  return through * exp(-max(optical, vec3(0.0)));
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
float coatFresnel(float cosine) { return 0.04 + 0.96 * pow(1.0 - cosine, 5.0); }
/** The share of light GGX reflection this rough keeps at nv after one bounce off its facets (see energy.ts). */
float kept(float roughness, float nv) { return texture(uScatter, (vec2(nv, roughness) * ${SCATTER_SIZE - 1}.0 + 0.5) / ${SCATTER_SIZE}.0).r; }
/** Sheen's facets as three.js has them: Estevez and Kulla's distribution, Neubelt and Pettineo's visibility. */
float charlie(float roughness, float nh) {
  float inverse = 1.0 / (roughness * roughness), sin2h = max(1.0 - nh * nh, 0.0078125);
  return (2.0 + inverse) * pow(sin2h, inverse * 0.5) / (2.0 * PI);
}
float neubelt(float nv, float nl) { return clamp(1.0 / (4.0 * (nl + nv - nl * nv)), 0.0, 1.0); }
/**
 * The light a surface reflects toward wo from wi: three.js's physical terms, the light rough reflection loses
 * between its facets given back by its reflectance (Turquin's compensation), sheen over them and a coat over all.
 */
vec3 reflectance(Look l, vec3 n, vec3 wo, vec3 wi) {
  float nl = dot(n, wi), nv = dot(n, wo);
  if (nl <= 0.0 || nv <= 0.0) return vec3(0.0);
  vec3 h = normalize(wi + wo);
  float alpha = l.roughness * l.roughness, nh = max(dot(n, h), 0.0), vh = max(dot(wo, h), 0.0);
  vec3 f = l.diffuse / PI + schlick(l.f0, l.f90, vh) * ggx(alpha, nh) * visibility(alpha, nv, nl) * (1.0 + l.f0 * (1.0 / kept(l.roughness, nv) - 1.0));
  if (l.sheen != vec3(0.0)) f = f * (1.0 - 0.157 * max(l.sheen.r, max(l.sheen.g, l.sheen.b))) + l.sheen * charlie(l.sheenRoughness, nh) * neubelt(nv, nl);
  if (l.coat > 0.0) {
    float coatAlpha = l.coatRoughness * l.coatRoughness;
    f = f * (1.0 - l.coat * coatFresnel(nv)) + l.coat * coatFresnel(vh) * ggx(coatAlpha, nh) * visibility(coatAlpha, nv, nl);
  }
  return f;
}
/** How often sampling picks the coat's reflection, the surface's own and its diffuse light (with sheen); each there gets a tenth at least. */
vec3 lobes(Look l, float nv) {
  float coated = l.coat * coatFresnel(nv), under = 1.0 - coated;
  vec3 w = vec3(coated, luminance(schlick(l.f0, l.f90, nv)) * under, (luminance(l.diffuse) + luminance(l.sheen)) * under);
  vec3 there = vec3(greaterThan(w, vec3(1e-4)));
  if (there == vec3(0.0)) return vec3(0.0, 1.0, 0.0);
  vec3 p = max(w / (w.x + w.y + w.z), 0.1) * there;
  return p / (p.x + p.y + p.z);
}
float scatterPdf(Look l, vec3 n, vec3 wo, vec3 wi) {
  float nl = dot(n, wi), nv = max(dot(n, wo), 1e-6);
  if (nl <= 0.0) return 0.0;
  vec3 p = lobes(l, nv);
  float nh = max(dot(n, normalize(wi + wo)), 0.0), alpha = l.roughness * l.roughness, coatAlpha = l.coatRoughness * l.coatRoughness;
  return (p.x * smith(coatAlpha, nv) * ggx(coatAlpha, nh) + p.y * smith(alpha, nv) * ggx(alpha, nh)) / (4.0 * nv) + p.z * nl / PI;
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
  vec2 t = uv * s.bumpMap.yz;
  float layer = s.bumpMap.x, step = 1.0 / float(textureSize(uMaps, 0).x);
  vec2 slope = vec2(
    textureLod(uMaps, vec3(t + vec2(step, 0.0), layer), 0.0).r - textureLod(uMaps, vec3(t - vec2(step, 0.0), layer), 0.0).r,
    textureLod(uMaps, vec3(t + vec2(0.0, step), layer), 0.0).r - textureLod(uMaps, vec3(t - vec2(0.0, step), layer), 0.0).r
  ) / (2.0 * step) * s.bumpMap.yz * s.bumpMap.w * pixel;
  vec3 r1 = cross(pv, n), r2 = cross(n, pu);
  float area = dot(pu, r1) * facing;
  vec3 bent = abs(area) * n - sign(area) * (slope.x * r1 + slope.y * r2);
  return dot(bent, bent) > 0.0 ? normalize(bent) : n;
}
/**
 * The front's normal n bent by a Normal map, about the ways u and v grow along the surface scaled together, as
 * three.js's tangent frame has them where meshes carry no tangents.
 */
vec3 normalMapped(Surface s, vec3 n, vec2 uv, vec3 e1, vec3 e2, vec2 d1, vec2 d2) {
  float det = d1.x * d2.y - d2.x * d1.y;
  if (abs(det) < 1e-12) return n;
  vec3 pu = (e1 * d2.y - e2 * d1.y) / det, pv = (e2 * d1.x - e1 * d2.x) / det, r1 = cross(pv, n), r2 = cross(n, pu);
  float area = dot(pu, r1);
  if (abs(area) < 1e-30) return n;
  vec3 tu = r1 / area, tv = r2 / area;
  vec3 m = mapAt(s.normalMap, uv).xyz * 2.0 - 1.0;
  m.xy *= s.normalMap.w * vec2(1.0, (s.flags & FLIP_GREEN) != 0 ? -1.0 : 1.0);
  vec3 bent = (tu * m.x + tv * m.y) * inversesqrt(max(max(dot(tu, tu), dot(tv, tv)), 1e-30)) + n * m.z;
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
  return (tableAt(uEnvTables, row + 1) - tableAt(uEnvTables, row)) * (tableAt(uEnvTables, uEnvColumnsAt + at + 1) - tableAt(uEnvTables, uEnvColumnsAt + at)) * float(w * h)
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
/** A light profile's light in the direction away from it, by its way down and its way across at 0° (see textures/ies.ts). */
float profileAt(float index, vec3 away, vec3 down, vec3 zero) {
  float theta = acos(clamp(dot(away, down), -1.0, 1.0)), phi = atan(dot(away, cross(zero, down)), dot(away, zero) + 1e-12);
  float u = theta / PI * ${PROFILE_THETA - 1}.0, v = (phi < 0.0 ? phi + 2.0 * PI : phi) / (2.0 * PI) * ${PROFILE_PHI - 1}.0;
  int column = min(int(u), ${PROFILE_THETA - 2}), row = min(int(v), ${PROFILE_PHI - 2}), at = uProfileStart + (int(index) * ${PROFILE_PHI} + row) * ${PROFILE_THETA} + column;
  // The profiles follow the lights, a value a texel, blended between the four round the way.
  float a = texel(uLights, at).r, b = texel(uLights, at + 1).r, c = texel(uLights, at + ${PROFILE_THETA}).r, d = texel(uLights, at + ${PROFILE_THETA + 1}).r;
  return mix(mix(a, b, u - float(column)), mix(c, d, u - float(column)), v - float(row));
}
vec3 pointLight(Look l, vec3 point, vec3 g, vec3 n, vec3 wo) {
  // A light chosen by its running chance (see lightPicks).
  float u = random();
  int low = 0, high = uLightCount - 1;
  while (low < high) {
    int middle = (low + high) / 2;
    if (texel(uLights, middle * ${LIGHT_TEXELS} + 3).z < u) low = middle + 1; else high = middle;
  }
  int index = low * ${LIGHT_TEXELS};
  vec4 a = texel(uLights, index), b = texel(uLights, index + 1), c = texel(uLights, index + 2), d = texel(uLights, index + 3), e = texel(uLights, index + 4);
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
    if (e.w >= 0.0) strength *= profileAt(e.w, -wi, c.xyz, e.xyz);
  }
  vec3 f = bsdf(l, n, wo, wi, pdf);
  if (strength <= 0.0 || max(f.r, max(f.g, f.b)) <= 0.0) return vec3(0.0);
  return b.rgb * strength * f * abs(dot(n, wi)) * transmittance(offset(point, g, wi), wi, reach) / (d.w * (1.0 - uPickGlow - uPickEnv));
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
  int w = int(uEnvGrid.x), h = int(uEnvGrid.y), row = search(uEnvTables, 0, h, random()), column = search(uEnvTables, uEnvColumnsAt + row * (w + 1), w, random());
  vec2 uv = (vec2(float(column), float(row)) + vec2(random(), random())) / uEnvGrid;
  float phi = (uv.x - 0.5) * 2.0 * PI + uEnvTurn, theta = uv.y * PI, scatter;
  vec3 wi = vec3(sin(theta) * cos(phi), sin(theta) * sin(phi), cos(theta));
  float light = envPdf(wi) * pick;
  vec3 f = bsdf(l, n, wo, wi, scatter);
  if (!(light > 0.0) || max(f.r, max(f.g, f.b)) <= 0.0) return vec3(0.0);
  return envAt(wi) * f * abs(dot(n, wi)) * (light / (light * light + scatter * scatter)) * transmittance(offset(point, g, wi), wi, FAR);
}
/** Direct light from glowing triangles, the picture round the scene or another light, each sought as often as its share (see lightPicks). */
vec3 direct(Look l, vec3 point, vec3 g, vec3 n, vec3 wo) {
  float choice = random();
  if (choice < uPickGlow) return glowLight(l, point, g, n, wo, uPickGlow);
  if (choice < uPickGlow + uPickEnv) return envLight(l, point, g, n, wo, uPickEnv);
  return uLightCount > 0 ? pointLight(l, point, g, n, wo) : vec3(0.0);
}
/** Light held at a limit, its colour kept. */
vec3 held(vec3 v, float limit) { float most = max(v.r, max(v.g, v.b)); return most > limit ? v * (limit / most) : v; }
/** Light on its way to the camera, exposed, and held at FIREFLY_LIMIT where it came by a rough surface before the last (see there). */
vec3 exposed(vec3 light, bool rare) { return held(light * uExposure, rare ? ${FIREFLY_LIMIT}.0 : 65504.0); }
void main() {
  vec2 here = gl_FragCoord.xy / uSize;
  // A pixel the noise threshold has stopped keeps its sums as they are.
  if (texture(uStopped, here).r > 0.0) {
    outColor = texture(uPrevious, here);
    outAlbedo = texture(uPreviousAlbedo, here);
    outGuide = texture(uPreviousGuide, here);
    return;
  }
  uvec2 pixel = uvec2(gl_FragCoord.xy);
  seed = hash(pixel.x ^ hash(pixel.y ^ hash(uint(uSample))));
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
  // The glass the path is inside: how much of the light each scene unit takes, by colour (none in the open).
  vec3 start = origin, radiance = vec3(0.0), throughput = vec3(1.0), albedo = vec3(1.0), medium = vec3(0.0);
  vec4 guide = vec4(0.0);
  // segment: how far the path has come since it last scattered, through the faces and cut-outs it passed.
  float alpha = 1.0, lastPdf = 0.0, travelled = 0.0, segment = 0.0, fog = 0.0;
  // rough: the path scattered off a rough surface before the last place it scattered; last: it did there.
  bool camera = true, diffused = false, sharp = true, rough = false, last = false;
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
          if (!sharp) { float light = envPdf(direction) * uPickEnv; seen *= lastPdf * lastPdf / (lastPdf * lastPdf + light * light); }
          radiance += exposed(throughput * (seen + (diffused ? uAmbient : vec3(0.0))), rough);
        } else radiance += exposed(throughput * escape(direction, diffused), rough);
        // Fog hides what lies behind, as in the scanline renderer.
        if (camera) fog = 1.0;
      }
      break;
    }
    Surface s = surfaceAt(int(texel(uTriangles, hit * 3).w));
    vec3 point = origin + direction * t;
    travelled += t;
    segment += t;
    // Inside absorbing glass light loses what the glass takes in on the way, whatever it meets there.
    throughput *= exp(-medium * t);
    vec4 edge1 = texel(uTriangles, hit * 3 + 1);
    vec3 e1 = edge1.xyz, e2 = texel(uTriangles, hit * 3 + 2).xyz, geometric = normalize(cross(e1, e2));
    vec3 shading = texel(uNormals, hit * 3).xyz * (1.0 - at.x - at.y) + texel(uNormals, hit * 3 + 1).xyz * at.x + texel(uNormals, hit * 3 + 2).xyz * at.y;
    shading = dot(shading, shading) > 1e-12 ? normalize(shading) : geometric;
    bool front = dot(shading, direction) < 0.0;
    vec3 n = front ? shading : -shading, g = dot(geometric, n) < 0.0 ? -geometric : geometric;
    vec2 uv = uvAt(hit, at);
    // A light's face is seen only from the side it shines to, and by the camera only where it shows in renders; an
    // Opacity map cuts the surface away where it is darker than half.
    if ((s.face && (!front || (camera && s.hidden))) || (s.cutMap.x >= 0.0 && mapAt(s.cutMap, uv).g < 0.5) || random() >= s.opacity) {
      origin = point - g * uEpsilon;
      continue;
    }
    Look look = lookAt(s, uv);
    if (uMapped && (s.normalMap.x >= 0.0 || s.bumpMap.x >= 0.0)) {
      vec4 a = texel(uUvs, hit * 2), b = texel(uUvs, hit * 2 + 1);
      vec2 d1 = a.zw - a.xy, d2 = b.xy - a.xy;
      // As in three.js a Normal map takes the place of a Bump map, and seen from behind its normal turns round with the surface.
      n = s.normalMap.x >= 0.0 ? normalMapped(s, shading, uv, e1, e2, d1, d2) * (front ? 1.0 : -1.0)
        : bumped(s, n, uv, e1, e2, d1, d2, front ? 1.0 : -1.0, uPixelSize + uPixelSpread * travelled);
    }
    if (camera) {
      albedo = s.transmission > 0.5 || s.face ? vec3(1.0) : clamp(look.diffuse + look.f0, 0.0, 1.0);
      guide = vec4(n, length(point - start));
      if (uFog > 0) fog = fogAt(dot(point - uCameraWorld[3].xyz, -normalize(uCameraWorld[2].xyz)));
    }
    camera = false;
    vec3 glow = look.glow;
    if (edge1.w > 0.0 && !sharp) {
      float light = edge1.w * segment * segment / max(abs(dot(geometric, direction)), 1e-6) * uPickGlow;
      glow *= lastPdf * lastPdf / (lastPdf * lastPdf + light * light);
    }
    radiance += exposed(throughput * glow, rough);
    // A light's face takes in what reaches it.
    if (s.face || bounce > uBounces) break;
    vec3 wo = -direction;
    if (dot(n, wo) <= 0.0) n = g;
    // Glass as often as the surface lets light through: entering, the index of the outside over the glass's.
    if (random() < s.transmission) look.eta = s.thin || front ? 1.0 / s.ior : s.ior;
    radiance += exposed(throughput * direct(look, point, g, n, wo), rough || last);
    float nv = max(dot(n, wo), 1e-6), pdf, pick = random();
    vec3 chance = lobes(look, nv);
    // Glass, the coat's reflection or the surface's own, or else its diffuse light.
    bool glossy = look.eta > 0.0 || pick < chance.x + chance.y;
    vec3 wi;
    float lobe = 1.0;
    if (glossy) {
      vec3 t1, t2;
      basis(n, t1, t2);
      lobe = look.eta <= 0.0 && pick < chance.x ? look.coatRoughness : look.roughness;
      vec3 h = visibleNormal(vec3(dot(wo, t1), dot(wo, t2), dot(wo, n)), lobe * lobe);
      h = t1 * h.x + t2 * h.y + n * h.z;
      wi = reflect(-wo, h);
      // Glass lets through what its facet does not reflect: bent, or straight on through a thin pane.
      if (look.eta > 0.0 && random() >= fresnel(dot(wo, h), look.eta)) {
        wi = look.thin ? wi - 2.0 * dot(wi, n) * n : refract(-wo, h, look.eta);
        // Bending in, the path enters the glass; bending out, it is in the open again.
        if (!look.thin) medium = front ? s.absorption : vec3(0.0);
      }
    } else {
      wi = around(n, sqrt(random()));
    }
    vec3 f = bsdf(look, n, wo, wi, pdf);
    if (!(pdf > 0.0)) break;
    throughput *= f * abs(dot(n, wi)) / pdf;
    rough = rough || last;
    last = lobe > 0.1;
    origin = offset(point, g, wi);
    direction = wi;
    segment = 0.0;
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
  // Exposed as it came in, so every sum stays in the range half floats hold, whatever units the lights are in.
  if (uFog > 0) radiance = mix(radiance, uFogColor * uExposure, fog);
  radiance = held(radiance, 65504.0);
  float brightness = luminance(radiance);
  outColor = texture(uPrevious, here) + vec4(radiance, alpha);
  outAlbedo = texture(uPreviousAlbedo, here) + vec4(albedo, brightness * brightness);
  outGuide = texture(uPreviousGuide, here) + guide;
}`;

/** Each pixel's samples: as many as the passes, or as many as it had when the noise threshold stopped it. */
const SAMPLES = /* glsl */ `uniform sampler2D uStopped;
uniform float uSamples;
float samplesAt(vec2 at) { float stopped = texture(uStopped, at).r; return stopped > 0.0 ? stopped : uSamples; }
`;

/** The noise filter's first pass: the light over the surface colour, and the spread of its mean. */
export const PREPARE_SHADER = COMMON + SAMPLES + /* glsl */ `
uniform sampler2D uSum, uAlbedoSum;
void main() {
  vec2 at = gl_FragCoord.xy / uSize;
  float n = samplesAt(at);
  vec4 sum = texture(uSum, at) / n, albedo = texture(uAlbedoSum, at) / n;
  vec3 base = max(albedo.rgb, vec3(0.01));
  float mean = luminance(sum.rgb), scale = max(luminance(base), 0.01);
  // Light and spread are held within half floats: an infinite spread would make the sums of the pixels round it NaN.
  outColor = vec4(min(sum.rgb / base, vec3(65504.0)), min(max(0.0, albedo.a - mean * mean) / n / (scale * scale), 60000.0));
}`;

/**
 * Which pixels stop: each that has not keeps refining until its noise and its neighbours' is below the
 * threshold, the standard error of its mean brightness over the square root of that brightness, as eyes see
 * noise; it then keeps the samples it had, stopped from then on.
 */
export const CONVERGE_SHADER = COMMON + SAMPLES + /* glsl */ `
uniform sampler2D uSum, uAlbedoSum;
uniform float uThreshold;
float noiseAt(vec2 p) {
  vec2 at = (clamp(p, vec2(0.0), uSize - 1.0) + 0.5) / uSize;
  float n = samplesAt(at), mean = luminance(texture(uSum, at).rgb) / n, square = texture(uAlbedoSum, at).a / n;
  return sqrt(max(square - mean * mean, 0.0) / n) / sqrt(mean + 1e-3);
}
void main() {
  vec2 p = floor(gl_FragCoord.xy);
  float stopped = texture(uStopped, (p + 0.5) / uSize).r, worst = 0.0;
  if (stopped == 0.0) for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) worst = max(worst, noiseAt(p + vec2(float(dx), float(dy))));
  outColor = vec4(stopped > 0.0 ? stopped : worst < uThreshold ? uSamples : 0.0, 0.0, 0.0, 1.0);
}`;

/** How many pixels of each block of REDUCE_BLOCK a side still refine; uSize is the blocks', uFrom the picture's. */
export const REDUCE_SHADER = COMMON + /* glsl */ `
uniform sampler2D uStopped;
uniform vec2 uFrom;
void main() {
  vec2 start = floor(gl_FragCoord.xy) * ${REDUCE_BLOCK}.0;
  float refining = 0.0;
  for (int y = 0; y < ${REDUCE_BLOCK}; y++) {
    for (int x = 0; x < ${REDUCE_BLOCK}; x++) {
      vec2 p = start + vec2(float(x), float(y));
      if (p.x < uFrom.x && p.y < uFrom.y && texture(uStopped, (p + 0.5) / uFrom).r == 0.0) refining += 1.0;
    }
  }
  outColor = vec4(refining, 0.0, 0.0, 1.0);
}`;

/** One pass of the edge-avoiding wavelet filter, its taps uStep pixels apart. */
export const FILTER_SHADER = COMMON + SAMPLES + /* glsl */ `
uniform sampler2D uInput, uGuideSum;
uniform float uStep;
vec3 normalOf(vec4 guide) { return dot(guide.xyz, guide.xyz) > 1e-8 ? normalize(guide.xyz) : vec3(0.0); }
void main() {
  vec2 p = floor(gl_FragCoord.xy);
  vec4 centre = texture(uInput, (p + 0.5) / uSize), guide = texture(uGuideSum, (p + 0.5) / uSize) / samplesAt((p + 0.5) / uSize);
  vec3 normal = normalOf(guide);
  float sigma = 4.0 * sqrt(max(centre.a, 0.0)) + 1e-4, weights = 0.0, spread = 0.0;
  vec3 total = vec3(0.0);
  for (int dy = -2; dy <= 2; dy++) {
    for (int dx = -2; dx <= 2; dx++) {
      vec2 q = p + vec2(float(dx), float(dy)) * uStep;
      if (q.x < 0.0 || q.y < 0.0 || q.x >= uSize.x || q.y >= uSize.y) continue;
      vec4 other = texture(uInput, (q + 0.5) / uSize), near = texture(uGuideSum, (q + 0.5) / uSize) / samplesAt((q + 0.5) / uSize);
      vec3 otherNormal = normalOf(near);
      float w = (dx == 0 ? 0.375 : abs(dx) == 1 ? 0.25 : 0.0625) * (dy == 0 ? 0.375 : abs(dy) == 1 ? 0.25 : 0.0625);
      w *= exp(-abs(luminance(other.rgb) - luminance(centre.rgb)) / sigma);
      w *= dot(normal, normal) > 0.0 && dot(otherNormal, otherNormal) > 0.0 ? pow(max(0.0, dot(normal, otherNormal)), 64.0)
        : float(dot(normal, normal) == dot(otherNormal, otherNormal));
      if (guide.w > 0.0 && near.w > 0.0) w *= exp(-abs(guide.w - near.w) / (0.02 * guide.w * uStep + 1e-6));
      // A tap that weighs nothing adds nothing, even where its values do not hold.
      if (!(w > 0.0)) continue;
      total += other.rgb * w;
      spread += other.a * w * w;
      weights += w;
    }
  }
  outColor = vec4(total / weights, spread / (weights * weights));
}`;

/** None, Neutral, AgX and Filmic, as the display shader numbers them. */
export const DISPLAY_SHADER = COMMON + SAMPLES + ShaderChunk.tonemapping_pars_fragment + ShaderChunk.colorspace_pars_fragment + /* glsl */ `
uniform sampler2D uSum, uAlbedoSum, uFiltered, uGlared;
uniform int uToneMapping;
uniform bool uDenoised, uLinear;
uniform float uGlare;
void main() {
  vec2 at = gl_FragCoord.xy / uSize;
  float n = samplesAt(at);
  vec4 sum = texture(uSum, at) / n;
  vec3 color = uDenoised ? texture(uFiltered, at).rgb * max(texture(uAlbedoSum, at).rgb / n, vec3(0.01)) : sum.rgb;
  float alpha = clamp(sum.a, 0.0, 1.0);
  color = alpha > 0.0 ? color / alpha : vec3(0.0);
  // The light as it is, for glare to spread (see glare.ts); then with its share of the spread light.
  if (uLinear) { outColor = vec4(min(color, vec3(65504.0)), 1.0); return; }
  if (uGlare > 0.0) color = mix(color, texture(uGlared, at).rgb / ${GLARE_LEVELS}.0, uGlare);
  color = uToneMapping == 1 ? NeutralToneMapping(color) : uToneMapping == 2 ? AgXToneMapping(color) : uToneMapping == 3 ? ACESFilmicToneMapping(color) : LinearToneMapping(color);
  outColor = sRGBTransferOETF(vec4(color, alpha));
}`;
