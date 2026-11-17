interface Env {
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


function dashboardResponse(): Response {
  const html = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GTA NEXT — Control Desk</title>
<style>
:root{color-scheme:dark;font-family:system-ui,sans-serif;background:#101114;color:#f2f2f2}
body{max-width:900px;margin:32px auto;padding:0 16px}h1{margin-bottom:4px}p,.muted{color:#a9abb3}
section{background:#1b1d22;border:1px solid #343740;border-radius:12px;padding:18px;margin:18px 0}
input{box-sizing:border-box;width:100%;padding:11px;margin:6px 0 12px;border-radius:7px;border:1px solid #50535d;background:#111318;color:white}
button{padding:10px 16px;border:0;border-radius:7px;background:#e9e9e9;color:#111;font-weight:700;cursor:pointer}
label{display:inline-flex;gap:7px;align-items:center;margin:7px 14px 7px 0}.rights input{width:auto;margin:0}
.job{border-top:1px solid #383b43;padding:12px 0;overflow-wrap:anywhere}.status{color:#a9e6b1}
#message{min-height:24px;color:#f2c879}small{color:#a9abb3}
</style></head><body>
<h1>GTA NEXT Control Desk</h1><p>Metadata and review queue only. This service does not download, edit, or publish video.</p>
<section><h2>Admin access</h2><label for="token">Admin token</label><input id="token" type="password" autocomplete="off" placeholder="Enter your admin token (kept in memory only)">
<button id="connect">Connect</button> <button id="logout" type="button">Disconnect</button><p id="message" role="status"></p></section>
<section id="create" hidden><h2>Register authorised source</h2>
<label for="source">HTTPS source URL</label><input id="source" type="url" placeholder="https://..." required>
<label for="creator">Creator / rights holder</label><input id="creator" maxlength="160">
<label for="evidence">Permission evidence reference (e.g. email/thread reference)</label><input id="evidence" maxlength="1000">
<div class="rights"><strong>Confirm all permissions:</strong><br>
<label><input type="checkbox" id="p1"> Receive/download</label>
<label><input type="checkbox" id="p2"> Edit</label>
<label><input type="checkbox" id="p3"> Re-upload</label>
<label><input type="checkbox" id="p4"> Monetize</label></div>
<button id="submit">Register metadata only</button><small>Registration does not prove copyright clearance. Check publisher, music, mods, overlays and third-party assets separately.</small>
</section>
<section id="queue" hidden><h2>Jobs</h2><button id="refresh">Refresh</button><div id="jobs"></div></section>
<script>
let adminToken="";
const el=id=>document.getElementById(id);
const say=t=>el("message").textContent=t;
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
async function api(path,options={}){const r=await fetch(path,{...options,headers:{"Authorization":"Bearer "+adminToken,"Content-Type":"application/json",...(options.headers||{})}});const data=await r.json().catch(()=>({error:"invalid_response"}));if(!r.ok)throw new Error(data.error||("HTTP "+r.status));return data}
async function load(){try{const d=await api("/api/jobs");el("jobs").innerHTML=d.jobs.length?d.jobs.map(j=>'<div class="job"><strong>'+esc(j.status)+'</strong> · '+esc(j.creator_name)+'<br><small>'+esc(j.id)+'</small><br>'+esc(j.source_url)+'</div>').join(""):"<p>No jobs registered yet.</p>";}catch(e){say(e.message)}}
el("connect").onclick=async()=>{adminToken=el("token").value.trim();try{await api("/api/jobs");el("create").hidden=false;el("queue").hidden=false;say("Connected. Token is held in memory only.");await load()}catch(e){adminToken="";say("Could not connect: "+e.message)}};
el("logout").onclick=()=>{adminToken="";el("token").value="";el("create").hidden=true;el("queue").hidden=true;el("jobs").textContent="";say("Disconnected.")};
el("refresh").onclick=load;
el("submit").onclick=async()=>{try{const permissions={download:el("p1").checked,edit:el("p2").checked,reupload:el("p3").checked,monetize:el("p4").checked};const d=await api("/api/jobs",{method:"POST",body:JSON.stringify({source_url:el("source").value,creator_name:el("creator").value,rights_evidence:el("evidence").value,permissions})});say("Registered "+d.id+" — awaiting authorised source. No media was processed.");await load()}catch(e){say("Could not register: "+e.message)}};
</script></body></html>`;
  return new Response(html, { headers: {
    "content-type": "text/html; charset=utf-8",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "content-security-policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
  }});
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
  if (url.pathname === "/" && request.method === "GET") return dashboardResponse();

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
    let body: any;
    try { body = JSON.parse(rawBody); } catch { return json({ error: "invalid_json" }, 400, origin); }
    const sourceUrl = typeof body?.source_url === "string" ? body.source_url.trim() : "";
    const creator = typeof body?.creator_name === "string" ? body.creator_name.trim() : "";
    const evidence = typeof body?.rights_evidence === "string" ? body.rights_evidence.trim() : "";
    let parsed: URL;
    try { parsed = new URL(sourceUrl); } catch { return json({ error: "invalid_source_url" }, 400, origin); }
    if (parsed.protocol !== "https:" || parsed.username || parsed.password)
      return json({ error: "safe_https_url_required" }, 400, origin);
    if (!creator || creator.length > 160 || !evidence || evidence.length > 1000)
      return json({ error: "creator_and_rights_evidence_required" }, 400, origin);
    const p = body?.permissions;
    if (!p || p.download !== true || p.edit !== true || p.reupload !== true || p.monetize !== true)
      return json({ error: "all_four_rights_permissions_must_be_confirmed" }, 403, origin);

    const now = new Date().toISOString();
    const id = crypto.randomUUID();
    try {
      await env.DB.prepare(`INSERT INTO jobs
        (id, source_url, creator_name, rights_evidence, permission_download, permission_edit,
         permission_reupload, permission_monetize, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, 1, 1, 1, 1, 'awaiting_source', ?, ?)`
      ).bind(id, sourceUrl, creator, evidence, now, now).run();
    } catch {
      return json({ error: "job_already_exists_or_database_constraint_failed" }, 409, origin);
    }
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
