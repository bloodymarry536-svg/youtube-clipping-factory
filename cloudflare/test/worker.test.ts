import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { env } from "cloudflare:workers";
import worker from "../src/index";
import type { Env as WorkerEnv } from "../src/index";

const ADMIN = "Bearer test-only-secret";
const testEnv = env as unknown as WorkerEnv;
const RIGHTS = {
  download: true,
  edit: true,
  reupload: true,
  monetize: true,
};

function request(path: string, init: RequestInit = {}) {
  return worker.fetch(
    new Request(`https://gta-next.test${path}`, init),
    testEnv,
  );
}

function postJob(overrides: Record<string, unknown> = {}) {
  return request("/api/jobs", {
    method: "POST",
    headers: {
      Authorization: ADMIN,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      source_url: "https://creator.example/video/123",
      creator_name: "Rights Holder",
      rights_evidence: "permission-email-123",
      permissions: RIGHTS,
      ...overrides,
    }),
  });
}

beforeAll(async () => {
  await testEnv.DB.prepare(`CREATE TABLE IF NOT EXISTS jobs (
      id TEXT PRIMARY KEY,
      source_url TEXT NOT NULL UNIQUE,
      creator_name TEXT NOT NULL,
      rights_evidence TEXT NOT NULL,
      permission_download INTEGER NOT NULL CHECK (permission_download IN (0, 1)),
      permission_edit INTEGER NOT NULL CHECK (permission_edit IN (0, 1)),
      permission_reupload INTEGER NOT NULL CHECK (permission_reupload IN (0, 1)),
      permission_monetize INTEGER NOT NULL CHECK (permission_monetize IN (0, 1)),
      status TEXT NOT NULL CHECK (status IN ('awaiting_source', 'queued', 'processing', 'review', 'approved', 'rejected', 'failed')),
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    )`).run();
  await testEnv.DB.prepare("CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC)").run();
  await testEnv.DB.prepare("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)").run();
});

beforeEach(async () => {
  await testEnv.DB.prepare("DELETE FROM jobs").run();
});

describe("GTA NEXT control-plane API", () => {
  it("exposes a minimal public health endpoint", async () => {
    const response = await request("/health");
    expect(response.status).toBe(200);
    await expect(response.json()).resolves.toMatchObject({
      ok: true,
      service: "gta-next-control-plane",
      media_processing: false,
    });
  });

  it("rejects missing and incorrect admin tokens", async () => {
    expect((await request("/api/jobs")).status).toBe(401);
    expect((await request("/api/jobs", {
      headers: { Authorization: "Bearer wrong-token" },
    })).status).toBe(401);
  });

  it("rejects a POST without authentication before parsing its body", async () => {
    const response = await request("/api/jobs", {
      method: "POST",
      body: "not-json",
    });
    expect(response.status).toBe(401);
  });

  it("rejects malformed JSON", async () => {
    const response = await request("/api/jobs", {
      method: "POST",
      headers: { Authorization: ADMIN, "Content-Type": "application/json" },
      body: "{",
    });
    expect(response.status).toBe(400);
    await expect(response.json()).resolves.toMatchObject({ error: "invalid_json" });
  });

  it("rejects JSON values that are not objects", async () => {
    const response = await request("/api/jobs", {
      method: "POST",
      headers: { Authorization: ADMIN, "Content-Type": "application/json" },
      body: "null",
    });
    expect(response.status).toBe(400);
    await expect(response.json()).resolves.toMatchObject({ error: "invalid_source_url" });
  });

  it("rejects oversized request bodies", async () => {
    const response = await request("/api/jobs", {
      method: "POST",
      headers: { Authorization: ADMIN, "Content-Type": "application/json" },
      body: "x".repeat(8193),
    });
    expect(response.status).toBe(413);
  });

  it("rejects non-HTTPS and credential-bearing source URLs", async () => {
    const insecure = await postJob({ source_url: "http://creator.example/video/1" });
    expect(insecure.status).toBe(400);
    await expect(insecure.json()).resolves.toMatchObject({ error: "safe_https_url_required" });

    const credentialed = await postJob({ source_url: "https://user:pass@creator.example/video/1" });
    expect(credentialed.status).toBe(400);
  });

  it("requires all four explicit rights permissions", async () => {
    const response = await postJob({
      permissions: { download: true, edit: true, reupload: true, monetize: false },
    });
    expect(response.status).toBe(403);
    await expect(response.json()).resolves.toMatchObject({
      error: "all_four_rights_permissions_must_be_confirmed",
    });
  });

  it("requires creator and evidence metadata", async () => {
    const response = await postJob({ rights_evidence: "" });
    expect(response.status).toBe(400);
  });

  it("creates metadata-only jobs in awaiting_source state", async () => {
    const response = await postJob();
    expect(response.status).toBe(201);
    const created = await response.json() as { id: string; status: string; message: string };
    expect(created.id).toMatch(/^[0-9a-f-]{36}$/i);
    expect(created.status).toBe("awaiting_source");
    expect(created.message).toContain("No media was downloaded or processed");

    const lookup = await request(`/api/jobs/${created.id}`, {
      headers: { Authorization: ADMIN },
    });
    expect(lookup.status).toBe(200);
    await expect(lookup.json()).resolves.toMatchObject({
      job: {
        id: created.id,
        status: "awaiting_source",
        permissions: { download: true, edit: true, reupload: true, monetize: true },
      },
    });
  });

  it("rejects duplicate source URLs", async () => {
    expect((await postJob()).status).toBe(201);
    const duplicate = await postJob();
    expect(duplicate.status).toBe(409);
    await expect(duplicate.json()).resolves.toMatchObject({ error: "job_already_exists" });
  });

  it("does not report a database failure as a duplicate", async () => {
    await testEnv.DB.prepare(`CREATE TRIGGER reject_insert BEFORE INSERT ON jobs
      BEGIN SELECT RAISE(FAIL, 'test database failure'); END`).run();
    try {
      const response = await postJob();
      expect(response.status).toBe(500);
      await expect(response.json()).resolves.toMatchObject({ error: "internal_error" });
    } finally {
      await testEnv.DB.prepare("DROP TRIGGER reject_insert").run();
    }
  });

  it("clamps list limits and returns only metadata", async () => {
    await postJob();
    const response = await request("/api/jobs?limit=999999", {
      headers: { Authorization: ADMIN },
    });
    expect(response.status).toBe(200);
    const body = await response.json() as { jobs: Array<Record<string, unknown>> };
    expect(body.jobs).toHaveLength(1);
    expect(body.jobs[0]).not.toHaveProperty("video");
    expect(body.jobs[0]).not.toHaveProperty("transcript");
  });

  it("returns 404 for unknown routes and missing jobs", async () => {
    expect((await request("/api/unknown", { headers: { Authorization: ADMIN } })).status).toBe(404);
    expect((await request("/api/jobs/00000000-0000-4000-8000-000000000000", {
      headers: { Authorization: ADMIN },
    })).status).toBe(404);
  });

  it("does not grant CORS access to an unapproved origin", async () => {
    const response = await request("/api/jobs", {
      headers: {
        Authorization: ADMIN,
        Origin: "https://attacker.example",
      },
    });
    expect(response.headers.get("access-control-allow-origin")).toBeNull();
  });

  it("grants CORS only to the configured origin", async () => {
    const response = await request("/api/jobs", {
      headers: {
        Authorization: ADMIN,
        Origin: "https://dashboard.example.test",
      },
    });
    expect(response.headers.get("access-control-allow-origin")).toBe("https://dashboard.example.test");
  });

  it("allows preflight only for the configured dashboard origin", async () => {
    const allowed = await request("/api/jobs", {
      method: "OPTIONS",
      headers: {
        Origin: "https://dashboard.example.test",
        "Access-Control-Request-Method": "POST",
      },
    });
    expect(allowed.status).toBe(204);
    expect(allowed.headers.get("access-control-allow-origin")).toBe("https://dashboard.example.test");
    expect(allowed.headers.get("access-control-allow-methods")).toContain("POST");

    const denied = await request("/api/jobs", {
      method: "OPTIONS",
      headers: {
        Origin: "https://attacker.example",
        "Access-Control-Request-Method": "POST",
      },
    });
    expect(denied.status).toBe(204);
    expect(denied.headers.get("access-control-allow-origin")).toBeNull();
  });

  it("rejects malformed source URLs", async () => {
    const response = await postJob({ source_url: "not-a-url" });
    expect(response.status).toBe(400);
    await expect(response.json()).resolves.toMatchObject({ error: "invalid_source_url" });
  });

  it("rejects unsupported HTTP methods", async () => {
    const response = await request("/api/jobs", {
      method: "DELETE",
      headers: { Authorization: ADMIN },
    });
    expect(response.status).toBe(404);
  });
});
