import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Proxy API requests to Flask on :31337 during dev
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:31337",
        changeOrigin: true,
      },
    },
  },
});
