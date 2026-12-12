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
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
    },
  },
  server: {
    host: "0.0.0.0",
    port: 3000,
    allowedHosts: [".e2b.app"],
    proxy: {
      // SZM_BACKEND_URL lets the dev server point at an alternate dashboard
      // backend port (e.g. when 8000 is already taken by a native engine run).
      "/api": { target: process.env.SZM_BACKEND_URL ?? "http://127.0.0.1:8000", changeOrigin: true },
      "/socket.io": { target: "http://127.0.0.1:8000", changeOrigin: true, ws: true },
    },
  },
  build: {
    outDir: "dist",
  },
});
