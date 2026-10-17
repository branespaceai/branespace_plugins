import { ArrayBufferTarget, Muxer } from "mp4-muxer";

/** Renders a short test clip (moving shapes, a tone) with WebCodecs and muxes it to MP4 in memory. Nothing leaves the tab. */
export async function generateSampleClip(options: { width?: number; height?: number; seconds?: number; fps?: number; label?: string } = {}): Promise<File> {
  const width = options.width ?? 1280; const height = options.height ?? 720;
  const seconds = options.seconds ?? 6; const fps = options.fps ?? 30;
  const label = options.label ?? "Cutroom sample";
  if (typeof VideoEncoder === "undefined") throw new Error("WebCodecs encoding is not available in this browser.");
  const videoConfig: VideoEncoderConfig = { codec: "avc1.640028", width, height, bitrate: 6_000_000, framerate: fps, avc: { format: "avc" } };
  const videoSupport = await VideoEncoder.isConfigSupported(videoConfig);
  if (!videoSupport.supported) throw new Error("The browser cannot encode H.264 for the sample clip.");
  const audioConfig: AudioEncoderConfig = { codec: "mp4a.40.2", sampleRate: 48000, numberOfChannels: 2, bitrate: 128_000 };
  const audioSupported = typeof AudioEncoder !== "undefined" && (await AudioEncoder.isConfigSupported(audioConfig)).supported === true;

  const muxer = new Muxer({ target: new ArrayBufferTarget(), fastStart: "in-memory",
    video: { codec: "avc", width, height, frameRate: fps },
    ...(audioSupported ? { audio: { codec: "aac", numberOfChannels: 2, sampleRate: 48000 } } : {}) });
  const failures: string[] = [];
  const videoEncoder = new VideoEncoder({ output: (chunk, meta) => muxer.addVideoChunk(chunk, meta), error: (error) => failures.push(error.message) });
  videoEncoder.configure(videoConfig);
  const canvas = document.createElement("canvas"); canvas.width = width; canvas.height = height;
  const context = canvas.getContext("2d");
  if (!context) throw new Error("A 2D canvas is required to draw the sample clip.");
  const frames = seconds * fps;
  for (let index = 0; index < frames; index++) {
    const t = index / fps;
    const gradient = context.createLinearGradient(0, 0, width, height);
    gradient.addColorStop(0, `hsl(${(index * 2) % 360} 60% 35%)`); gradient.addColorStop(1, "#0b1020");
    context.fillStyle = gradient; context.fillRect(0, 0, width, height);
    context.fillStyle = "rgba(255,255,255,0.9)"; context.beginPath();
    context.arc(width * (0.15 + 0.7 * ((t / seconds) % 1)), height * (0.5 + 0.3 * Math.sin(t * 2)), height * 0.07, 0, Math.PI * 2); context.fill();
    context.fillStyle = "rgba(255,200,80,0.85)";
    context.fillRect(width * 0.1, height * 0.78, width * 0.8 * (t / seconds), height * 0.04);
    context.fillStyle = "#fff"; context.font = `${Math.round(height / 14)}px system-ui, sans-serif`; context.textAlign = "left";
    context.fillText(label, width * 0.06, height * 0.16);
    context.font = `${Math.round(height / 22)}px ui-monospace, monospace`;
    context.fillText(`${t.toFixed(2)} s · frame ${index}`, width * 0.06, height * 0.24);
    const frame = new VideoFrame(canvas, { timestamp: Math.round((index * 1_000_000) / fps), duration: Math.round(1_000_000 / fps) });
    videoEncoder.encode(frame, { keyFrame: index % fps === 0 });
    frame.close();
    if (videoEncoder.encodeQueueSize > 8) await new Promise((resolve) => setTimeout(resolve, 0));
  }
  await videoEncoder.flush();
  videoEncoder.close();
  if (audioSupported) {
    const audioEncoder = new AudioEncoder({ output: (chunk, meta) => muxer.addAudioChunk(chunk, meta), error: (error) => failures.push(error.message) });
    audioEncoder.configure(audioConfig);
    const sampleRate = 48000; const chunkFrames = 1024; const total = seconds * sampleRate;
    for (let offset = 0; offset < total; offset += chunkFrames) {
      const count = Math.min(chunkFrames, total - offset);
      const data = new Float32Array(count * 2);
      for (let frame = 0; frame < count; frame++) {
        const time = (offset + frame) / sampleRate;
        const beat = Math.floor(time) % 2 === 0 ? 440 : 660;
        const value = Math.sin(2 * Math.PI * beat * time) * 0.15 * (1 - (time % 1));
        data[frame * 2] = value; data[frame * 2 + 1] = value;
      }
      audioEncoder.encode(new AudioData({ format: "f32", sampleRate, numberOfChannels: 2, numberOfFrames: count, timestamp: Math.round((offset * 1_000_000) / sampleRate), data }));
    }
    await audioEncoder.flush();
    audioEncoder.close();
  }
  if (failures.length) throw new Error(failures.join(" "));
  muxer.finalize();
  const buffer = muxer.target.buffer;
  if (!buffer) throw new Error("The sample clip could not be muxed.");
  return new File([buffer], `cutroom-sample-${height}p.mp4`, { type: "video/mp4" });
}
