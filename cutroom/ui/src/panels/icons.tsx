import { For } from "solid-js";

/** Editor-specific glyphs the UIKit catalog lacks: transport, track state and clip kinds. Same 24-unit stroke grammar. */
const paths = {
  "skip-start": ["M6 5v14", "M19 6 9 12l10 6V6Z"],
  "step-back": ["M8 5v14", "m17 7-6 5 6 5V7Z"],
  "step-forward": ["M16 5v14", "m7 7 6 5-6 5V7Z"],
  "skip-end": ["M18 5v14", "m5 6 10 6-10 6V6Z"],
  pause: ["M8 5v14M16 5v14"],
  magnet: ["M6 3v8a6 6 0 0 0 12 0V3", "M6 3h4v8H6zM14 3h4v8h-4z"],
  volume: ["M4 10v4h4l5 4V6L8 10H4Z", "M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11"],
  "volume-off": ["M4 10v4h4l5 4V6L8 10H4Z", "m16 9 5 6m0-6-5 6"],
  "eye-off": ["M3 3l18 18", "M10 10a3 3 0 0 0 4 4", "M6.5 6.7C4 8.3 2 12 2 12s4 7 10 7c1.4 0 2.7-.3 3.9-.8M9.5 5.3C10.3 5.1 11.1 5 12 5c6 0 10 7 10 7s-.9 1.6-2.5 3.3"],
  unlock: ["M5 10h14v11H5zM8 10V7a4 4 0 0 1 7.5-2"],
  fx: ["M5 18V6h6M5 12h5", "m13 10 6 8m0-8-6 8"],
  film: ["M4 4h16v16H4z", "M4 8h3M4 12h3M4 16h3M17 8h3M17 12h3M17 16h3M7 4v16M17 4v16"],
  music: ["M9 18V6l10-2v12", "M6 18a3 3 0 1 0 6 0 3 3 0 0 0-6 0ZM16 16a3 3 0 1 0 6 0 3 3 0 0 0-6 0Z"],
  text: ["M5 5h14M12 5v14M9 19h6"],
  undo: ["M9 14 4 9l5-5", "M4 9h10a6 6 0 0 1 0 12h-3"],
  redo: ["m15 14 5-5-5-5", "M20 9H10a6 6 0 0 0 0 12h3"],
  scissors: ["M6 4a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5ZM6 15a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Z", "M8 7.5 20 17M8 16.5 20 7"],
  transition: ["M3 6h9v12H3z", "M12 6h9v12h-9z", "m8 9 3 3-3 3"],
  image: ["M4 5h16v14H4z", "m4 16 5-5 4 4 3-3 4 4", "M15 9h.01"],
  clapper: ["M3 9h18v11H3z", "M3 9 5 4l16 1-2 4", "m7 9 2-4m4 4.3 2-4m4 4 2-4"],
  snapshot: ["M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z", "M3 7h4l2-3h6l2 3h4v13H3z"],
  maximize: ["M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"],
  restore: ["M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"],
  layout: ["M3 4h18v16H3z", "M3 10h18M9 10v10M15 10v10"],
  stopwatch: ["M12 21a7 7 0 1 0 0-14 7 7 0 0 0 0 14Z", "M10 2h4M12 2v5M12 14l3-3", "m19 7-1.5 1.5"],
  keyframe: ["m12 4 8 8-8 8-8-8z"],
  shape: ["M3 13h8v8H3z", "m16.5 3 4.5 8h-9z", "M17 13.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z"],
  mask: ["M4 4h16v16H4z", "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z"],
} as const;
export type StudioIconName = keyof typeof paths;

export function StudioIcon(props: { name: StudioIconName; class?: string }) {
  return <svg class={`br-icon studio-icon ${props.class ?? ""}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"
    stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <For each={paths[props.name]}>{(d) => <path d={d} />}</For>
  </svg>;
}
