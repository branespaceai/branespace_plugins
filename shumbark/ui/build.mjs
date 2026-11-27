import { build } from "vite";
import solid from "vite-plugin-solid";
import { fileURLToPath, pathToFileURL } from "node:url";
import { mkdtemp, readFile, mkdir, rm, copyFile, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const root = fileURLToPath(new URL(".", import.meta.url));
const check = process.argv.includes("--check");
// One classic bundle per runtime artifact: the Studio (with its stylesheet), the compute worker, and the card preview.
// The card preview keeps to its own budget (a sixteenth of Core's script bound; about 820 KB of it is the 3D library and
// the geometry that evaluates scenes), so a card never loads the Studio. It becomes a declared runtime artifact once Core
// admits its view (bridge version 7); until then only the harness loads it.
const entries = [
  { entry: "src/app/index.tsx", name: "shumbark", globalName: "BranespaceShumbark", style: true },
  { entry: "src/platform/compute/worker.ts", name: "compute-worker", globalName: "BranespaceShumbarkComputeWorker", style: false },
  { entry: "src/app/preview.ts", name: "shumbark-preview", globalName: "BranespaceShumbarkPreview", style: false, budget: 1024 * 1024 },
];
// ADR-153 v5 bounds: scripts and worker resources share the 16 MiB runtime-file bound; CSS keeps 1 MiB.
const LIMITS = { js: 16 * 1024 * 1024, css: 1024 * 1024 };
const digest = (bytes) => createHash("sha256").update(bytes).digest("hex");
// Core's activation text rules for scripts and workers (branespace/app/services/extensions/views/assets.py).
const forbiddenScript = [
  /^\s*(?:import(?:\s|["'{*])|export(?:\s|[{*]))/m,
  /\b(?:import|importScripts|require)\s*\(/,
  /[#@]\s*(?:sourceMappingURL|sourceURL)\s*=/,
];
for (const snapshotFile of ["metadata/snapshots/uikit-snapshot.json", "metadata/snapshots/app-api-snapshot.json"]) {
  const snapshot = JSON.parse(await readFile(join(root, snapshotFile), "utf8"));
  const vendor = snapshotFile.includes("uikit") ? "vendor/brane_uikit" : "vendor/branespace_app_api";
  for (const [path, sha256] of Object.entries(snapshot.files_sha256)) {
    if (digest(await readFile(join(root, vendor, path))) !== sha256) throw new Error(`Vendored snapshot differs: ${vendor}/${path}`);
  }
}
const temporary = await mkdtemp(join(tmpdir(), "branespace-shumbark-ui-"));
try {
  for (const { entry, name, globalName, style, budget } of entries) {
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
        if (item.type === "asset" && !item.fileName.endsWith(".css")) throw new Error(`Unexpected emitted asset ${item.fileName}.`);
      }
    }
    for (const extension of style ? ["js", "css"] : ["js"]) {
      const path = `${name}.${extension}`;
      const bytes = await readFile(join(temporary, path));
      const text = bytes.toString("utf8");
      if (bytes.length > LIMITS[extension]) throw new Error(`${path} exceeds the ADR-153 v5 asset limit.`);
      if (extension === "js" && budget && bytes.length > budget) throw new Error(`${path} is ${bytes.length} bytes, over its ${budget}-byte budget.`);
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
    if (!style) {
      // A worker entry must not drag in UI code: Vite would emit a stylesheet for it.
      const stray = await readFile(join(temporary, `${name}.css`)).catch(() => undefined);
      if (stray !== undefined) throw new Error(`${name} unexpectedly produced a stylesheet.`);
    }
  }
  // The table of what a change set can name, made from the tables the Studio checks values with, for the skill beside this plugin.
  await build({
    configFile: false, root, logLevel: "warn", ssr: { noExternal: true },
    build: { target: "node22", ssr: join(root, "src/changes/vocabulary.ts"), outDir: temporary, emptyOutDir: false, minify: false, rollupOptions: { output: { entryFileNames: "vocabulary.mjs" } } },
  });
  const { parameterTable, toolVocabulary } = await import(pathToFileURL(join(temporary, "vocabulary.mjs")).href);
  const table = Buffer.from(parameterTable(), "utf8");
  const tablePath = resolve(root, "../../skill.shumbark/skills/shumbark-scenes/parameters.md");
  if (check) {
    if (!table.equals(await readFile(tablePath))) throw new Error("skill.shumbark's parameters.md is stale; run npm run build.");
  } else {
    await writeFile(tablePath, table);
  }
  console.log(`${check ? "Verified" : "Built"} parameters.md: ${table.length} bytes; sha256:${digest(table)}`);
  // The same tables for the scene tool, as a Python module, so the tool reads no file when it runs.
  const vocabularyJson = JSON.stringify(toolVocabulary());
  if (vocabularyJson.includes('"""')) throw new Error("The tool vocabulary cannot be written as a Python string.");
  const vocabulary = Buffer.from([
    "# ruff: noqa: E501",
    '"""What the scene tool checks a new scene against: the Studio\'s own tables, written by ui/build.mjs. Do not edit."""',
    "",
    "import json",
    "",
    `VOCABULARY = json.loads(r"""${vocabularyJson}""")`,
    "",
  ].join("\n"), "utf8");
  const vocabularyPath = resolve(root, "../agent_tools/vocabulary.py");
  if (check) {
    if (!vocabulary.equals(await readFile(vocabularyPath))) throw new Error("agent_tools/vocabulary.py is stale; run npm run build.");
  } else {
    await writeFile(vocabularyPath, vocabulary);
  }
  console.log(`${check ? "Verified" : "Built"} vocabulary.py: ${vocabulary.length} bytes; sha256:${digest(vocabulary)}`);
} finally {
  await rm(temporary, { recursive: true, force: true });
}
