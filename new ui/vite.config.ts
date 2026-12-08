import path from "path";
import { fileURLToPath } from "url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss(), viteSingleFile()],
  server: {
    port: 3000,
    strictPort: false,
    host: true,
    // Allow sandboxed remote preview hosts (e.g. *.e2b.app) in addition to localhost.
    allowedHosts: [".e2b.app", "localhost", "127.0.0.1"],
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  preview: {
    port: 3000,
  },
  resolve: {
    // CSG and loaders must share the exact Three.js module instance.
    dedupe: ['three'],
    alias: {
      // Use the package's ESM entry in Vitest as well as the browser build;
      // its CJS main otherwise loads a second copy of Three.js in tests.
      "three-bvh-csg": path.resolve(__dirname, "node_modules/three-bvh-csg/src/index.js"),
      "@": path.resolve(__dirname, "src"),
      "@kb": path.resolve(__dirname, "../data/knowledge"),
    },
  },
});
