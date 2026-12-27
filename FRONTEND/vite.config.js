import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  envDir: "..",
  server: {
    host: "127.0.0.1",
    port: 5187,
    strictPort: true,
    fs: { deny: [".env", ".env.*", "*.env", "**/.git/**", "**/storage/**"] },
  },
});
