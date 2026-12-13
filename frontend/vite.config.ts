import path from "node:path";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { viteStaticCopy } from "vite-plugin-static-copy";

// CesiumJS loads its workers, assets and widget CSS at runtime from CESIUM_BASE_URL.
const cesiumSource = "node_modules/cesium/Build/Cesium";
const cesiumBaseUrl = "cesium";

export default defineConfig({
  define: {
    CESIUM_BASE_URL: JSON.stringify(`/${cesiumBaseUrl}`),
  },
  resolve: {
    alias: { "@": path.resolve(import.meta.dirname, "src") },
  },
  plugins: [
    react(),
    tailwindcss(),
    viteStaticCopy({
      targets: [
        { src: `${cesiumSource}/ThirdParty`, dest: cesiumBaseUrl },
        { src: `${cesiumSource}/Workers`, dest: cesiumBaseUrl },
        { src: `${cesiumSource}/Assets`, dest: cesiumBaseUrl },
        { src: `${cesiumSource}/Widgets`, dest: cesiumBaseUrl },
        // Apache-2.0: ship CesiumJS's license (and its third-party list) with the build.
        { src: "node_modules/cesium/LICENSE.md", dest: cesiumBaseUrl },
        { src: "node_modules/cesium/ThirdParty.json", dest: cesiumBaseUrl },
      ],
    }),
  ],
  // Use 127.0.0.1, not "localhost": on Windows, Node may resolve localhost to IPv6 (::1)
  // only, and browsers or the backend on IPv4 then get "connection refused".
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      // tusd, for resumable uploads. The Host header is kept (the string shorthand would
      // rewrite it), so the upload URLs tusd returns point back at this server.
      "/files": { target: "http://127.0.0.1:1080", changeOrigin: false },
    },
  },
  preview: {
    host: "127.0.0.1",
  },
});
