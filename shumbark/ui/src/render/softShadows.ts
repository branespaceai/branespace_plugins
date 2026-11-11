/**
 * What scanline renders add to three.js's physical material: shadows that soften with the size of their light and
 * sharpen where objects touch (percentage-closer soft shadows), and light profiles shaping point lights. Renders
 * keep three.js's basic shadow maps, which hold plain depths, and these functions take the place of its shadow
 * tests; each tap compares at the receiver's own slope, so taps beside it do not shadow it (receiver plane depth
 * bias). A light's `shadow.radius` says how: 0 or more softens its shadow over that many map texels, as its Sample
 * Range does; below 0 its shadow softens with the light's size, its magnitude the penumbra in map units for each
 * unit of depth between what casts the shadow and what receives it. That is one number for every light: depth in
 * an orthographic map grows with distance and in a perspective one with its inverse, as penumbras do.
 */
import { DirectionalLight, MeshPhysicalMaterial, OrthographicCamera, PerspectiveCamera, PointLight, ShaderChunk, SpotLight, Vector3, Vector4, type DataTexture, type IUniform, type Light } from "three";
import { PROFILE_PHI, PROFILE_THETA } from "../textures/ies";

/** Taps of the filter, and of the search for what casts the shadow. */
const TAPS = 32, SEARCH_TAPS = 16;
/** The widest a shadow softens, in map units, so that a large light's shadow stays a shadow. */
const WIDEST = 0.1;

const SOFT_SHADOWS = /* glsl */ `
#if defined( USE_SHADOWMAP ) && defined( SHADOWMAP_TYPE_BASIC )
// Each pixel's taps turned at random, unlike its neighbours', so supersampling averages their error away rather than lining it up.
float softNoise( vec2 position ) { return fract( sin( dot( position, vec2( 12.9898, 78.233 ) ) ) * 43758.5453 ); }
vec2 softDisc( int index, int count, float turn ) {
	float r = sqrt( ( float( index ) + 0.5 ) / float( count ) ), angle = float( index ) * 2.399963229728653 + turn;
	return vec2( cos( angle ), sin( angle ) ) * r;
}
float softShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
	shadowCoord.xyz /= shadowCoord.w;
	shadowCoord.z += shadowBias;
	// How depth changes across the map at the receiver, so taps beside it compare at its slope (worked out before any return).
	vec3 dx = dFdx( shadowCoord.xyz ), dy = dFdy( shadowCoord.xyz );
	if ( shadowCoord.x < 0.0 || shadowCoord.x > 1.0 || shadowCoord.y < 0.0 || shadowCoord.y > 1.0 || shadowCoord.z > 1.0 ) return 1.0;
	float det = dx.x * dy.y - dx.y * dy.x;
	vec2 slope = abs( det ) > 1e-14 ? vec2( dy.y * dx.z - dx.y * dy.z, dx.x * dy.z - dy.x * dx.z ) / det : vec2( 0.0 );
	slope = clamp( slope, -2.0, 2.0 );
	float texel = 1.0 / shadowMapSize.x, turn = softNoise( gl_FragCoord.xy ) * PI2, radius = shadowRadius * texel;
	// A tap reads its texel's depth wherever in the texel it falls: allow the receiver's slope across half a texel each way.
	shadowCoord.z -= ( abs( slope.x ) + abs( slope.y ) ) * texel * 0.5;
	if ( shadowRadius < 0.0 ) {
		// The blockers' mean depth within the widest penumbra they could cast, which sets how far the shadow spreads.
		float size = - shadowRadius, search = clamp( size * shadowCoord.z, texel, ${WIDEST} ), sum = 0.0, found = 0.0;
		for ( int i = 0; i < ${SEARCH_TAPS}; i ++ ) {
			vec2 offset = softDisc( i, ${SEARCH_TAPS}, turn ) * search;
			float depth = texture2D( shadowMap, shadowCoord.xy + offset ).r, behind = shadowCoord.z + dot( slope, offset ) - depth;
			// Only what lies near enough the way to the point to hide part of the light from it.
			if ( behind > 0.0 && length( offset ) <= size * behind ) { sum += depth; found += 1.0; }
		}
		if ( found == 0.0 ) return 1.0;
		radius = clamp( size * ( shadowCoord.z - sum / found ), texel, ${WIDEST} );
	}
	float lit = 0.0;
	for ( int i = 0; i < ${TAPS}; i ++ ) {
		vec2 offset = softDisc( i, ${TAPS}, turn ) * radius;
		lit += step( shadowCoord.z + dot( slope, offset ), texture2D( shadowMap, shadowCoord.xy + offset ).r );
	}
	return mix( 1.0, lit / ${TAPS}.0, shadowIntensity );
}
/** A point's perspective depth in a cube map's face, its bias a share of its distance. */
float cubeDepth( vec3 point, float bias, float near, float far ) {
	vec3 away = abs( point );
	float depth = max( max( away.x, away.y ), away.z ) * ( 1.0 + bias );
	return far * ( depth - near ) / ( depth * ( far - near ) );
}
float softPointShadow( samplerCube shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord, float shadowCameraNear, float shadowCameraFar ) {
	// The receiving surface round the point, from the light (worked out before any return), where each tap's way meets it.
	vec3 point = shadowCoord.xyz, surface = cross( dFdx( point ), dFdy( point ) ), away = abs( point );
	float depth = max( max( away.x, away.y ), away.z );
	if ( depth > shadowCameraFar || depth < shadowCameraNear ) return 1.0;
	float dp = cubeDepth( point, shadowBias, shadowCameraNear, shadowCameraFar ), reach = dot( surface, point );
	vec3 way = normalize( point ), side = normalize( cross( way, abs( way.y ) < 0.9 ? vec3( 0.0, 1.0, 0.0 ) : vec3( 1.0, 0.0, 0.0 ) ) ), up = cross( way, side );
	// A cube face spans 2 at a distance of 1.
	float texel = 2.0 / shadowMapSize.x, turn = softNoise( gl_FragCoord.xy ) * PI2, radius = shadowRadius * texel, allow = 0.0;
	// A tap reads its texel's depth wherever in the texel it falls: allow the receiver's depth change across a texel.
	for ( int k = 0; k < 2; k ++ ) {
		vec3 tap = way + ( k == 0 ? side : up ) * texel;
		float facing = dot( surface, tap );
		if ( facing * reach > 0.0 ) allow = max( allow, abs( cubeDepth( tap * ( reach / facing ), shadowBias, shadowCameraNear, shadowCameraFar ) - dp ) );
	}
	dp -= allow;
	if ( shadowRadius < 0.0 ) {
		float size = - shadowRadius, search = clamp( size * dp, texel, ${WIDEST * 2} ), sum = 0.0, found = 0.0;
		for ( int i = 0; i < ${SEARCH_TAPS}; i ++ ) {
			vec2 offset = softDisc( i, ${SEARCH_TAPS}, turn ) * search;
			vec3 tap = way + side * offset.x + up * offset.y;
			float facing = dot( surface, tap ), there = facing * reach > 0.0 ? cubeDepth( tap * ( reach / facing ), shadowBias, shadowCameraNear, shadowCameraFar ) - allow : dp;
			float blocker = textureCube( shadowMap, tap ).r;
			if ( blocker < there && length( offset ) <= size * ( there - blocker ) ) { sum += blocker; found += 1.0; }
		}
		if ( found == 0.0 ) return 1.0;
		radius = clamp( size * ( dp - sum / found ), texel, ${WIDEST * 2} );
	}
	float lit = 0.0;
	for ( int i = 0; i < ${TAPS}; i ++ ) {
		vec2 offset = softDisc( i, ${TAPS}, turn ) * radius;
		vec3 tap = way + side * offset.x + up * offset.y;
		float facing = dot( surface, tap ), there = facing * reach > 0.0 ? cubeDepth( tap * ( reach / facing ), shadowBias, shadowCameraNear, shadowCameraFar ) - allow : dp;
		lit += step( there, textureCube( shadowMap, tap ).r );
	}
	return mix( 1.0, lit / ${TAPS}.0, shadowIntensity );
}
#define getShadow softShadow
#define getPointShadow softPointShadow
#endif
`;

/** three.js's light loop works out each point light's light here. */
const POINT_INFO = "getPointLightInfo( pointLight, geometryPosition, directLight );";
const PROFILE_PARS = /* glsl */ `
#if NUM_POINT_LIGHTS > 0
uniform sampler2D shumbarkProfiles;
// Each point light's profile: its way down in the world and its place among the profiles (-1 for none), and its way across at 0°.
uniform vec4 shumbarkProfileDown[ NUM_POINT_LIGHTS ];
uniform vec3 shumbarkProfileZero[ NUM_POINT_LIGHTS ];
float shumbarkProfile( vec4 down, vec3 zero, vec3 away ) {
	float theta = acos( clamp( dot( away, down.xyz ), -1.0, 1.0 ) ), phi = atan( dot( away, cross( zero, down.xyz ) ), dot( away, zero ) + 1e-12 );
	vec2 at = vec2( theta / PI * ${PROFILE_THETA - 1}.0 + 0.5, down.w * ${PROFILE_PHI}.0 + ( phi < 0.0 ? phi + PI2 : phi ) / PI2 * ${PROFILE_PHI - 1}.0 + 0.5 );
	return texture2D( shumbarkProfiles, at / vec2( textureSize( shumbarkProfiles, 0 ) ) ).r;
}
#endif
`;
// Lighting works in the view's space; the way from the light to the point turns back into the world's.
const PROFILE_APPLY = /* glsl */ `
		if ( shumbarkProfileDown[ i ].w >= 0.0 ) directLight.color *= shumbarkProfile( shumbarkProfileDown[ i ], shumbarkProfileZero[ i ], normalize( ( vec4( geometryPosition - pointLight.position, 0.0 ) * viewMatrix ).xyz ) );`;

/** The profiles a render's point lights shine by, in the order three.js numbers its point lights. */
export interface ProfileUniforms {
  readonly shumbarkProfiles: IUniform<DataTexture>;
  readonly shumbarkProfileDown: IUniform<Vector4[]>;
  readonly shumbarkProfileZero: IUniform<Vector3[]>;
}

/** Gives a render's surface the soft shadows and, where the render has profiles, the profiles' light. */
export function patchSurface(material: MeshPhysicalMaterial, profiles?: ProfileUniforms): void {
  material.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace("#include <shadowmap_pars_fragment>", `#include <shadowmap_pars_fragment>\n${SOFT_SHADOWS}`);
    if (!profiles) return;
    Object.assign(shader.uniforms, profiles);
    shader.fragmentShader = shader.fragmentShader.replace("#include <lights_pars_begin>", `#include <lights_pars_begin>\n${PROFILE_PARS}`)
      .replace("#include <lights_fragment_begin>", ShaderChunk.lights_fragment_begin.replace(POINT_INFO, `${POINT_INFO}${PROFILE_APPLY}`));
  };
  material.customProgramCacheKey = () => (profiles ? "shumbark-soft-profiled" : "shumbark-soft");
}

/** three.js numbers its point lights with those that cast shadows first, each group in the scene's order. */
export const pointLightOrder = (lights: readonly PointLight[]): PointLight[] => [...lights.filter((light) => light.castShadow), ...lights.filter((light) => !light.castShadow)];

/**
 * A light's shadow.radius for its size: below 0, the penumbra in map units for each unit of depth (see above);
 * `size` is a point, spot or area light's radius in scene units, or for a direct light the tangent of half the
 * angle it spans. A light without size keeps its Sample Range.
 */
export function shadowSoftness(light: Light, size: number, sampleRange: number): number {
  if (!(size > 0)) return sampleRange;
  if (light instanceof DirectionalLight) {
    const camera = light.shadow.camera as OrthographicCamera;
    return -size * ((camera.far - camera.near) / Math.max(camera.right - camera.left, 1e-9));
  }
  if (!(light instanceof SpotLight || light instanceof PointLight)) return sampleRange;
  const camera = light.shadow.camera as PerspectiveCamera;
  // A perspective depth's inverse distance falls by (far - near) / (near × far) across it; a spot light's map spans 2 tan(half its view).
  const across = light instanceof SpotLight ? 2 * Math.tan(light.angle * light.shadow.focus) : 1;
  return -size * ((camera.far - camera.near) / (camera.near * camera.far)) / Math.max(across, 1e-9);
}
