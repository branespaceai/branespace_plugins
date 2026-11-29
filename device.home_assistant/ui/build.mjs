// Build web/device_tile.js and .css as one classic IIFE pair; --check compares bytes.
import { build } from "vite";
import solid from "vite-plugin-solid";
import { fileURLToPath } from "node:url";
import { mkdtemp, readFile, mkdir, rm, copyFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
const root = fileURLToPath(new URL(".", import.meta.url));
const check = process.argv.includes("--check");
const name = "device_tile";
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const snapshot = JSON.parse(await readFile(join(root, "metadata/uikit-snapshot.json"), "utf8"));
for (const [path, sha256] of Object.entries(snapshot.files_sha256)) {
  if (digest(await readFile(join(root, "vendor/brane_uikit", path))) !== sha256) throw new Error(`UIKit snapshot differs: ${path}`);
}
const forbidden = [/\bXMLHttpRequest\b/, /\bWebSocket\b/, /\blocalStorage\b/, /\bsessionStorage\b/, /\bindexedDB\b/, /document\.cookie/, /\bBearer\b/, /\bsendBeacon\b/];
// Caches stay in a disposable folder, never inside node_modules.
const temporary = await mkdtemp(join(tmpdir(), "branespace-ha-tile-"));
try {
  const results = await build({
    configFile: false, root, cacheDir: join(temporary, "cache"), logLevel: "warn", plugins: [solid()],
    resolve: { dedupe: ["solid-js"] },
    build: { target: "es2022", outDir: join(temporary, "out"), emptyOutDir: false, sourcemap: false,
      lib: { entry: join(root, "src/tile/index.tsx"), name: "BranespaceHomeAssistantTile", formats: ["iife"], fileName: () => `${name}.js`, cssFileName: name },
    },
  });
  for (const result of Array.isArray(results) ? results : [results]) for (const item of result.output) {
    if (item.type === "chunk" && (item.imports.length || item.dynamicImports.length)) throw new Error("Runtime imports are forbidden.");
  }
  for (const [extension, limit] of [["js", 4 * 1024 * 1024], ["css", 1024 * 1024]]) {
    const path = `${name}.${extension}`, bytes = await readFile(join(temporary, "out", path));
    if (bytes.length > limit) throw new Error(`${path} exceeds the sandbox asset limit.`);
    const text = bytes.toString();
    if (extension === "css" && (/@import\b/.test(text) || /url\(\s*["']?(?!data:)[^)]+\)/.test(text))) throw new Error("CSS has an external resource.");
    if (extension === "js" && forbidden.some(pattern => pattern.test(text))) throw new Error("The bundle references network, storage or credentials.");
    if ([...bytes].some(byte => byte !== 10 && (byte < 32 || byte > 126))) throw new Error(`${path} is not printable ASCII.`);
    const destination = resolve(root, "../web", path);
    if (check) {
      if (!bytes.equals(await readFile(destination))) throw new Error(`${path} is stale; run npm run build.`);
    } else { await mkdir(resolve(root, "../web"), { recursive: true }); await copyFile(join(temporary, "out", path), destination); }
    console.log(`${check ? "Verified" : "Built"} ${path}: ${bytes.length} bytes; sha256:${digest(bytes)}`);
  }
} finally { await rm(temporary, { recursive: true, force: true }); }
