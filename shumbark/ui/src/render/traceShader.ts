/**
 * The Path Tracer's shaders (GLSL ES 3.00). The trace shader adds one sample a pixel to the running sum: a ray
 * from the camera, jittered across the pixel, bounces through the scene's hierarchy of triangles; at each surface
 * it takes the light it gives off, a shadow ray to one light picked at random (a point on the light's ball, or a
 * direction within a direct light's spread, which softens shadows), and then a new direction from the surface's
 * diffuse and glossy reflection (three.js's physical terms, sampled by their visible normals) or its glass, with
 * opacity letting rays through. Rays that leave see the sky or the background; after a diffuse bounce they gather
 * the sky's light and the ambient light instead. The display shader averages the sum, applies the exposure and
 * tone mapping three.js renders with, and encodes it as sRGB. Data textures are read at texel centres.
 */
import { ShaderChunk } from "three";

export const VERTEX_SHADER = /* glsl */ `in vec3 position;
void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }`;

const COMMON = /* glsl */ `precision highp float;
precision highp int;
precision highp sampler2D;
uniform vec2 uSize;
out vec4 outColor;
vec4 texel(sampler2D data, int index) {
  ivec2 size = textureSize(data, 0);
  return texture(data, (vec2(float(index % size.x), float(index / size.x)) + 0.5) / vec2(size));
}
`;

export const TRACE_SHADER = COMMON + /* glsl */ `
uniform sampler2D uPrevious, uTriangles, uNormals, uNodes, uSurfaces, uLights;
uniform int uLightCount, uSample, uBounces, uSky;
uniform mat4 uCameraWorld, uProjectionInverse;
uniform float uEpsilon, uSkyLight;
uniform vec3 uZenith, uHorizon, uGround, uBackground, uAmbient;
uniform bool uTransparent;
const float PI = 3.141592653589793, FAR = 1e30;
uint seed;
float random() {
  seed = seed * 747796405u + 2891336453u;
  uint word = ((seed >> ((seed >> 28u) + 4u)) ^ seed) * 277803737u;
  return float((word >> 22u) ^ word) / 4294967296.0;
}
struct Surface { vec3 diffuse; float opacity; vec3 f0; float f90; vec3 emission; float roughness; float transmission; float ior; bool thin; };
Surface surfaceAt(int index) {
  vec4 a = texel(uSurfaces, index * 4), b = texel(uSurfaces, index * 4 + 1), c = texel(uSurfaces, index * 4 + 2), d = texel(uSurfaces, index * 4 + 3);
  return Surface(a.rgb, a.a, b.rgb, b.a, c.rgb, clamp(c.a, 0.0525, 1.0), d.x, max(d.y, 1.0), d.z > 0.5);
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
        vec4 colour = texel(uSurfaces, surface * 4), glass = texel(uSurfaces, surface * 4 + 3);
        through *= (1.0 - colour.a) + colour.a * glass.x * colour.rgb;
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
vec3 reflectance(Surface s, vec3 n, vec3 wo, vec3 wi) {
  float nl = dot(n, wi), nv = dot(n, wo);
  if (nl <= 0.0 || nv <= 0.0) return vec3(0.0);
  vec3 h = normalize(wi + wo);
  float alpha = s.roughness * s.roughness;
  return s.diffuse / PI + schlick(s.f0, s.f90, max(dot(wo, h), 0.0)) * ggx(alpha, max(dot(n, h), 0.0)) * visibility(alpha, nv, nl);
}
float glossChance(Surface s, float nv) {
  const vec3 luma = vec3(0.2126, 0.7152, 0.0722);
  float gloss = dot(schlick(s.f0, s.f90, nv), luma), matte = dot(s.diffuse, luma);
  if (matte < 1e-4) return 1.0;
  if (gloss < 1e-4) return 0.0;
  return clamp(gloss / (gloss + matte), 0.1, 0.9);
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
vec3 skyAt(float z) {
  vec3 c = z >= 0.0 ? mix(uHorizon, uZenith, sqrt(z)) : mix(uHorizon, uGround, min(1.0, -z * 6.0));
  return mix(pow(c * 0.9478672986 + 0.0521327014, vec3(2.4)), c * 0.0773993808, vec3(lessThanEqual(c, vec3(0.04045))));
}
vec3 escape(vec3 direction, bool lighting) {
  if (!lighting) return uSky == 1 ? skyAt(direction.z) : uBackground;
  return (uSky == 1 ? skyAt(direction.z) * uSkyLight : vec3(0.0)) + uAmbient;
}
vec3 lightAt(Surface s, vec3 origin, vec3 n, vec3 wo) {
  int index = min(int(random() * float(uLightCount)), uLightCount - 1);
  vec4 a = texel(uLights, index * 4), b = texel(uLights, index * 4 + 1), c = texel(uLights, index * 4 + 2), d = texel(uLights, index * 4 + 3);
  vec3 wi = a.xyz;
  float reach = FAR, strength = 1.0;
  if (int(a.w) == 2) {
    if (b.w > 0.0) wi = around(a.xyz, 1.0 - random() * (1.0 - cos(b.w)));
  } else {
    vec3 target = a.xyz;
    if (b.w > 0.0) {
      vec3 t, u;
      basis(normalize(a.xyz - origin), t, u);
      float r = b.w * sqrt(random()), phi = 2.0 * PI * random();
      target += t * (r * cos(phi)) + u * (r * sin(phi));
    }
    reach = length(target - origin);
    wi = (target - origin) / reach;
    strength = 1.0 / max(pow(reach, c.w), 0.01);
    if (int(a.w) == 1) strength *= smoothstep(d.x, d.y, dot(-wi, c.xyz));
  }
  float nl = dot(n, wi);
  if (nl <= 0.0 || strength <= 0.0) return vec3(0.0);
  vec3 f = reflectance(s, n, wo, wi);
  if (max(f.r, max(f.g, f.b)) <= 0.0) return vec3(0.0);
  return b.rgb * strength * f * nl * transmittance(origin, wi, reach) * float(uLightCount);
}
void main() {
  uvec2 pixel = uvec2(gl_FragCoord.xy);
  seed = (pixel.x * 1973u + pixel.y * 9277u + uint(uSample) * 26699u) | 1u;
  random();
  vec2 ndc = (floor(gl_FragCoord.xy) + vec2(random(), random())) / uSize * 2.0 - 1.0;
  vec4 near = uProjectionInverse * vec4(ndc, -1.0, 1.0), far = uProjectionInverse * vec4(ndc, 1.0, 1.0);
  vec3 origin = (uCameraWorld * vec4(near.xyz / near.w, 1.0)).xyz;
  vec3 direction = normalize((uCameraWorld * vec4(far.xyz / far.w, 1.0)).xyz - origin);
  vec3 radiance = vec3(0.0), throughput = vec3(1.0);
  float alpha = 1.0;
  bool camera = true, diffused = false;
  int bounce = 0;
  for (int step = 0; step < 96; step++) {
    float t; vec2 uv;
    int hit = closest(origin, direction, t, uv);
    if (hit < 0) {
      if (camera && uTransparent) alpha = 0.0;
      else radiance += throughput * escape(direction, diffused);
      break;
    }
    Surface s = surfaceAt(int(texel(uTriangles, hit * 3).w));
    vec3 point = origin + direction * t;
    vec3 geometric = normalize(cross(texel(uTriangles, hit * 3 + 1).xyz, texel(uTriangles, hit * 3 + 2).xyz));
    vec3 shading = texel(uNormals, hit * 3).xyz * (1.0 - uv.x - uv.y) + texel(uNormals, hit * 3 + 1).xyz * uv.x + texel(uNormals, hit * 3 + 2).xyz * uv.y;
    shading = dot(shading, shading) > 1e-12 ? normalize(shading) : geometric;
    bool front = dot(shading, direction) < 0.0;
    vec3 n = front ? shading : -shading, g = dot(geometric, n) < 0.0 ? -geometric : geometric;
    if (random() >= s.opacity) { origin = point - g * uEpsilon; continue; }
    camera = false;
    radiance += throughput * s.emission;
    if (bounce > uBounces) break;
    vec3 wo = -direction;
    if (dot(n, wo) <= 0.0) n = g;
    if (random() < s.transmission) {
      float eta = s.thin ? 1.0 : front ? 1.0 / s.ior : s.ior, cosine = clamp(dot(wo, n), 0.0, 1.0);
      vec3 bent = s.thin ? direction : refract(direction, n, eta);
      if (dot(bent, bent) == 0.0 || random() < fresnel(cosine, s.thin ? 1.0 / s.ior : eta)) {
        direction = reflect(direction, n);
        origin = point + g * uEpsilon;
      } else {
        direction = normalize(bent);
        origin = point - g * uEpsilon;
        throughput *= s.diffuse;
      }
    } else {
      origin = point + g * uEpsilon;
      if (uLightCount > 0) radiance += throughput * lightAt(s, origin, n, wo);
      float nv = max(dot(n, wo), 1e-6), chance = glossChance(s, nv), alphaR = s.roughness * s.roughness;
      vec3 wi;
      bool glossy = random() < chance;
      if (glossy) {
        vec3 t1, t2;
        basis(n, t1, t2);
        vec3 h = visibleNormal(vec3(dot(wo, t1), dot(wo, t2), dot(wo, n)), alphaR);
        wi = reflect(-wo, t1 * h.x + t2 * h.y + n * h.z);
      } else {
        wi = around(n, sqrt(random()));
      }
      float nl = dot(n, wi);
      if (nl <= 0.0) break;
      vec3 h = normalize(wi + wo);
      float pdf = chance * smith(alphaR, nv) * ggx(alphaR, max(dot(n, h), 0.0)) / (4.0 * nv) + (1.0 - chance) * nl / PI;
      if (!(pdf > 0.0)) break;
      throughput *= reflectance(s, n, wo, wi) * nl / pdf;
      direction = wi;
      if (!glossy) diffused = true;
    }
    bounce++;
    if (bounce >= 3) {
      float keep = clamp(max(throughput.r, max(throughput.g, throughput.b)), 0.05, 0.95);
      if (random() >= keep) break;
      throughput /= keep;
    }
  }
  if (any(isnan(radiance)) || any(isinf(radiance))) radiance = vec3(0.0);
  outColor = texture(uPrevious, gl_FragCoord.xy / uSize) + vec4(min(radiance, vec3(64.0)), alpha);
}`;

/** None, Neutral, AgX and Filmic, as the display shader numbers them. */
export const DISPLAY_SHADER = COMMON + ShaderChunk.tonemapping_pars_fragment + ShaderChunk.colorspace_pars_fragment + /* glsl */ `
uniform sampler2D uSum;
uniform float uSamples;
uniform int uToneMapping;
void main() {
  vec4 sum = texture(uSum, gl_FragCoord.xy / uSize) / uSamples;
  float alpha = clamp(sum.a, 0.0, 1.0);
  vec3 color = alpha > 0.0 ? sum.rgb / alpha : vec3(0.0);
  color = uToneMapping == 1 ? NeutralToneMapping(color) : uToneMapping == 2 ? AgXToneMapping(color) : uToneMapping == 3 ? ACESFilmicToneMapping(color) : LinearToneMapping(color);
  outColor = sRGBTransferOETF(vec4(color, alpha));
}`;
