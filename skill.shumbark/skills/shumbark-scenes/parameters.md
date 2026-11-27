# Shumbark Studio 3D: what a change set can name

Generated from Release 0.0.51. Lengths are in scene units, angles in degrees.
Keys are written as here. A parameter left out of `create` takes the default.

## Objects (`create` and `set`)

### node: "box" (Box), its base at the position

| key | type | default | values |
| --- | --- | --- | --- |
| length | length | 50 | 0 to 10000000 |
| width | length | 50 | 0 to 10000000 |
| height | length | 50 | -10000000 to 10000000 |
| length_segments | integer | 1 | 1 to 100 |
| width_segments | integer | 1 | 1 to 100 |
| height_segments | integer | 1 | 1 to 100 |

### node: "cone" (Cone), its base at the position

| key | type | default | values |
| --- | --- | --- | --- |
| radius1 | length | 25 | 0 to 10000000 |
| radius2 | length | 0 | 0 to 10000000 |
| height | length | 50 | -10000000 to 10000000 |
| height_segments | integer | 5 | 1 to 200 |
| cap_segments | integer | 1 | 1 to 100 |
| sides | integer | 24 | 3 to 200 |
| smooth | boolean | true | true, false |

### node: "sphere" (Sphere), centred on the position

| key | type | default | values |
| --- | --- | --- | --- |
| radius | length | 25 | 0 to 10000000 |
| segments | integer | 32 | 4 to 200 |
| smooth | boolean | true | true, false |

### node: "geosphere" (GeoSphere), centred on the position

| key | type | default | values |
| --- | --- | --- | --- |
| radius | length | 25 | 0 to 10000000 |
| segments | integer | 4 | 1 to 32 |
| smooth | boolean | true | true, false |

### node: "cylinder" (Cylinder), its base at the position

| key | type | default | values |
| --- | --- | --- | --- |
| radius | length | 25 | 0 to 10000000 |
| height | length | 50 | -10000000 to 10000000 |
| height_segments | integer | 5 | 1 to 200 |
| cap_segments | integer | 1 | 1 to 100 |
| sides | integer | 18 | 3 to 200 |
| smooth | boolean | true | true, false |

### node: "tube" (Tube), its base at the position

| key | type | default | values |
| --- | --- | --- | --- |
| radius1 | length | 25 | 0 to 10000000 |
| radius2 | length | 15 | 0 to 10000000 |
| height | length | 50 | -10000000 to 10000000 |
| height_segments | integer | 5 | 1 to 200 |
| cap_segments | integer | 1 | 1 to 100 |
| sides | integer | 18 | 3 to 200 |
| smooth | boolean | true | true, false |

### node: "torus" (Torus), centred on the position

| key | type | default | values |
| --- | --- | --- | --- |
| radius1 | length | 25 | 0 to 10000000 |
| radius2 | length | 10 | 0 to 10000000 |
| segments | integer | 24 | 3 to 200 |
| sides | integer | 12 | 3 to 200 |
| smooth | boolean | true | true, false |

### node: "pyramid" (Pyramid), its base at the position

| key | type | default | values |
| --- | --- | --- | --- |
| width | length | 50 | 0 to 10000000 |
| depth | length | 50 | 0 to 10000000 |
| height | length | 50 | -10000000 to 10000000 |

### node: "teapot" (Teapot), its base at the position

| key | type | default | values |
| --- | --- | --- | --- |
| radius | length | 25 | 0 to 10000000 |
| segments | integer | 4 | 1 to 32 |
| smooth | boolean | true | true, false |

### node: "plane" (Plane), centred on the position

| key | type | default | values |
| --- | --- | --- | --- |
| length | length | 50 | 0 to 10000000 |
| width | length | 50 | 0 to 10000000 |
| length_segments | integer | 4 | 1 to 200 |
| width_segments | integer | 4 | 1 to 200 |

### node: "rectangle" (Rectangle)

| key | type | default | values |
| --- | --- | --- | --- |
| length | length | 50 | 0 to 10000000 |
| width | length | 50 | 0 to 10000000 |
| corner_radius | length | 0 | 0 to 10000000 |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "circle" (Circle)

| key | type | default | values |
| --- | --- | --- | --- |
| radius | length | 25 | 0 to 10000000 |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "ellipse" (Ellipse)

| key | type | default | values |
| --- | --- | --- | --- |
| length | length | 50 | 0 to 10000000 |
| width | length | 30 | 0 to 10000000 |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "arc" (Arc)

| key | type | default | values |
| --- | --- | --- | --- |
| radius | length | 25 | 0 to 10000000 |
| from | angle | 0 | -36000 to 36000 |
| to | angle | 90 | -36000 to 36000 |
| pie | boolean | false | true, false |
| reverse | boolean | false | true, false |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "donut" (Donut)

| key | type | default | values |
| --- | --- | --- | --- |
| radius1 | length | 25 | 0 to 10000000 |
| radius2 | length | 15 | 0 to 10000000 |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "ngon" (NGon)

| key | type | default | values |
| --- | --- | --- | --- |
| radius | length | 25 | 0 to 10000000 |
| fit | choice | inscribed | inscribed, circumscribed |
| sides | integer | 6 | 3 to 100 |
| corner_radius | length | 0 | 0 to 10000000 |
| circular | boolean | false | true, false |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "star" (Star)

| key | type | default | values |
| --- | --- | --- | --- |
| radius1 | length | 25 | 0 to 10000000 |
| radius2 | length | 12 | 0 to 10000000 |
| points | integer | 6 | 3 to 100 |
| distortion | angle | 0 | -36000 to 36000 |
| fillet1 | length | 0 | 0 to 10000000 |
| fillet2 | length | 0 | 0 to 10000000 |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "text" (Text)

| key | type | default | values |
| --- | --- | --- | --- |
| text | string | Shumbark | text, up to 1000 characters |
| size | length | 100 | 0.001 to 10000000 |
| kerning | length | 0 | -10000000 to 10000000 |
| leading | length | 0 | -10000000 to 10000000 |
| align | choice | center | left, center, right |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "helix" (Helix)

| key | type | default | values |
| --- | --- | --- | --- |
| radius1 | length | 25 | 0 to 10000000 |
| radius2 | length | 25 | 0 to 10000000 |
| height | length | 50 | -10000000 to 10000000 |
| turns | number | 1 | 0 to 1000 |
| bias | number | 0 | -1 to 1 |
| direction | choice | ccw | cw, ccw |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "spline"; give `points`, and `closed` and `smooth` if wanted

| key | type | default | values |
| --- | --- | --- | --- |
| renderable | boolean | false | true, false |
| thickness | length | 1 | 0 to 10000000 |
| sides | integer | 12 | 3 to 100 |
| angle | angle | 0 | -36000 to 36000 |
| steps | integer | 6 | 0 to 100 |
| optimize | boolean | true | true, false |
| adaptive | boolean | false | true, false |

### node: "omni"

| key | type | default | values |
| --- | --- | --- | --- |
| on | boolean | true | true, false |
| color | color | #ffffff | #rrggbb |
| kelvin | number | 6500 | 1667 to 25000 |
| units | choice | multiplier | multiplier, candela, lumens |
| intensity | number | 1000 | 0 to 10000000 |
| multiplier | number | 1 | 0 to 100 |
| shadows | boolean | false | true, false |
| decay | choice | none | none, inverse, inverse_square |
| decay_start | length | 40 | 0.001 to 10000000 |
| shadow_map_size | integer | 2048 | 128 to 8192 |
| sample_range | number | 4 | 0 to 50 |
| light_radius | length | 0 | 0 to 10000000 |

### node: "spot"; `aim` makes it look at a point

| key | type | default | values |
| --- | --- | --- | --- |
| on | boolean | true | true, false |
| color | color | #ffffff | #rrggbb |
| kelvin | number | 6500 | 1667 to 25000 |
| units | choice | multiplier | multiplier, candela, lumens |
| intensity | number | 1000 | 0 to 10000000 |
| multiplier | number | 1 | 0 to 100 |
| shadows | boolean | false | true, false |
| hotspot | number | 43 | 0.5 to 179 |
| falloff | number | 45 | 1 to 179.5 |
| decay | choice | none | none, inverse, inverse_square |
| decay_start | length | 40 | 0.001 to 10000000 |
| shadow_map_size | integer | 2048 | 128 to 8192 |
| sample_range | number | 4 | 0 to 50 |
| light_radius | length | 0 | 0 to 10000000 |

### node: "directional"; `aim` makes it look at a point

| key | type | default | values |
| --- | --- | --- | --- |
| on | boolean | true | true, false |
| color | color | #ffffff | #rrggbb |
| kelvin | number | 6500 | 1667 to 25000 |
| units | choice | multiplier | multiplier, lux |
| intensity | number | 1000 | 0 to 10000000 |
| multiplier | number | 1 | 0 to 100 |
| shadows | boolean | false | true, false |
| shadow_map_size | integer | 2048 | 128 to 8192 |
| sample_range | number | 4 | 0 to 50 |
| spread | number | 0 | 0 to 20 |

### node: "area"; `aim` makes it look at a point

| key | type | default | values |
| --- | --- | --- | --- |
| on | boolean | true | true, false |
| color | color | #ffffff | #rrggbb |
| kelvin | number | 6500 | 1667 to 25000 |
| units | choice | multiplier | multiplier, candela, lumens |
| intensity | number | 1000 | 0 to 10000000 |
| multiplier | number | 1 | 0 to 100 |
| shadows | boolean | false | true, false |
| width | length | 40 | 0.001 to 10000000 |
| length | length | 40 | 0.001 to 10000000 |
| decay_start | length | 100 | 0.001 to 10000000 |
| visible | boolean | true | true, false |
| shadow_map_size | integer | 2048 | 128 to 8192 |
| sample_range | number | 4 | 0 to 50 |

### node: "sun"

| key | type | default | values |
| --- | --- | --- | --- |
| on | boolean | true | true, false |
| multiplier | number | 1 | 0 to 100 |
| shadows | boolean | true | true, false |
| position | choice | date_time | date_time, manual |
| month | integer | 6 | 1 to 12 |
| day | integer | 21 | 1 to 31 |
| hour | number | 12 | 0 to 24 |
| latitude | number | 45 | -90 to 90 |
| north | angle | 0 | -36000 to 36000 |
| azimuth | number | 180 | 0 to 360 |
| altitude | number | 45 | -10 to 90 |
| turbidity | number | 3 | 1.7 to 10 |
| sky | boolean | true | true, false |
| sky_multiplier | number | 1 | 0 to 100 |
| shadow_map_size | integer | 2048 | 128 to 8192 |
| sample_range | number | 4 | 0 to 50 |

### node: "camera"; `aim` makes it look at a point

| key | type | default | values |
| --- | --- | --- | --- |
| fov | number | 45 | 1 to 175 |
| target_distance | length | 160 | 0.001 to 10000000 |

### node: "dummy"

| key | type | default | values |
| --- | --- | --- | --- |
| size | length | 20 | 0.001 to 10000000 |

## Modifiers (`modifier.add` and `modifier.set`)

### kind: "bend" (Bend)

| key | type | default | values |
| --- | --- | --- | --- |
| angle | angle | 0 | -36000 to 36000 |
| direction | angle | 0 | -36000 to 36000 |
| axis | choice | z | x, y, z |
| limit | boolean | false | true, false |
| upper | length | 0 | 0 to 10000000 |
| lower | length | 0 | -10000000 to 10000000 |

### kind: "taper" (Taper)

| key | type | default | values |
| --- | --- | --- | --- |
| amount | number | 0 | -10 to 10 |
| curve | number | 0 | -10 to 10 |
| axis | choice | z | x, y, z |
| symmetry | boolean | false | true, false |
| limit | boolean | false | true, false |
| upper | length | 0 | 0 to 10000000 |
| lower | length | 0 | -10000000 to 10000000 |

### kind: "twist" (Twist)

| key | type | default | values |
| --- | --- | --- | --- |
| angle | angle | 0 | -36000 to 36000 |
| bias | number | 0 | -100 to 100 |
| axis | choice | z | x, y, z |
| limit | boolean | false | true, false |
| upper | length | 0 | 0 to 10000000 |
| lower | length | 0 | -10000000 to 10000000 |

### kind: "noise" (Noise)

| key | type | default | values |
| --- | --- | --- | --- |
| seed | integer | 0 | 0 to 99999 |
| scale | length | 100 | 0 to 10000000 |
| fractal | boolean | false | true, false |
| roughness | number | 0 | 0 to 1 |
| iterations | integer | 6 | 1 to 10 |
| strength_x | length | 0 | -10000000 to 10000000 |
| strength_y | length | 0 | -10000000 to 10000000 |
| strength_z | length | 0 | -10000000 to 10000000 |

### kind: "skew" (Skew)

| key | type | default | values |
| --- | --- | --- | --- |
| amount | length | 0 | -10000000 to 10000000 |
| direction | angle | 0 | -36000 to 36000 |
| axis | choice | z | x, y, z |
| limit | boolean | false | true, false |
| upper | length | 0 | 0 to 10000000 |
| lower | length | 0 | -10000000 to 10000000 |

### kind: "stretch" (Stretch)

| key | type | default | values |
| --- | --- | --- | --- |
| stretch | number | 0 | -10 to 10 |
| amplify | number | 0 | -10 to 10 |
| axis | choice | z | x, y, z |
| limit | boolean | false | true, false |
| upper | length | 0 | 0 to 10000000 |
| lower | length | 0 | -10000000 to 10000000 |

### kind: "spherify" (Spherify)

| key | type | default | values |
| --- | --- | --- | --- |
| percent | number | 100 | 0 to 100 |

### kind: "ffd2" (FFD 2x2x2)

| key | type | default | values |
| --- | --- | --- | --- |

### kind: "ffd3" (FFD 3x3x3)

| key | type | default | values |
| --- | --- | --- | --- |

### kind: "ffd4" (FFD 4x4x4)

| key | type | default | values |
| --- | --- | --- | --- |

### kind: "displace" (Displace)

| key | type | default | values |
| --- | --- | --- | --- |
| strength | length | 0 | -10000000 to 10000000 |
| decay | number | 0 | 0 to 10 |
| luminance_center | boolean | false | true, false |
| center | number | 0.5 | 0 to 1 |
| mapping | choice | planar | planar, cylindrical, spherical, shrink_wrap |
| axis | choice | z | x, y, z |

### kind: "meshsmooth" (MeshSmooth)

| key | type | default | values |
| --- | --- | --- | --- |
| iterations | integer | 1 | 0 to 4 |
| smooth | boolean | true | true, false |

### kind: "uvwmap" (UVW Map)

| key | type | default | values |
| --- | --- | --- | --- |
| mapping | choice | planar | planar, cylindrical, spherical, box |
| cap | boolean | true | true, false |
| axis | choice | z | x, y, z |
| u_tile | number | 1 | 0.001 to 10000 |
| v_tile | number | 1 | 0.001 to 10000 |

### kind: "material" (Material)

| key | type | default | values |
| --- | --- | --- | --- |
| material_id | integer | 1 | 1 to 65535 |

### kind: "extrude" (Extrude); on shapes and splines only

| key | type | default | values |
| --- | --- | --- | --- |
| amount | length | 0 | -10000000 to 10000000 |
| segments | integer | 1 | 1 to 1000 |
| cap_start | boolean | true | true, false |
| cap_end | boolean | true | true, false |
| smooth | boolean | true | true, false |

### kind: "lathe" (Lathe); on shapes and splines only

| key | type | default | values |
| --- | --- | --- | --- |
| degrees | angle | 360 | -360 to 360 |
| weld_core | boolean | false | true, false |
| flip | boolean | false | true, false |
| segments | integer | 16 | 3 to 1000 |
| cap_start | boolean | true | true, false |
| cap_end | boolean | true | true, false |
| direction | choice | y | x, y, z |
| align | choice | center | min, center, max |
| smooth | boolean | true | true, false |

### kind: "bevel" (Bevel); on shapes and splines only

| key | type | default | values |
| --- | --- | --- | --- |
| start_outline | length | 0 | -10000000 to 10000000 |
| height1 | length | 0 | -10000000 to 10000000 |
| outline1 | length | 0 | -10000000 to 10000000 |
| level2 | boolean | false | true, false |
| height2 | length | 0 | -10000000 to 10000000 |
| outline2 | length | 0 | -10000000 to 10000000 |
| level3 | boolean | false | true, false |
| height3 | length | 0 | -10000000 to 10000000 |
| outline3 | length | 0 | -10000000 to 10000000 |
| segments | integer | 1 | 1 to 100 |
| smooth_across | boolean | false | true, false |
| cap_start | boolean | true | true, false |
| cap_end | boolean | true | true, false |

## Materials (`material.new` and `material.set`)

Presets, with what each sets; the rest stay at the defaults below. Parameters given with a preset go over it.

- Clear Glass: diffuse #f2f2f2, specular_level 100, glossiness 100, refraction 100, ior 1.52
- Frosted Glass: diffuse #f2f2f2, specular_level 100, glossiness 62, refraction 100, ior 1.52
- Water: diffuse #f2f2f2, specular_level 100, glossiness 100, refraction 100, ior 1.33, absorption_color #9fd6e0, absorption_depth 200
- Diamond: diffuse #f8f8f8, specular_level 100, glossiness 100, refraction 100, ior 2.33
- Chrome: diffuse #c4c5c5, specular_level 100, glossiness 96, metalness 100, reflection 100
- Mirror: diffuse #fcfaf5, specular_level 100, glossiness 100, metalness 100, reflection 100
- Gold: diffuse #ffe29d, specular_level 100, glossiness 86, metalness 100, reflection 100
- Copper: diffuse #fad1c2, specular_level 100, glossiness 80, metalness 100, reflection 100
- Brushed Aluminium: diffuse #f5f6f7, specular_level 100, metalness 100; maps on glossiness
- Car Paint: diffuse #8a1018, specular_level 100, glossiness 55, metalness 40, coat 100, coat_glossiness 98
- Glossy Plastic: diffuse #c42222, specular_level 50, glossiness 86
- Matte Plastic: diffuse #2f5fb3, specular_level 30, glossiness 30
- Rubber: diffuse #202020, specular_level 25, glossiness 20
- Wall Paint: diffuse #e8e4dc, specular_level 20, glossiness 15
- Glazed Ceramic: diffuse #f0ede6, specular_level 50, glossiness 55, coat 100, coat_glossiness 97
- Polished Marble: diffuse #ffffff, specular_level 60, glossiness 70, coat 100, coat_glossiness 95; maps on diffuse
- Varnished Wood: diffuse #ffffff, specular_level 40, glossiness 40, coat 80, coat_glossiness 90, bump_amount 4; maps on diffuse, bump
- Concrete: diffuse #ffffff, specular_level 20, glossiness 10, bump_amount 10; maps on diffuse, bump
- Brick: diffuse #ffffff, specular_level 20, glossiness 15, bump_amount 20; maps on diffuse, bump
- Velvet: diffuse #5a0f2e, specular_level 0, glossiness 0, sheen 100, sheen_color #e889b8, sheen_glossiness 40

| key | type | default | values |
| --- | --- | --- | --- |
| diffuse | color | #969696 | #rrggbb |
| specular_level | number | 30 | 0 to 100 |
| glossiness | number | 30 | 0 to 100 |
| self_illumination | number | 0 | 0 to 100 |
| opacity | number | 100 | 0 to 100 |
| metalness | number | 0 | 0 to 100 |
| reflection | number | 0 | 0 to 100 |
| refraction | number | 0 | 0 to 100 |
| ior | number | 1.5 | 1 to 2.33 |
| absorption_color | color | #ffffff | #rrggbb |
| absorption_depth | number | 0 | 0 to 1000000 |
| coat | number | 0 | 0 to 100 |
| coat_glossiness | number | 90 | 0 to 100 |
| sheen | number | 0 | 0 to 100 |
| sheen_color | color | #ffffff | #rrggbb |
| sheen_glossiness | number | 50 | 0 to 100 |
| diffuse_amount | number | 100 | 0 to 100 |
| glossiness_amount | number | 100 | 0 to 100 |
| metalness_amount | number | 100 | 0 to 100 |
| self_illumination_amount | number | 100 | 0 to 100 |
| opacity_amount | number | 100 | 0 to 100 |
| bump_amount | number | 30 | 0 to 100 |
| normal_amount | number | 100 | 0 to 100 |
| normal_flip_green | boolean | false | true, false |

## Render Setup (`render`, under `settings`)

| key | type | default | values |
| --- | --- | --- | --- |
| width, height | integer | 640, 480 | 16 to 4096 |
| shadows | boolean | true | true, false |
| antialias | boolean | true | true, false |
| transparent | boolean | false | true, false |
| tone_mapping | choice | none | none, neutral, agx, filmic |
| exposure | number (stops) | 0 | -10 to 10 |
| physical_camera | boolean | false | true, false |
| ev | number | 15 | -6 to 24 |
| ambient_occlusion | boolean | true | true, false |
| ao_radius | length, or null to let the render choose |  | 0.001 to 10000000 |
| ao_strength | number (per cent) | 100 | 0 to 100 |
| shadow_quality | number | 1 | 0.5, 1, 2, 4 |
| renderer | choice | scanline | scanline, path_tracer |
| samples | integer | 1024 | 1 to 65536 |
| time_limit | number (seconds, 0 for none) | 0 | 0 to 86400 |
| bounces | integer | 8 | 1 to 32 |
| noise_threshold | number | 0.02 | 0 to 1 |
| glare | number (per cent) | 0 | 0 to 100 |
| denoise | boolean | true | true, false |
| depth_of_field | boolean | false | true, false |
| f_stop | number | 2.8 | 0.5 to 64 |
| time_output | choice | single | single, segment, range |
| range_start, range_end | integer (frames) | 0, 100 | the range must not end before it starts |
| every_nth | integer | 1 | 1 to 1000 |

## Environment (`environment`)

| key | type | default | values |
| --- | --- | --- | --- |
| background, ambient | color | #000000 | #rrggbb |
| sky.zenith, sky.horizon, sky.ground | color | #3a6db4, #c6d4e2, #6e665c | #rrggbb |
| sky.light | number (per cent) | 100 | 0 to 1000 |
| fog.type | choice | linear | linear, exponential |
| fog.color | color | #b8bcc2 | #rrggbb |
| fog.near, fog.far | length | 100, 1000 | 0 to 10000000; far beyond near |

`sky` or `fog` set to null takes it away. What is left out stays as it is.
