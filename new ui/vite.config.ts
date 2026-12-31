import path from "path";
import { fileURLToPath } from "url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";
import { szmBuildIdentity } from "./build-identity";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Server-side proxy targets are configurable independently. In particular,
// auth is served by ai_service/main.py (8001), while the external engine
// bridge and CAD kernel use different ports. Never expose these targets to the
// browser; the Vite server proxies same-origin /api requests.
const apiProxyTarget = process.env.VITE_FORGE_API_PROXY ?? "http://127.0.0.1:8000";
const authProxyTarget = process.env.VITE_FORGE_AUTH_PROXY ?? "http://127.0.0.1:8001";
const aiProxyTarget = process.env.VITE_FORGE_AI_PROXY ?? "http://127.0.0.1:8001";
const cadProxyTarget = process.env.VITE_FORGE_CAD_PROXY ?? "http://127.0.0.1:8010";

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
      // Keep the more specific auth route ahead of the general API proxy.
      // The auth router is mounted at /auth, not /api/auth.
      "/api/auth/": {
        target: authProxyTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
      // GraphRAG, causal reasoning and LLM status are served by the Python AI
      // service, not by the general C++ bridge on :8000.
      "/api/graphrag/": {
        target: aiProxyTarget,
        changeOrigin: true,
      },
      "/api/reason": {
        target: aiProxyTarget,
        changeOrigin: true,
      },
      "/api/llm/": {
        target: aiProxyTarget,
        changeOrigin: true,
      },
      // Match the packaged web backend's /api/cad/* → /cad/* route in development.
      "/api/cad/": {
        target: cadProxyTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
      "/api/sketch": {
        target: cadProxyTarget,
        changeOrigin: true,
      },
      "/api": {
        target: apiProxyTarget,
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
