import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import solid from "vite-plugin-solid";

export default defineConfig({
  plugins: [solid()],
  resolve: {
    dedupe: ["solid-js"],
    alias: [
      { find: /^@brane-uikit$/, replacement: fileURLToPath(new URL("./vendor/brane_uikit/entry/index.ts", import.meta.url)) },
      { find: /^@brane-uikit\/styles\.css$/, replacement: fileURLToPath(new URL("./vendor/brane_uikit/entry/styles.css", import.meta.url)) },
    ],
  },
});
