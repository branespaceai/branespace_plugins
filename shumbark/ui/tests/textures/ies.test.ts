/** Light profiles: IES files read into grids, with their peak candela and lumens, the format's symmetries, and what this release refuses. */
import { describe, expect, it } from "vitest";
import { parseIes, PROFILE_PHI, PROFILE_THETA, ProfileError, profileGrid, readProfile, type ProfileGrid } from "../../src/textures/ies";

/** An IES file of type C photometry; `head` is the line of lamps, lumens, multiplier, angle counts and type. */
const ies = (head: string, thetas: readonly number[], phis: readonly number[], candela: readonly number[], options: { tilt?: string; ballast?: string } = {}) =>
  ["IESNA:LM-63-2002", "[TEST] made for a test", "[MANUFAC] nobody", options.tilt ?? "TILT=NONE", head, options.ballast ?? "1 1 100",
    thetas.join(" "), phis.join(" "), candela.join(" "), ""].join("\r\n");
/** The grid's value nearest a vertical and a horizontal angle. */
const at = (grid: ProfileGrid, theta: number, phi: number) =>
  grid.values[Math.round((phi / 360) * (PROFILE_PHI - 1)) * PROFILE_THETA + Math.round((theta / 180) * (PROFILE_THETA - 1))]!;
const near = (value: number, expected: number, share = 1e-3) => Math.abs(value - expected) <= Math.abs(expected) * share;

describe("IES light profiles", () => {
  it("read light the same all round as 4π lumens a candela, the peak in candela scaled by the multiplier and the ballast factor", () => {
    const grid = parseIes(ies("1 1000 2 3 1 1 2 0 0 0", [0, 90, 180], [0], [100, 100, 100], { ballast: "0.5 1 100" }));
    expect([grid.values.length, grid.peak, near(grid.flux, 4 * Math.PI), Math.min(...grid.values), Math.max(...grid.values)])
      .toEqual([PROFILE_THETA * PROFILE_PHI, 100, true, 1, 1]);
  });

  it("give no light where the file's angles end, and a downlight falling as the cosine π lumens a candela", () => {
    const thetas = Array.from({ length: 19 }, (_, k) => k * 5);
    const grid = parseIes(ies(`1 -1 1 ${thetas.length} 1 1 2 0 0 0`, thetas, [0], thetas.map((theta) => 500 * Math.cos((theta * Math.PI) / 180))));
    expect([at(grid, 0, 0), at(grid, 120, 0), near(at(grid, 60, 200), 0.5, 0.02), near(grid.flux, Math.PI, 0.01), grid.peak]).toEqual([1, 0, true, true, 500]);
  });

  it("mirror the horizontal angles the file gives as the format's symmetries say, and close a full round short of 360", () => {
    // Each horizontal angle's light, the same at every vertical angle.
    const profile = (phis: readonly number[]) => parseIes(ies(`1 -1 1 2 ${phis.length} 1 2 0 0 0`, [0, 180], phis, phis.flatMap((_, k) => [10 + k * 10, 10 + k * 10])));
    const quarter = profile([0, 45, 90]), half = profile([0, 90, 180]), across = profile([90, 180, 270]), round = profile([0, 90, 180, 270]);
    expect([at(quarter, 90, 225), at(quarter, 90, 45), at(quarter, 90, 135)]).toEqual([at(quarter, 90, 45), Math.fround(2 / 3), Math.fround(2 / 3)]);
    expect([at(half, 90, 270), at(half, 90, 90)]).toEqual([at(half, 90, 90), Math.fround(2 / 3)]);
    // Mirrored across the 90-270 plane: 0 as 180, 30 as 150.
    expect([at(across, 90, 0), at(across, 90, 30) === at(across, 90, 150)]).toEqual([Math.fround(2 / 3), true]);
    // From 270 back round to 360, which is 0 again: half-way at 315.
    expect([at(round, 90, 315), at(round, 90, 360)]).toEqual([(40 + 10) / 2 / 40, 10 / 40]);
  });

  it("leave a lamp's tilt out, reading the rest as without it", () => {
    const head = "1 1000 1 3 1 1 2 0 0 0", thetas = [0, 90, 180], candela = [100, 50, 0];
    const tilted = parseIes(ies(head, thetas, [0], candela, { tilt: "TILT=INCLUDE\r\n1\r\n3\r\n0 45 90\r\n1 0.9 0.8" }));
    expect([...tilted.values]).toEqual([...parseIes(ies(head, thetas, [0], candela)).values]);
  });

  it("refuse what is not a type C profile this release reads", () => {
    const refusal = (text: string) => { try { parseIes(text); return "read"; } catch (error) { return error instanceof ProfileError ? error.message : "other"; } };
    expect(refusal("IESNA:LM-63-2002\r\n1 2 3")).toMatch(/no TILT line/);
    expect(refusal(ies("1 1000 1 2 1 2 2 0 0 0", [0, 180], [0], [1, 1]))).toMatch(/type C photometry.*type B/);
    expect(refusal(ies("1 1000 1 3 1 1 2 0 0 0", [0, 90, 180], [0], [1, 1]))).toMatch(/ends before/);
    expect(refusal(ies("1 1000 1 2 1 1 2 0 0 0", [0, 180], [0], [1, -1]))).toMatch(/below none/);
    expect(refusal(ies("1 1000 1 2 1 1 2 0 0 0", [90, 0], [0], [1, 1]))).toMatch(/do not rise/);
  });

  it("are chosen as files named for people and digested, read once, and shine as none when missing or unreadable", async () => {
    const text = ies("1 1000 1 2 1 1 2 0 0 0", [0, 180], [0], [80, 80]);
    const profile = await readProfile("C:\\lamps\\Down light.ies", new Blob([text]));
    expect([profile.name, /^[0-9a-f]{64}$/.test(profile.sha256), profile.bytes?.length]).toEqual(["Down light.ies", true, text.length]);
    expect([profileGrid(profile) === profileGrid(profile), profileGrid(profile)?.peak]).toEqual([true, 80]);
    expect(profileGrid({ name: profile.name, sha256: profile.sha256 })).toBeUndefined();
    expect(profileGrid({ name: "bad.ies", sha256: "0".repeat(64), bytes: new TextEncoder().encode("not a profile") })).toBeUndefined();
    await expect(readProfile("bad.ies", new Blob(["TILT=NONE\n1 2"]))).rejects.toThrow(ProfileError);
  });
});
