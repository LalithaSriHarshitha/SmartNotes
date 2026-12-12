import path from "node:path";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

// `npm run build` writes the site into ../static, which FastAPI serves, so
// `python run.py` works without Node. `npm run dev` serves it on :5173 and
// sends API calls to the Python server on :8000.
const backend = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "./src") } },
  build: { outDir: "../static", emptyOutDir: true },
  server: {
    proxy: {
      "/api": backend,
      "/classify": backend,
      "/health": backend,
    },
  },
});
