// The host's appearance, applied the way the canonical UIKit applyTheme does:
// root class, data attributes and the --br-roundness variable. No storage.
export interface Appearance {
  skin: "lunar" | "pearl" | "eclipse";
  density: "compact" | "comfortable";
  motion: "system" | "reduced";
  glass: boolean;
  roundness: number;
}
export function validateAppearance(value: unknown): Appearance {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new TypeError("Invalid appearance.");
  const item = value as Record<string, unknown>;
  if (Object.keys(item).sort().join() !== "density,glass,motion,roundness,schema_version,skin" || item.schema_version !== 1 ||
      typeof item.skin !== "string" || !["lunar", "pearl", "eclipse"].includes(item.skin) ||
      typeof item.density !== "string" || !["compact", "comfortable"].includes(item.density) ||
      typeof item.motion !== "string" || !["system", "reduced"].includes(item.motion) || typeof item.glass !== "boolean" ||
      typeof item.roundness !== "number" || !Number.isFinite(item.roundness) || item.roundness < 20 || item.roundness > 140) {
    throw new TypeError("Invalid appearance.");
  }
  return { skin: item.skin as Appearance["skin"], density: item.density as Appearance["density"],
    motion: item.motion as Appearance["motion"], glass: item.glass, roundness: item.roundness };
}
export function applyAppearance(target: HTMLElement, value: Appearance): void {
  target.classList.add("br-uikit");
  target.dataset.skin = value.skin;
  target.dataset.density = value.density;
  target.dataset.motion = value.motion;
  target.dataset.glass = String(value.glass);
  target.style.setProperty("--br-roundness", String(Math.min(140, Math.max(20, value.roundness)) / 100));
}
export function applyDefaultAppearance(): void {
  const dark = window.matchMedia?.("(prefers-color-scheme: dark)").matches;
  applyAppearance(document.documentElement, { skin: dark ? "lunar" : "pearl", density: "compact", motion: "system", glass: true, roundness: 100 });
}
