# Real figures for lights, exposure and sizes

Starting points, close enough to look right. Scale lengths by the scene's units.

## Lamps

Give omni, spot and area lights `"units": "lumens"` and an `intensity`, or
candela for a spot's beam. `"directional"` lights take `"lux"`. A light in
candela or lumens falls off with the square of its distance in metres,
whatever its `decay`, so leave `decay` alone.

| Lamp | Lumens | Kelvin |
| --- | --- | --- |
| Candle | 12 | 1900 |
| 25 W incandescent, or a small lamp | 220 | 2700 |
| 40 W incandescent, or LED equivalent | 450 | 2700 |
| 60 W incandescent, or LED equivalent | 800 | 2700 |
| 75 W incandescent, or LED equivalent | 1100 | 2700 to 3000 |
| 100 W incandescent, or LED equivalent | 1600 | 2700 to 3000 |
| 50 W halogen spot | 900 | 3000 |
| Fluorescent tube, 1.2 m | 2800 | 4000 |
| Office LED panel, 60 by 60 cm | 3600 | 4000 |
| Studio LED panel | 5000 to 20000 | 5600 |

## Colour temperature

| Light | Kelvin |
| --- | --- |
| Candle flame | 1900 |
| Household tungsten | 2700 |
| Sunrise and sunset, direct | 2000 to 3000 |
| Golden hour | 3000 to 4000 |
| Moonlight | 4100 |
| Noon sun | 5500 |
| Overcast sky | 6500 to 7500 |
| Blue sky, open shade | 8000 to 10000 |

## How much light

| Place | Lux on a surface |
| --- | --- |
| Full moon | 0.25 |
| Street at night | 10 to 30 |
| Living room | 50 to 150 |
| Office | 300 to 500 |
| Shop | 750 |
| Dark overcast day | 1000 |
| Overcast day | 10000 |
| Direct sun | 100000 |

## Exposure

Set `physical_camera` true and `ev`, in stops at ISO 100. Daylight scenes want
tone mapping too: `"tone_mapping": "agx"`. For a scene of your own lights, work
it out rather than taking the table's: an omni of L lumens lights a surface d
metres away with about L / (12.6 d^2) lux, and a surface at E lux is well exposed
near EV log2(E / 2.5). One 800 lm lamp 2.4 m up gives about 11 lux, so EV 2,
where a real room has several lamps and light bouncing, so EV 5 or 6.

| Scene | EV |
| --- | --- |
| Bright sun on sand or snow | 16 |
| Sunny day | 15 |
| Light haze | 14 |
| Bright overcast | 13 |
| Overcast, or sunset | 12 |
| Open shade | 11 to 12 |
| Dusk | 9 to 10 |
| Bright interior | 8 to 9 |
| Home interior | 6 to 7 |
| Candlelit room | 4 to 5 |
| City street at night | 3 to 5 |

## Sun

A Daylight (`"node": "sun"`) takes `month`, `day`, `hour` (solar time) and
`latitude`. With `north` at 0, east is +X and north is +Y, so an afternoon sun in
the northern hemisphere comes from -X and -Y; `north` turns all that
anticlockwise about Z, seen from above. Or set `"position": "manual"` with
`azimuth` (clockwise from north) and `altitude`. Its place decides its colour
and strength, so a low sun is warm by itself and has no colour to set. Hazier
air is a higher `turbidity`: about 2 for a very clear day, 3 for a clear one, 6
for hazy. Its `sky` lights the scene and shows behind the objects in place of
the environment's background or sky.

## Glass and liquid

Index of refraction (`ior`): water 1.33, ordinary glass 1.5, plastic 1.5, sapphire
1.77, diamond 2.42.

## Sizes

| Thing | Centimetres |
| --- | --- |
| Ceiling, home | 240 to 270 high |
| Door | 200 to 210 high, 80 to 90 wide |
| Dining table | 75 high |
| Desk | 72 to 75 high |
| Kitchen counter | 90 high |
| Chair seat | 45 high |
| Sofa seat | 40 to 45 high, 85 to 95 deep |
| Bed | 50 to 60 high, single 90 wide, double 140 to 180 wide, 200 long |
| Stair step | 17 to 18 rise, 25 to 30 going |
| Standing person | 165 to 180 high |
| Car | 145 high, 180 wide, 450 long |
