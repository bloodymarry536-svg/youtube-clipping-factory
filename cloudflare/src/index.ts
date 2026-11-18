export interface Env {
  DB: D1Database;
  ADMIN_TOKEN: string;
  ALLOWED_ORIGIN?: string;
}

interface JobRow {
  id: string;
  source_url: string;
  creator_name: string;
  rights_evidence: string;
  permission_download: number;
  permission_edit: number;
  permission_reupload: number;
  permission_monetize: number;
  status: string;
  created_at: string;
  updated_at: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

const json = (data: unknown, status = 200, origin = "") =>
  new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
      ...(origin ? { "access-control-allow-origin": origin, "vary": "Origin" } : {}),
    },
  });

function allowedOrigin(request: Request, env: Env): string {
  const origin = request.headers.get("Origin") || "";
  return env.ALLOWED_ORIGIN && origin === env.ALLOWED_ORIGIN ? origin : "";
}

function authorized(request: Request, env: Env): boolean {
  const supplied = request.headers.get("Authorization") || "";
  const expected = `Bearer ${env.ADMIN_TOKEN || ""}`;
  if (!env.ADMIN_TOKEN || supplied.length !== expected.length) return false;
  let diff = 0;
  for (let i = 0; i < expected.length; i++) diff |= supplied.charCodeAt(i) ^ expected.charCodeAt(i);
  return diff === 0;
}

function safeJob(row: JobRow) {
  return {
    id: row.id,
    source_url: row.source_url,
    creator_name: row.creator_name,
    rights_evidence: row.rights_evidence,
    permissions: {
      download: Boolean(row.permission_download),
      edit: Boolean(row.permission_edit),
      reupload: Boolean(row.permission_reupload),
      monetize: Boolean(row.permission_monetize),
    },
    status: row.status,
    created_at: row.created_at,
    updated_at: row.updated_at,
  };
}


async function handle(request: Request, env: Env): Promise<Response> {
  const origin = allowedOrigin(request, env);
  const url = new URL(request.url);
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: {
      "access-control-allow-methods": "GET,POST,OPTIONS",
      "access-control-allow-headers": "Authorization,Content-Type",
      "access-control-max-age": "600",
      ...(origin ? { "access-control-allow-origin": origin, "vary": "Origin" } : {}),
    }});
  }

  if (url.pathname === "/health" && request.method === "GET") {
    return json({ ok: true, service: "gta-next-control-plane", media_processing: false }, 200, origin);
  }

  if (!authorized(request, env)) return json({ error: "unauthorized" }, 401, origin);
  if (!env.DB) return json({ error: "database_not_configured" }, 503, origin);

  if (url.pathname === "/api/jobs" && request.method === "GET") {
    const requestedLimit = Number(url.searchParams.get("limit") || 25);
    const limit = Number.isFinite(requestedLimit)
      ? Math.min(Math.max(Math.trunc(requestedLimit), 1), 100)
      : 25;
    const result = await env.DB.prepare(
      "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?"
    ).bind(limit).all<JobRow>();
    return json({ jobs: (result.results || []).map(safeJob) }, 200, origin);
  }

  if (url.pathname === "/api/jobs" && request.method === "POST") {
    let rawBody: string;
    try { rawBody = await request.text(); } catch { return json({ error: "invalid_body" }, 400, origin); }
    if (new TextEncoder().encode(rawBody).byteLength > 8192)
      return json({ error: "payload_too_large" }, 413, origin);
    let body: unknown;
    try { body = JSON.parse(rawBody); } catch { return json({ error: "invalid_json" }, 400, origin); }
    const payload = isRecord(body) ? body : null;
    const sourceUrl = typeof payload?.source_url === "string" ? payload.source_url.trim() : "";
    const creator = typeof payload?.creator_name === "string" ? payload.creator_name.trim() : "";
    const evidence = typeof payload?.rights_evidence === "string" ? payload.rights_evidence.trim() : "";
    let parsed: URL;
    try { parsed = new URL(sourceUrl); } catch { return json({ error: "invalid_source_url" }, 400, origin); }
    if (parsed.protocol !== "https:" || parsed.username || parsed.password)
      return json({ error: "safe_https_url_required" }, 400, origin);
    if (!creator || creator.length > 160 || !evidence || evidence.length > 1000)
      return json({ error: "creator_and_rights_evidence_required" }, 400, origin);
    const permissions = payload?.permissions;
    if (!isRecord(permissions) || permissions.download !== true || permissions.edit !== true
      || permissions.reupload !== true || permissions.monetize !== true)
      return json({ error: "all_four_rights_permissions_must_be_confirmed" }, 403, origin);

    const now = new Date().toISOString();
    const id = crypto.randomUUID();
    const inserted = await env.DB.prepare(`INSERT INTO jobs
      (id, source_url, creator_name, rights_evidence, permission_download, permission_edit,
       permission_reupload, permission_monetize, status, created_at, updated_at)
      VALUES (?, ?, ?, ?, 1, 1, 1, 1, 'awaiting_source', ?, ?)
      ON CONFLICT(source_url) DO NOTHING`
    ).bind(id, sourceUrl, creator, evidence, now, now).run();
    if (inserted.meta.changes === 0) return json({ error: "job_already_exists" }, 409, origin);
    return json({ id, status: "awaiting_source", message: "Metadata recorded. No media was downloaded or processed." }, 201, origin);
  }

  const match = url.pathname.match(/^\/api\/jobs\/([0-9a-f-]{36})$/i);
  if (match && request.method === "GET") {
    const row = await env.DB.prepare("SELECT * FROM jobs WHERE id = ?").bind(match[1]).first<JobRow>();
    return row ? json({ job: safeJob(row) }, 200, origin) : json({ error: "not_found" }, 404, origin);
  }

  return json({ error: "not_found" }, 404, origin);
}

export default {
  fetch(request: Request, env: Env): Promise<Response> {
    return handle(request, env).catch(() => json({ error: "internal_error" }, 500));
  },
};
