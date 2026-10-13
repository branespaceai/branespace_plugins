import { build } from "vite";
import solid from "vite-plugin-solid";
import { fileURLToPath } from "node:url";
import { mkdtemp, readFile, mkdir, rm, copyFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
const root = fileURLToPath(new URL(".", import.meta.url));
const check = process.argv.includes("--check");
const workspace = "simple_crm";
const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const snapshot = JSON.parse(await readFile(join(root, "metadata/uikit-snapshot.json"), "utf8"));
for (const [path, sha256] of Object.entries(snapshot.files_sha256)) {
  if (digest(await readFile(join(root, "vendor/brane_uikit", path))) !== sha256) throw new Error(`UIKit snapshot differs: ${path}`);
}
const temporary = await mkdtemp(join(tmpdir(), "branespace-plugin-ui-"));
try {
  for (const [entry, name] of [["workspace", workspace], ["contextual", "contextual"], ["query_report", "query_report"], ["query_result", "query_result"]]) {
    const results = await build({
      configFile: false, root, plugins: [solid()],
      resolve: { dedupe: ["solid-js"], alias: [
        { find: /^@brane-uikit$/, replacement: join(root, "vendor/brane_uikit/entry/index.ts") },
        { find: /^@brane-uikit\/styles\.css$/, replacement: join(root, "vendor/brane_uikit/entry/styles.css") },
      ] },
      build: { target: "es2022", outDir: temporary, emptyOutDir: false, sourcemap: false,
        lib: { entry: join(root, `src/${entry}/index.tsx`), name: "BranespacePlugin", formats: ["iife"], fileName: () => `${name}.js`, cssFileName: name },
      },
    });
    for (const result of Array.isArray(results) ? results : [results]) for (const item of result.output) {
      if (item.type === "chunk" && (item.imports.length || item.dynamicImports.length)) throw new Error("Runtime imports are forbidden.");
    }
    for (const [extension, limit] of [["js", 4 * 1024 * 1024], ["css", 1024 * 1024]]) {
      const path = `${name}.${extension}`, bytes = await readFile(join(temporary, path));
      if (bytes.length > limit) throw new Error(`${path} exceeds the sandbox asset limit.`);
      if (extension === "css" && (/@import\b/.test(bytes.toString()) || /url\(\s*["']?(?!data:)[^)]+\)/.test(bytes.toString()))) throw new Error("CSS has an external resource.");
      const destination = resolve(root, "../web", path);
      if (check) {
        if (!bytes.equals(await readFile(destination))) throw new Error(`${path} is stale; run npm run build.`);
      } else { await mkdir(resolve(root, "../web"), { recursive: true }); await copyFile(join(temporary, path), destination); }
      console.log(`${check ? "Verified" : "Built"} ${path}: ${bytes.length} bytes; sha256:${digest(bytes)}`);
    }
  }
} finally { await rm(temporary, { recursive: true, force: true }); }
