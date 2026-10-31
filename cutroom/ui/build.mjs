import { build } from "vite";
import solid from "vite-plugin-solid";
import { fileURLToPath } from "node:url";
import { mkdtemp, readFile, mkdir, rm, copyFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const root = fileURLToPath(new URL(".", import.meta.url));
const check = process.argv.includes("--check");
// One classic bundle per view: the Studio workspace and the three contextual views, plus the Studio's render worker, which has no stylesheet.
const entries = [
  ["src/app/index.tsx", "cutroom", "BranespaceCutroom"],
  ["src/export/workerEntry.ts", "render_worker", "BranespaceCutroomRenderWorker", false],
  ["src/contextual/cardEntry.tsx", "project_card", "BranespaceCutroomProjectCard"],
  ["src/contextual/playerEntry.tsx", "media_player", "BranespaceCutroomMediaPlayer"],
  ["src/contextual/editorEntry.tsx", "editor", "BranespaceCutroomEditor"],
];
const digest = (bytes) => createHash("sha256").update(bytes).digest("hex");
// Core's activation text rules (branespace/app/services/extensions/views/assets.py).
const forbiddenScript = [
  /^\s*(?:import|export)\b/m,
  /\b(?:import|importScripts|require)\s*\(/,
  /[#@]\s*source(?:MappingURL|URL)=/,
];
const snapshot = JSON.parse(await readFile(join(root, "metadata/uikit-snapshot.json"), "utf8"));
for (const [path, sha256] of Object.entries(snapshot.files_sha256)) {
  if (digest(await readFile(join(root, "vendor/brane_uikit", path))) !== sha256) throw new Error(`UIKit snapshot differs: ${path}`);
}
const temporary = await mkdtemp(join(tmpdir(), "branespace-cutroom-ui-"));
try {
  for (const [entry, name, globalName, withStyle = true] of entries) {
  const results = await build({
    configFile: false, root, logLevel: "warn", plugins: [solid()],
    resolve: { dedupe: ["solid-js"], alias: [
      { find: /^@brane-uikit$/, replacement: join(root, "vendor/brane_uikit/entry/index.ts") },
      { find: /^@brane-uikit\/styles\.css$/, replacement: join(root, "vendor/brane_uikit/entry/styles.css") },
    ] },
    build: {
      target: "es2022", outDir: temporary, emptyOutDir: false, sourcemap: false, minify: true,
      lib: { entry: join(root, entry), name: globalName, formats: ["iife"], fileName: () => `${name}.js`, cssFileName: name },
    },
  });
  for (const result of Array.isArray(results) ? results : [results]) {
    for (const item of result.output) {
      if (item.type === "chunk" && (item.imports.length || item.dynamicImports.length)) throw new Error("Runtime imports are forbidden.");
    }
  }
  for (const [extension, limit] of [["js", 4 * 1024 * 1024], ...(withStyle ? [["css", 1024 * 1024]] : [])]) {
    const path = `${name}.${extension}`;
    const bytes = await readFile(join(temporary, path));
    const text = bytes.toString("utf8");
    if (bytes.length > limit) throw new Error(`${path} exceeds the sandbox asset limit.`);
    if (extension === "js") {
      for (const pattern of forbiddenScript) {
        const match = pattern.exec(text);
        if (match) throw new Error(`${path} would fail Core's text check (${pattern}) near: ${text.slice(Math.max(0, match.index - 60), match.index + 60)}`);
      }
    } else if (/@import\b/.test(text) || /url\(\s*["']?(?!data:|#)[^)]+\)/.test(text)) {
      throw new Error("CSS has an external resource.");
    }
    const destination = resolve(root, "../web", path);
    if (check) {
      if (!bytes.equals(await readFile(destination))) throw new Error(`${path} is stale; run npm run build.`);
    } else {
      await mkdir(resolve(root, "../web"), { recursive: true });
      await copyFile(join(temporary, path), destination);
    }
    console.log(`${check ? "Verified" : "Built"} ${path}: ${bytes.length} bytes; sha256:${digest(bytes)}`);
  }
  }
} finally {
  await rm(temporary, { recursive: true, force: true });
}
