import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "vite";
import solid from "vite-plugin-solid";
// Test caches stay in a disposable folder, never inside node_modules.
export default defineConfig({ plugins: [solid()], cacheDir: join(tmpdir(), "branespace-ha-tile-vite"), resolve: { dedupe: ["solid-js"] } });
