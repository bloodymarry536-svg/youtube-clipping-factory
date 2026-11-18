import { cloudflareTest } from "@cloudflare/vitest-plugin";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [
    cloudflareTest({
      main: "./src/index.ts",
      miniflare: {
        compatibilityDate: "2026-11-17",
        d1Databases: {
          DB: "gta-next-test-database",
        },
        bindings: {
          ADMIN_TOKEN: "test-only-secret",
          ALLOWED_ORIGIN: "https://dashboard.example.test",
        },
      },
    }),
  ],
  test: {
    include: ["test/**/*.test.ts"],
    testTimeout: 10_000,
    hookTimeout: 10_000,
  },
});
