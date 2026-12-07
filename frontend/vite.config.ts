import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// VITE_BASE debe ser "/NOMBRE-DEL-REPO/" al publicar en GitHub Pages (el workflow lo configura).
export default defineConfig({
  base: process.env.VITE_BASE || "./",
  plugins: [react()],
  build: { chunkSizeWarningLimit: 700, rollupOptions: { output: { manualChunks: { charts: ["recharts"], graph: ["cytoscape"], react: ["react", "react-dom", "react-router-dom"] } } } },
});
