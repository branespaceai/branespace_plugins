// @vitest-environment node
import { DirectionalLight, HemisphereLight, PointLight } from "three";
import { describe, expect, it } from "vitest";
import { LIGHT_PARAMS } from "../../src/document/lights";
import type { LightNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { defaults, type ParamValues } from "../../src/geometry/objects/params";
import { clearSky, kelvinColor, skyPicture, SUN_SPREAD, sunDirection, sunLight } from "../../src/render/daylight";
import { environmentPicture, SceneLights, threeLight } from "../../src/render/lighting";
import { traceScene } from "../../src/render/traceScene";
import { homeView } from "../../src/viewports/views";

const round = (values: readonly number[], places = 3) => values.map((value) => Math.round(value * 10 ** places) / 10 ** places + 0);
const params = (values: ParamValues = {}): ParamValues => ({ ...defaults(LIGHT_PARAMS.sun), ...values });
const daylight = (values: Record<string, unknown> = {}) =>
  nodeFromJson({ id: "l1", kind: "daylight", name: "Daylight001", params: values, transform: { position: [0, 0, 100] } }) as LightNode;

describe("the sun", () => {
  it("stands where a latitude, a day and a solar time put it, or where azimuth and altitude say, north turned by North Direction", () => {
    // Noon at 45 degrees north on 21 June: due south, 90 - 45 + 23.44 degrees up.
    const noon = sunDirection(params());
    expect([round(noon), round([(Math.asin(noon[2]) * 180) / Math.PI], 1)]).toEqual([[0, -0.367, 0.93], [68.4]]);
    // The morning sun rises in the east (+X), and in June north of it.
    const morning = sunDirection(params({ hour: 6 }));
    expect([morning[0] > 0.9, morning[1] > 0, morning[2] > 0]).toEqual([true, true, true]);
    expect(round(sunDirection(params({ position: "manual", azimuth: 90, altitude: 30 })))).toEqual([0.866, 0, 0.5]);
    // North Direction turns the compass: with north along -X, the noon sun stands towards +X.
    expect(round(sunDirection(params({ north: 90 })))).toEqual([0.367, 0, 0.93]);
  });

  it("lights in lux through the air, redder and weaker low down, and not at all below the horizon", () => {
    const noon = sunLight(params()), low = sunLight(params({ position: "manual", altitude: 5 }));
    expect([Math.round(noon.lux / 100) * 100, round(noon.color, 2)]).toEqual([93600, [1.11, 0.99, 0.78]]);
    expect([low.lux < noon.lux / 10, low.color[0] > low.color[2] * 10]).toEqual([true, true]);
    expect(sunLight(params({ hour: 22 })).lux).toBe(0);
    // A hazier sky lets less through.
    expect(sunLight(params({ turbidity: 8 })).lux).toBeLessThan(noon.lux);
  });

  it("is a direct light of that many lux from its way, whatever its icon's rotation", () => {
    const light = threeLight(daylight({ multiplier: 2 })) as DirectionalLight;
    const way = light.position.clone().sub(light.target.position).normalize();
    expect([light instanceof DirectionalLight, Math.round(light.intensity / 1000), round(way.toArray())]).toEqual([true, 187, [0, -0.367, 0.93]]);
    expect(threeLight(daylight({ on: false }))).toBeUndefined();
  });
});

describe("the sky", () => {
  it("is blue overhead in candela per square metre, grey ground below the horizon, and fades out after sunset", () => {
    const sky = clearSky(sunDirection(params()), 3);
    const [r, g, b] = sky(0, 0, 1);
    expect([b > g && g > r, Math.round((0.2126 * r + 0.7152 * g + 0.0722 * b) / 1000)]).toEqual([true, 13]);
    const ground = sky(0, 1, -0.5);
    expect([ground[0] === ground[1] && ground[1] === ground[2], ground[0] > 0]).toEqual([true, true]);
    const dusk = clearSky(sunDirection(params({ position: "manual", altitude: -3 })), 3)(0, 0, 1);
    const night = clearSky(sunDirection(params({ position: "manual", altitude: -8 })), 3)(0, 0, 1);
    expect([dusk[2] > 0 && dusk[2] < b, night]).toEqual([true, [0, 0, 0]]);
  });

  it("makes a picture round the scene, times its Sky Multiplier", () => {
    const picture = skyPicture(params({ sky_multiplier: 2 }), 32), single = skyPicture(params(), 32);
    expect([picture.width, picture.height, picture.data.length, round([picture.data[100]! / single.data[100]!])]).toEqual([32, 16, 32 * 16 * 3, [2]]);
  });
});

describe("colour temperature", () => {
  it("leaves 6500 K white and tints lower warm and higher blue, keeping the brightness", () => {
    const luminance = ([r, g, b]: readonly number[]) => 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
    expect(round(kelvinColor(6500))).toEqual([1, 1, 1]);
    const warm = kelvinColor(3200), cool = kelvinColor(10000);
    expect([warm[0] > warm[2], cool[2] > cool[0], round([luminance(warm), luminance(cool)])]).toEqual([true, true, [1, 1]]);
    const omni = (kelvin: number) => (threeLight(nodeFromJson({ id: "l2", kind: "omni_light", name: "Omni001", params: { kelvin } }) as LightNode) as PointLight).color;
    expect([omni(6500).getHex(), omni(3200).r > omni(3200).b]).toEqual([0xffffff, true]);
  });
});

describe("what lights the scene round it", () => {
  const scene = (nodes: LightNode[], render: Partial<Scene["render"]> = {}): Scene => ({ ...newScene(), nodes, render: { ...newScene().render, ...render } });

  it("is a Daylight's sky while it is on with Sky on, and none otherwise", () => {
    expect(environmentPicture(scene([daylight()]))).toMatchObject({ turn: 0, strength: 1 });
    expect([environmentPicture(scene([daylight({ sky: false })])), environmentPicture(scene([daylight({ on: false })]))]).toEqual([undefined, undefined]);
    // The Path Tracer gets the picture with its tables, and the sun's half-degree disc.
    const traced = traceScene(scene([daylight()]), homeView("perspective", newScene().grid), 4 / 3, { width: 64, height: 48, transparent: false, depthOfField: false, fStop: 2.8 });
    expect([traced.environment?.tables.rows.at(-1), round([traced.lights[7]!], 5)]).toEqual([1, round([(SUN_SPREAD * Math.PI) / 360], 5)]);
  });

  it("lights the viewports as a camera exposes, and by a hemisphere of the sky's light", () => {
    const lights = new SceneLights();
    lights.sync(scene([daylight()], { physicalCamera: true, ev: 15 }));
    const sun = lights.root.children.find((child) => child instanceof DirectionalLight) as DirectionalLight;
    expect([Math.round(sun.intensity * 1.2 * 2 ** 15 / 1000), lights.root.children.some((child) => child instanceof HemisphereLight)]).toEqual([94, true]);
    // A classic camera leaves the light as it is; a new exposure rebuilds the lights.
    expect(lights.sync(scene([daylight()]))).toBe(true);
    expect(Math.round((lights.root.children.find((child) => child instanceof DirectionalLight) as DirectionalLight).intensity / 1000)).toBe(94);
    lights.dispose();
  });
});
