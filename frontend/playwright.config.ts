import { defineConfig } from "@playwright/test";
// Browser journeys against a REAL running stack (Supabase project + backend + frontend). Not run by the author.
export default defineConfig({ testDir: "e2e", timeout: 90_000, workers: 1, use: { baseURL: process.env.E2E_BASE_URL || "http://localhost:3000", trace: "retain-on-failure" } });
