/** Timecode formatting for integer microsecond positions. */
export function timecode(time_us: number, frameRateMilli: number | null): string {
  const fps = frameRateMilli && frameRateMilli > 0 ? frameRateMilli / 1000 : 30;
  const totalSeconds = Math.max(0, time_us) / 1_000_000;
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = Math.floor(totalSeconds % 60);
  const frames = Math.floor((totalSeconds - Math.floor(totalSeconds)) * fps);
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${pad(hours)}:${pad(minutes)}:${pad(seconds)}:${pad(frames)}`;
}
