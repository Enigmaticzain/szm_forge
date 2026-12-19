import path from "path";
import { fileURLToPath } from "url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";
import { szmBuildIdentity } from "./build-identity";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss(), viteSingleFile(), szmBuildIdentity(__dirname)],
  server: {
    port: 3000,
    strictPort: false,
    host: true,
    // Allow sandboxed remote preview hosts (e.g. *.e2b.app) in addition to localhost.
    allowedHosts: [".e2b.app", "localhost", "127.0.0.1"],
    proxy: {
      // Match the packaged web backend's /api/cad/* → /cad/* route in development.
      "/api/cad/": {
        target: "http://127.0.0.1:8010",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
      "/api/sketch": {
        target: "http://127.0.0.1:8010",
        changeOrigin: true,
      },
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
    alias: {
      "@": path.resolve(__dirname, "src"),
      "@kb": path.resolve(__dirname, "../data/knowledge"),
    },
  },
});
