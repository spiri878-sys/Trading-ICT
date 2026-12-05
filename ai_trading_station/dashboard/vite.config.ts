import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// dev: the local service runs on 127.0.0.1:8765; the build is served by the service itself
export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", proxy: { "/api": "http://127.0.0.1:8765" } },
  test: { environment: "node" },
});
