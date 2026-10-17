import "./probe.css";
import {
  ALL_FORMATS, AudioBufferSink, AudioBufferSource, BlobSource, BufferTarget, CanvasSource, Input,
  Mp4OutputFormat, Output, QUALITY_HIGH, VideoSampleSink, getFirstEncodableAudioCodec,
  getFirstEncodableVideoCodec, type AudioCodec, type VideoCodec,
} from "mediabunny";

// Disposable R&D probe for the Branespace plugin-view sandbox. Stores nothing, sends nothing.
const PROTOCOL = "branespace.sandbox_view.bridge.v1";
const VIEW_TYPE_ID = "cutroom.probe.workspace.view.v1";
const results: Record<string, unknown> = {};
const violations: string[] = [];
let resultsNode: HTMLPreElement | undefined;
let statusNode: HTMLSpanElement | undefined;
let monitor: HTMLCanvasElement | undefined;

function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
function errorText(error: unknown): string {
  if (error instanceof Error) return `${error.name}: ${error.message}`.slice(0, 200);
  return String(error).slice(0, 200);
}
function render(): void {
  if (resultsNode) resultsNode.textContent = JSON.stringify({ ...results, csp_violations: violations }, null, 1);
}
function report(group: string, value: unknown): void {
  results[group] = value;
  render();
  console.info(`[probe] ${group} ${JSON.stringify(value)}`);
}
function status(text: string): void {
  if (statusNode) statusNode.textContent = text;
}
document.addEventListener("securitypolicyviolation", (event) => {
  const entry = `${event.violatedDirective} <- ${(event.blockedURI || "").slice(0, 48)}`;
  if (!violations.includes(entry)) { violations.push(entry); render(); console.info(`[probe] csp ${entry}`); }
});

// ---------------------------------------------------------------- bridge (v1)
let port: MessagePort | null = null;
let nonce = "";
let requestNumber = 0;
const pending = new Map<string, (value: unknown) => void>();
function request(method: string, fields: Record<string, unknown> = {}): Promise<unknown> {
  if (!port) return Promise.reject(new Error("bridge unavailable"));
  const requestId = `probe-${++requestNumber}`;
  return new Promise((resolve) => {
    pending.set(requestId, resolve);
    port!.postMessage({ protocol: PROTOCOL, kind: "request", mount_nonce: nonce, request_id: requestId, method, ...fields });
    window.setTimeout(() => { if (pending.delete(requestId)) resolve({ timeout: true }); }, 31000);
  });
}
function onBridgeMessage(event: MessageEvent<unknown>): void {
  const value = event.data;
  if (!isObject(value) || value.protocol !== PROTOCOL || value.mount_nonce !== nonce) return;
  if (value.kind === "host_appearance_changed") { report("appearance_changed", value.appearance); return; }
  if (typeof value.request_id !== "string") return;
  const resolve = pending.get(value.request_id);
  if (!resolve) return;
  pending.delete(value.request_id);
  resolve(value.kind === "error" ? { error: value.code, message: value.message } : value.result ?? value.outcome);
}
function initialize(event: MessageEvent<unknown>): void {
  const value = event.data;
  if (port || event.source !== window.parent || event.ports.length !== 1 || !isObject(value)
    || value.protocol !== PROTOCOL || value.kind !== "initialize" || value.view_type_id !== VIEW_TYPE_ID
    || typeof value.mount_nonce !== "string") return;
  nonce = value.mount_nonce;
  port = event.ports[0]!;
  port.onmessage = onBridgeMessage;
  port.start();
  port.postMessage({ protocol: PROTOCOL, kind: "ready", mount_nonce: nonce });
  window.removeEventListener("message", initialize);
  report("bridge", { initialized: true, nonceLength: nonce.length });
  void request("host.appearance.subscribe").then((reply) => report("appearance", reply));
}
window.addEventListener("message", initialize);

// ---------------------------------------------------------------- passive probes
function probeEnvironment(): void {
  const memory = (performance as unknown as { memory?: { usedJSHeapSize: number; jsHeapSizeLimit: number } }).memory;
  report("env", {
    isSecureContext: window.isSecureContext,
    origin: self.origin,
    href: location.href.slice(0, 80),
    crossOriginIsolated: self.crossOriginIsolated,
    userAgent: navigator.userAgent,
    hardwareConcurrency: navigator.hardwareConcurrency,
    devicePixelRatio: window.devicePixelRatio,
    viewport: [window.innerWidth, window.innerHeight],
    rootElement: document.getElementById("branespace-plugin-root") !== null,
    fullscreenEnabled: document.fullscreenEnabled,
    heapMB: memory ? Math.round(memory.usedJSHeapSize / 1048576) : null,
    heapLimitMB: memory ? Math.round(memory.jsHeapSizeLimit / 1048576) : null,
  });
  const names = ["VideoDecoder", "VideoEncoder", "AudioDecoder", "AudioEncoder", "VideoFrame", "EncodedVideoChunk",
    "ImageDecoder", "OffscreenCanvas", "AudioContext", "OfflineAudioContext", "AudioWorkletNode", "Worker",
    "SharedWorker", "WebAssembly", "SharedArrayBuffer", "showOpenFilePicker", "showSaveFilePicker", "FileSystemHandle",
    "MediaStreamTrackProcessor", "VideoTrackGenerator", "WebGL2RenderingContext", "GPUAdapter", "FontFace",
    "MediaSource", "MediaRecorder", "DataTransferItem", "structuredClone", "createImageBitmap"];
  const apis: Record<string, string> = {};
  for (const name of names) apis[name] = typeof (window as unknown as Record<string, unknown>)[name];
  apis["navigator.gpu"] = typeof (navigator as unknown as { gpu?: unknown }).gpu;
  apis["navigator.clipboard"] = typeof navigator.clipboard;
  apis["navigator.storage"] = typeof navigator.storage;
  apis["navigator.share"] = typeof (navigator as unknown as { share?: unknown }).share;
  apis["navigator.mediaCapabilities"] = typeof navigator.mediaCapabilities;
  report("apis", apis);
}
async function probeStorage(): Promise<void> {
  const out: Record<string, string> = {};
  try { out.localStorage = `ok length=${window.localStorage.length}`; } catch (error) { out.localStorage = errorText(error); }
  try { out.sessionStorage = `ok length=${window.sessionStorage.length}`; } catch (error) { out.sessionStorage = errorText(error); }
  try { const open = window.indexedDB.open("probe"); out.indexedDB = await new Promise<string>((resolve) => {
    open.onsuccess = () => { open.result.close(); resolve("ok"); };
    open.onerror = () => resolve(`error ${open.error?.name ?? "?"}`);
    window.setTimeout(() => resolve("timeout"), 2000); }); } catch (error) { out.indexedDB = errorText(error); }
  try { await navigator.storage.getDirectory(); out.opfs = "ok"; } catch (error) { out.opfs = errorText(error); }
  try { out.cookie = `ok "${document.cookie}"`; } catch (error) { out.cookie = errorText(error); }
  try { const cache = await caches.open("probe"); out.cacheStorage = cache ? "ok" : "none"; } catch (error) { out.cacheStorage = errorText(error); }
  report("storage", out);
}
async function probeCsp(): Promise<void> {
  const out: Record<string, string> = {};
  try {
    const url = URL.createObjectURL(new Blob(["self.postMessage(1)"], { type: "text/javascript" }));
    const worker = new Worker(url);
    out.blobWorker = await new Promise<string>((resolve) => {
      worker.onmessage = () => resolve("ok (message received)");
      worker.onerror = (event) => resolve(`error ${String(event.message || "blocked").slice(0, 80)}`);
      window.setTimeout(() => resolve("timeout"), 2000);
    });
    worker.terminate();
  } catch (error) { out.blobWorker = errorText(error); }
  try {
    const empty = new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0]);
    out.wasmValidate = String(WebAssembly.validate(empty));
    await WebAssembly.instantiate(empty);
    out.wasmInstantiate = "ok";
  } catch (error) { out.wasmInstantiate = errorText(error); }
  const probeCanvas = document.createElement("canvas"); probeCanvas.width = 4; probeCanvas.height = 4;
  const dataUrl = probeCanvas.toDataURL("image/png");
  out.imgData = await loadImage(dataUrl);
  const blob = await new Promise<Blob | null>((resolve) => probeCanvas.toBlob(resolve, "image/png"));
  out.imgBlob = blob ? await loadImage(URL.createObjectURL(blob)) : "no blob";
  try {
    const video = document.createElement("video");
    out.videoCanPlayMp4 = video.canPlayType("video/mp4") || "(empty)";
    out.videoBlobSrc = await new Promise<string>((resolve) => {
      video.onerror = () => resolve(`error code=${video.error?.code ?? "?"}`);
      video.onloadedmetadata = () => resolve("loaded");
      video.src = URL.createObjectURL(new Blob([new Uint8Array(32)], { type: "video/mp4" }));
      window.setTimeout(() => resolve("timeout"), 2000);
    });
  } catch (error) { out.videoBlobSrc = errorText(error); }
  try {
    const face = new FontFace("ProbeFont", "url(data:font/woff2;base64,AAAA)");
    await face.load(); out.fontData = "loaded?";
  } catch (error) { out.fontData = errorText(error); }
  try { out.fontsCheckSystemUi = String(document.fonts.check("16px system-ui")); } catch (error) { out.fontsCheckSystemUi = errorText(error); }
  try { await fetch("data:text/plain,x"); out.fetchData = "ok"; } catch (error) { out.fetchData = errorText(error); }
  report("csp", out);
}
function loadImage(src: string): Promise<string> {
  return new Promise((resolve) => {
    const image = new Image();
    image.onload = () => resolve(`loaded ${image.naturalWidth}x${image.naturalHeight}`);
    image.onerror = () => resolve("error");
    image.src = src;
    window.setTimeout(() => resolve("timeout"), 2000);
  });
}
function probeWebGl(): WebGL2RenderingContext | null {
  const canvas = document.createElement("canvas"); canvas.width = 64; canvas.height = 64;
  const gl = canvas.getContext("webgl2");
  if (!gl) { report("webgl2", { context: false }); return null; }
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  const out: Record<string, unknown> = {
    context: true,
    renderer: info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : "(masked)",
    maxTextureSize: gl.getParameter(gl.MAX_TEXTURE_SIZE),
    maxRenderbufferSize: gl.getParameter(gl.MAX_RENDERBUFFER_SIZE),
    floatColorBuffer: gl.getExtension("EXT_color_buffer_float") !== null,
  };
  try {
    const program = gl.createProgram()!;
    const compile = (type: number, source: string) => { const shader = gl.createShader(type)!; gl.shaderSource(shader, source); gl.compileShader(shader); gl.attachShader(program, shader); };
    compile(gl.VERTEX_SHADER, "#version 300 es\nin vec2 p; out vec2 v; void main(){ v = p * 0.5 + 0.5; gl_Position = vec4(p, 0.0, 1.0); }");
    compile(gl.FRAGMENT_SHADER, "#version 300 es\nprecision highp float; in vec2 v; uniform sampler2D t; out vec4 o; void main(){ o = texture(t, v); }");
    gl.linkProgram(program);
    out.shaderLink = gl.getProgramParameter(program, gl.LINK_STATUS) === true;
  } catch (error) { out.shaderLink = errorText(error); }
  report("webgl2", out);
  return gl;
}
async function probeWebGpu(): Promise<void> {
  const gpu = (navigator as unknown as { gpu?: { requestAdapter(): Promise<{ info?: { vendor?: string; architecture?: string } } | null> } }).gpu;
  if (!gpu) { report("webgpu", { available: false }); return; }
  try {
    const adapter = await gpu.requestAdapter();
    report("webgpu", { available: true, adapter: adapter ? `${adapter.info?.vendor ?? "?"} ${adapter.info?.architecture ?? ""}`.trim() : null });
  } catch (error) { report("webgpu", { available: true, error: errorText(error) }); }
}
async function probeCodecs(): Promise<void> {
  const out: Record<string, string> = {};
  const video: Array<[string, VideoEncoderConfig]> = [
    ["enc avc1.42001f 720p", { codec: "avc1.42001f", width: 1280, height: 720, bitrate: 4_000_000, framerate: 30 }],
    ["enc avc1.4d0028 1080p", { codec: "avc1.4d0028", width: 1920, height: 1080, bitrate: 8_000_000, framerate: 30 }],
    ["enc avc1.640028 1080p hw", { codec: "avc1.640028", width: 1920, height: 1080, bitrate: 8_000_000, framerate: 30, hardwareAcceleration: "prefer-hardware" }],
    ["enc avc1.640028 1080p sw", { codec: "avc1.640028", width: 1920, height: 1080, bitrate: 8_000_000, framerate: 30, hardwareAcceleration: "prefer-software" }],
    ["enc avc1.640033 2160p", { codec: "avc1.640033", width: 3840, height: 2160, bitrate: 20_000_000, framerate: 30 }],
    ["enc hvc1.1.6.L120.B0 1080p", { codec: "hvc1.1.6.L120.B0", width: 1920, height: 1080, bitrate: 6_000_000, framerate: 30 }],
    ["enc vp09.00.40.08 1080p", { codec: "vp09.00.40.08", width: 1920, height: 1080, bitrate: 6_000_000, framerate: 30 }],
    ["enc av01.0.08M.08 1080p", { codec: "av01.0.08M.08", width: 1920, height: 1080, bitrate: 5_000_000, framerate: 30 }],
  ];
  for (const [label, config] of video) {
    try { const support = await VideoEncoder.isConfigSupported(config); out[label] = String(support.supported); }
    catch (error) { out[label] = errorText(error); }
  }
  const decode: Array<[string, VideoDecoderConfig]> = [
    ["dec avc1.640028", { codec: "avc1.640028", codedWidth: 1920, codedHeight: 1080 }],
    ["dec avc1.640033 2160p", { codec: "avc1.640033", codedWidth: 3840, codedHeight: 2160 }],
    ["dec hvc1.1.6.L120.B0", { codec: "hvc1.1.6.L120.B0", codedWidth: 1920, codedHeight: 1080 }],
    ["dec vp8", { codec: "vp8", codedWidth: 1920, codedHeight: 1080 }],
    ["dec vp09.00.40.08", { codec: "vp09.00.40.08", codedWidth: 1920, codedHeight: 1080 }],
    ["dec av01.0.08M.08", { codec: "av01.0.08M.08", codedWidth: 1920, codedHeight: 1080 }],
  ];
  for (const [label, config] of decode) {
    try { const support = await VideoDecoder.isConfigSupported(config); out[label] = String(support.supported); }
    catch (error) { out[label] = errorText(error); }
  }
  const audioEncode: Array<[string, AudioEncoderConfig]> = [
    ["aenc mp4a.40.2", { codec: "mp4a.40.2", sampleRate: 48000, numberOfChannels: 2, bitrate: 128_000 }],
    ["aenc opus", { codec: "opus", sampleRate: 48000, numberOfChannels: 2, bitrate: 128_000 }],
  ];
  for (const [label, config] of audioEncode) {
    try { const support = await AudioEncoder.isConfigSupported(config); out[label] = String(support.supported); }
    catch (error) { out[label] = errorText(error); }
  }
  const audioDecode: Array<[string, AudioDecoderConfig]> = [
    ["adec mp4a.40.2", { codec: "mp4a.40.2", sampleRate: 48000, numberOfChannels: 2 }],
    ["adec opus", { codec: "opus", sampleRate: 48000, numberOfChannels: 2 }],
    ["adec mp3", { codec: "mp3", sampleRate: 44100, numberOfChannels: 2 }],
    ["adec flac", { codec: "flac", sampleRate: 44100, numberOfChannels: 2 }],
  ];
  for (const [label, config] of audioDecode) {
    try { const support = await AudioDecoder.isConfigSupported(config); out[label] = String(support.supported); }
    catch (error) { out[label] = errorText(error); }
  }
  try {
    out["mediabunny first video codec 1080p"] = String(await getFirstEncodableVideoCodec(["avc", "hevc", "vp9", "av1"], { width: 1920, height: 1080 }));
    out["mediabunny first audio codec"] = String(await getFirstEncodableAudioCodec(["aac", "opus"], { numberOfChannels: 2, sampleRate: 48000 }));
  } catch (error) { out.mediabunny = errorText(error); }
  report("codecs", out);
}

// ---------------------------------------------------------------- interactive probes
async function probeAudio(): Promise<void> {
  const out: Record<string, unknown> = {};
  try {
    const context = new AudioContext();
    out.stateBefore = context.state;
    await context.resume();
    out.stateAfterResume = context.state;
    out.sampleRate = context.sampleRate;
    out.baseLatency = context.baseLatency;
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    gain.gain.value = 0.1;
    oscillator.frequency.value = 660;
    oscillator.connect(gain).connect(context.destination);
    oscillator.start();
    oscillator.stop(context.currentTime + 0.3);
    out.tone = "0.3 s at 660 Hz requested";
    const offline = new OfflineAudioContext(2, 48000, 48000);
    const source = offline.createOscillator();
    source.connect(offline.destination); source.start();
    const rendered = await offline.startRendering();
    out.offlineRender = `${rendered.length} frames ${rendered.numberOfChannels} ch`;
  } catch (error) { out.error = errorText(error); }
  report("audio", out);
}
async function probePicker(): Promise<void> {
  const picker = (window as unknown as { showOpenFilePicker?: () => Promise<unknown[]> }).showOpenFilePicker;
  if (!picker) { report("picker", { available: false }); return; }
  try { const handles = await picker.call(window); report("picker", { available: true, result: `${handles.length} handle(s)` }); }
  catch (error) { report("picker", { available: true, error: errorText(error) }); }
}
function probeDownload(): void {
  const out: Record<string, string> = {};
  try {
    const anchor = document.createElement("a");
    anchor.href = "data:text/plain,probe";
    anchor.download = "probe.txt";
    document.body.appendChild(anchor); anchor.click(); anchor.remove();
    out.anchorDownload = "clicked (browser console shows whether it was blocked)";
  } catch (error) { out.anchorDownload = errorText(error); }
  try { const popup = window.open("about:blank", "_blank"); out.windowOpen = popup ? "opened" : "null (blocked)"; popup?.close(); }
  catch (error) { out.windowOpen = errorText(error); }
  report("download", out);
}
async function probeClipboard(): Promise<void> {
  const out: Record<string, string> = {};
  try { await navigator.clipboard.writeText("probe"); out.clipboardWrite = "ok"; } catch (error) { out.clipboardWrite = errorText(error); }
  try {
    const selection = window.getSelection();
    if (resultsNode && selection) { const range = document.createRange(); range.selectNodeContents(resultsNode); selection.removeAllRanges(); selection.addRange(range); }
    out.execCommandCopy = String(document.execCommand("copy"));
    selection?.removeAllRanges();
  } catch (error) { out.execCommandCopy = errorText(error); }
  try { await document.documentElement.requestFullscreen(); out.fullscreen = "entered"; document.exitFullscreen?.(); }
  catch (error) { out.fullscreen = errorText(error); }
  report("clipboard_fullscreen", out);
}
async function probeFiles(files: FileList | File[], via: string): Promise<void> {
  const list = Array.from(files);
  if (!list.length) { report(via, { files: 0 }); return; }
  const out: Record<string, unknown>[] = [];
  for (const file of list.slice(0, 3)) {
    const entry: Record<string, unknown> = { name: file.name, size: file.size, type: file.type || "(none)" };
    try {
      const started = performance.now();
      const head = await file.slice(0, 65536).arrayBuffer();
      entry.sliceRead = `${head.byteLength} bytes in ${(performance.now() - started).toFixed(1)} ms`;
      const digest = await crypto.subtle.digest("SHA-256", head);
      entry.headSha256 = Array.from(new Uint8Array(digest).slice(0, 8), (b) => b.toString(16).padStart(2, "0")).join("");
    } catch (error) { entry.sliceRead = errorText(error); }
    if (file.type.startsWith("image/")) {
      try { const bitmap = await createImageBitmap(file); entry.imageBitmap = `${bitmap.width}x${bitmap.height}`; drawToMonitor(bitmap); bitmap.close(); }
      catch (error) { entry.imageBitmap = errorText(error); }
    } else {
      Object.assign(entry, await probeMedia(file));
    }
    out.push(entry);
  }
  report(via, out);
}
async function probeMedia(file: File): Promise<Record<string, unknown>> {
  const out: Record<string, unknown> = {};
  try {
    const input = new Input({ source: new BlobSource(file), formats: ALL_FORMATS });
    out.format = (await input.getFormat()).name;
    out.durationS = Number((await input.computeDuration()).toFixed(3));
    const videoTracks = await input.getVideoTracks();
    const audioTracks = await input.getAudioTracks();
    out.video = await Promise.all(videoTracks.map(async (track) => ({
      codec: track.codec, parameters: await track.getCodecParameterString(), coded: `${track.codedWidth}x${track.codedHeight}`,
      display: `${track.displayWidth}x${track.displayHeight}`, rotation: track.rotation, canDecode: await track.canDecode(),
    })));
    out.audio = await Promise.all(audioTracks.map(async (track) => ({
      codec: track.codec, parameters: await track.getCodecParameterString(), sampleRate: track.sampleRate,
      channels: track.numberOfChannels, canDecode: await track.canDecode(),
    })));
    const primary = await input.getPrimaryVideoTrack();
    if (primary && await primary.canDecode()) {
      const sink = new VideoSampleSink(primary);
      let frames = 0; let first = true;
      const started = performance.now();
      for await (const sample of sink.samples(0, 2)) {
        if (first) { drawToMonitor(sample.toCanvasImageSource()); first = false; }
        frames++; sample.close();
        if (frames >= 60) break;
      }
      const seconds = (performance.now() - started) / 1000;
      out.decode = `${frames} frames in ${seconds.toFixed(2)} s (${(frames / seconds).toFixed(0)} fps)`;
    }
    input.dispose();
  } catch (error) { out.error = errorText(error); }
  return out;
}
function drawToMonitor(source: CanvasImageSource): void {
  if (!monitor) return;
  const context = monitor.getContext("2d");
  if (!context) return;
  context.fillStyle = "#000"; context.fillRect(0, 0, monitor.width, monitor.height);
  context.drawImage(source, 0, 0, monitor.width, monitor.height);
}
async function renderTone(seconds: number): Promise<AudioBuffer> {
  const offline = new OfflineAudioContext(2, Math.ceil(seconds * 48000), 48000);
  const oscillator = offline.createOscillator();
  const gain = offline.createGain();
  gain.gain.value = 0.2;
  oscillator.frequency.value = 440;
  oscillator.connect(gain).connect(offline.destination);
  oscillator.start();
  return offline.startRendering();
}
async function runPipeline(width: number, height: number, gl: WebGL2RenderingContext | null): Promise<void> {
  const label = `pipeline_${height}p`;
  const out: Record<string, unknown> = { size: `${width}x${height}` };
  const frames = 90; const fps = 30;
  try {
    status(`Encoding ${height}p...`);
    const videoCodec = await getFirstEncodableVideoCodec(["avc", "hevc", "vp9", "av1"], { width, height });
    if (!videoCodec) throw new Error("no encodable video codec");
    const audioCodec: AudioCodec | null = await getFirstEncodableAudioCodec(["aac", "opus"], { numberOfChannels: 2, sampleRate: 48000 });
    out.videoCodec = videoCodec as VideoCodec; out.audioCodec = audioCodec;
    const canvas = document.createElement("canvas"); canvas.width = width; canvas.height = height;
    const context = canvas.getContext("2d")!;
    const target = new BufferTarget();
    const output = new Output({ format: new Mp4OutputFormat(), target });
    const videoSource = new CanvasSource(canvas, { codec: videoCodec, bitrate: QUALITY_HIGH });
    output.addVideoTrack(videoSource, { frameRate: fps });
    const audioSource = audioCodec ? new AudioBufferSource({ codec: audioCodec, bitrate: 128_000 }) : null;
    if (audioSource) output.addAudioTrack(audioSource);
    await output.start();
    const started = performance.now();
    for (let index = 0; index < frames; index++) {
      const t = index / fps;
      const gradient = context.createLinearGradient(0, 0, width, height);
      gradient.addColorStop(0, `hsl(${(index * 4) % 360} 70% 45%)`); gradient.addColorStop(1, "#102030");
      context.fillStyle = gradient; context.fillRect(0, 0, width, height);
      context.fillStyle = "#fff"; context.beginPath();
      context.arc(width * (0.2 + 0.6 * (index / frames)), height * (0.5 + 0.3 * Math.sin(t * 3)), height * 0.08, 0, Math.PI * 2); context.fill();
      context.font = `${Math.round(height / 12)}px system-ui, sans-serif`; context.fillText(`frame ${index}`, width * 0.05, height * 0.15);
      await videoSource.add(t, 1 / fps);
      if (index % 15 === 0) status(`Encoding ${height}p frame ${index}/${frames}`);
    }
    videoSource.close();
    const encodeSeconds = (performance.now() - started) / 1000;
    out.encode = `${frames} frames in ${encodeSeconds.toFixed(2)} s (${(frames / encodeSeconds).toFixed(0)} fps)`;
    if (audioSource) { await audioSource.add(await renderTone(frames / fps)); audioSource.close(); }
    await output.finalize();
    const bytes = target.buffer;
    if (!bytes) throw new Error("no output bytes");
    out.outputBytes = bytes.byteLength;
    out.mimeType = await output.getMimeType();
    status(`Decoding ${height}p...`);
    const file = new File([bytes], "probe.mp4", { type: "video/mp4" });
    const input = new Input({ source: new BlobSource(file), formats: ALL_FORMATS });
    out.readBack = { format: (await input.getFormat()).name, durationS: Number((await input.computeDuration()).toFixed(3)) };
    const track = await input.getPrimaryVideoTrack();
    if (!track) throw new Error("no video track read back");
    const sink = new VideoSampleSink(track);
    let decoded = 0; let uploadMs = 0;
    const texture = gl ? gl.createTexture() : null;
    const decodeStarted = performance.now();
    for await (const sample of sink.samples()) {
      if (decoded % 10 === 0) drawToMonitor(sample.toCanvasImageSource());
      if (gl && texture) {
        const frame = sample.toVideoFrame();
        const uploadStarted = performance.now();
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, frame);
        uploadMs += performance.now() - uploadStarted;
        frame.close();
      }
      sample.close(); decoded++;
    }
    const decodeSeconds = (performance.now() - decodeStarted) / 1000;
    out.decode = `${decoded} frames in ${decodeSeconds.toFixed(2)} s (${(decoded / decodeSeconds).toFixed(0)} fps)`;
    out.webglUpload = gl ? `${(uploadMs / Math.max(decoded, 1)).toFixed(2)} ms per frame` : "no webgl2";
    const audioTrack = await input.getPrimaryAudioTrack();
    if (audioTrack) {
      const audioSink = new AudioBufferSink(audioTrack);
      let buffers = 0; let sampleFrames = 0;
      for await (const wrapped of audioSink.buffers()) { buffers++; sampleFrames += wrapped.buffer.length; }
      out.audioReadBack = `${audioTrack.codec} ${buffers} buffers ${sampleFrames} frames`;
    }
    input.dispose();
    const memory = (performance as unknown as { memory?: { usedJSHeapSize: number } }).memory;
    out.heapMB = memory ? Math.round(memory.usedJSHeapSize / 1048576) : null;
    status(`${height}p pipeline done`);
  } catch (error) { out.error = errorText(error); status(`${height}p pipeline failed`); }
  report(label, out);
}

// ---------------------------------------------------------------- rAF monitor
let rafFrames = 0; let lastRate = -1; let lastVisibility = "";
function tick(): void { rafFrames++; window.requestAnimationFrame(tick); }
window.requestAnimationFrame(tick);
window.setInterval(() => {
  const rate = Math.round(rafFrames / 2); rafFrames = 0;
  const visibility = document.visibilityState;
  const changed = Math.abs(rate - lastRate) > 8 || visibility !== lastVisibility;
  lastRate = rate; lastVisibility = visibility;
  const value = { rafPerSecond: rate, visibility, hidden: document.hidden, hasFocus: document.hasFocus() };
  results.raf = value; render();
  if (changed) console.info(`[probe] raf ${JSON.stringify(value)}`);
}, 2000);

// ---------------------------------------------------------------- UI
function element<K extends keyof HTMLElementTagNameMap>(tag: K, text?: string, className?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function button(label: string, onClick: () => unknown): HTMLButtonElement {
  const node = element("button", label);
  node.addEventListener("click", () => { void Promise.resolve(onClick()).catch((error) => report(`error_${label}`, errorText(error))); });
  return node;
}
function mount(): void {
  const root = document.getElementById("branespace-plugin-root") ?? document.body;
  root.replaceChildren();
  const wrap = element("div", undefined, "probe");
  wrap.append(element("h1", "Video sandbox probe (R&D)"));
  wrap.append(element("p", "Reports which browser capabilities this plugin-view sandbox allows. Nothing is stored or sent anywhere."));
  const gl = probeWebGl();
  const actions = element("div", undefined, "row");
  actions.append(
    button("Run pipeline 720p", () => runPipeline(1280, 720, gl)),
    button("Run pipeline 1080p", () => runPipeline(1920, 1080, gl)),
    button("Start audio", probeAudio),
    button("showOpenFilePicker", probePicker),
    button("Try download + popup", probeDownload),
    button("Clipboard + fullscreen", probeClipboard),
  );
  const input = document.createElement("input");
  input.type = "file"; input.multiple = true; input.accept = "video/*,audio/*,image/*";
  input.addEventListener("change", () => { if (input.files) void probeFiles(input.files, "file_input"); });
  actions.append(input);
  wrap.append(actions);
  const drop = element("div", "Drop media files here", "drop");
  drop.addEventListener("dragover", (event) => { event.preventDefault(); drop.classList.add("active"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("active"));
  drop.addEventListener("drop", (event) => {
    event.preventDefault(); drop.classList.remove("active");
    const files = event.dataTransfer?.files;
    report("drop_event", { files: files?.length ?? 0, types: Array.from(event.dataTransfer?.types ?? []) });
    if (files) void probeFiles(files, "drop");
  });
  wrap.append(drop);
  const monitorRow = element("div", undefined, "row");
  monitor = document.createElement("canvas"); monitor.width = 320; monitor.height = 180;
  statusNode = element("span", "idle", "status");
  monitorRow.append(monitor, statusNode);
  wrap.append(monitorRow);
  resultsNode = element("pre");
  wrap.append(resultsNode);
  root.append(wrap);
  probeEnvironment();
  void probeStorage();
  void probeCsp();
  void probeWebGpu();
  void probeCodecs();
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount, { once: true });
else mount();
