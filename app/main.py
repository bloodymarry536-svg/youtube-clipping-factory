from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import secrets
import hashlib

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates

from .config import settings
from .db import add_activity_markers, authenticate_live_publisher, create_job, create_motion_graphics_job, create_live_session, get_job, init_db, list_jobs, list_live_sessions, retry_job, set_live_session_stream_key

security = HTTPBasic(auto_error=False)
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

def auth(credentials: HTTPBasicCredentials | None = Depends(security)):
    if not settings.app_username or not settings.app_password:
        if settings.allow_insecure_local:
            return True
        raise HTTPException(503, "Dashboard authentication is not configured. Set APP_USERNAME and APP_PASSWORD.")
    if not credentials:
        raise HTTPException(status_code=401, headers={"WWW-Authenticate": "Basic"})
    ok_user = secrets.compare_digest(credentials.username, settings.app_username)
    ok_pass = secrets.compare_digest(credentials.password, settings.app_password)
    if not (ok_user and ok_pass):
        raise HTTPException(status_code=401, headers={"WWW-Authenticate": "Basic"})
    return True

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title=settings.app_name, lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, _=Depends(auth)):
    jobs = list_jobs()
    return templates.TemplateResponse(request=request, name="index.html", context={
        "app_name": settings.app_name, "jobs": jobs,
        "queued": sum(j["status"] == "queued" for j in jobs),
        "processing": sum(j["status"] == "processing" for j in jobs),
        "live_sessions": list_live_sessions(),
        "public_rtmp_url": settings.public_rtmp_url,
    })

def validate_source_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(400, "Please enter a valid http or https video URL.")
    if parsed.hostname not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        raise HTTPException(400, "This MVP currently accepts YouTube URLs only.")
    return url.strip()


def identify_youtube_video_id(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or host not in {
        "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtube-nocookie.com"
    }:
        raise HTTPException(400, "Please enter a valid YouTube livestream or replay URL.")
    video_id = ""
    if host == "youtu.be":
        video_id = parsed.path.strip("/").split("/")[0]
    elif parsed.path == "/watch":
        video_id = parse_qs(parsed.query).get("v", [""])[0]
    else:
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) >= 2 and parts[0] in {"live", "embed", "shorts"}:
            video_id = parts[1]
    if not video_id or len(video_id) > 20 or not all(ch.isalnum() or ch in "_-" for ch in video_id):
        raise HTTPException(400, "Could not identify a YouTube video ID in that URL.")
    return video_id


@app.post("/live-sessions")
def register_live_session(
    youtube_url: str = Form(...),
    creator_name: str = Form(...),
    evidence_reference: str = Form(...),
    ingest_mode: str = Form("youtube_url_only"),
    permission_capture: bool = Form(False),
    permission_edit: bool = Form(False),
    permission_reupload: bool = Form(False),
    permission_monetize: bool = Form(False),
    _=Depends(auth),
):
    video_id = identify_youtube_video_id(youtube_url)
    if ingest_mode not in {"youtube_url_only", "obs_parallel"}:
        raise HTTPException(400, "Choose YouTube URL identification or OBS parallel feed.")
    if not creator_name.strip() or not evidence_reference.strip():
        raise HTTPException(400, "Enter the creator name and written permission reference.")
    if not all((permission_capture, permission_edit, permission_reupload, permission_monetize)):
        raise HTTPException(400, "Confirm capture/receiving, editing, re-upload and monetisation permissions.")
    session = create_live_session(
        youtube_url.strip(), video_id, creator_name, evidence_reference, ingest_mode
    )
    return RedirectResponse(url=f"/?live_session={session['id']}", status_code=303)



@app.post("/live-sessions/{session_id}/obs-credentials", response_class=HTMLResponse)
def issue_obs_credentials(request: Request, session_id: int, _=Depends(auth)):
    session = next((s for s in list_live_sessions() if s["id"] == session_id), None)
    if not session:
        raise HTTPException(404, "Livestream session not found.")
    if session["ingest_mode"] != "obs_parallel":
        raise HTTPException(409, "OBS credentials are available only for OBS parallel-feed sessions.")
    if session.get("stream_key_hash"):
        raise HTTPException(409, "OBS credentials were already issued. Revoke and rotate them before issuing another key.")
    stream_key = secrets.token_urlsafe(32)
    ingest_path = f"live/{session_id}"
    if not set_live_session_stream_key(session_id, ingest_path, hashlib.sha256(stream_key.encode()).hexdigest()):
        raise HTTPException(409, "Could not issue OBS credentials.")
    return templates.TemplateResponse(request=request, name="obs_credentials.html", context={
        "app_name": settings.app_name,
        "session_id": session_id,
        "ingest_path": ingest_path,
        "stream_key": stream_key,
        "public_rtmp_url": settings.public_rtmp_url,
    })


@app.post("/internal/mediamtx-auth")
async def mediamtx_auth(request: Request):
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid MediaMTX auth payload.")
    if payload.get("action") != "publish" or payload.get("protocol") != "rtmp":
        raise HTTPException(403, "Only authenticated RTMP publishing is enabled.")
    ingest_path = str(payload.get("path", ""))
    password = str(payload.get("password", ""))
    if not ingest_path.startswith("live/") or not password:
        raise HTTPException(403, "Publishing credentials are required.")
    key_hash = hashlib.sha256(password.encode()).hexdigest()
    if not authenticate_live_publisher(ingest_path, key_hash):
        raise HTTPException(403, "Invalid or revoked stream key.")
    return {"status": "ok"}

@app.get("/api/live-sessions")
def api_live_sessions(_=Depends(auth)):
    return list_live_sessions()

@app.post("/jobs")
def submit_job(
    source_url: str = Form(...),
    creator_name: str = Form(...),
    evidence_reference: str = Form(...),
    permission_download: bool = Form(False),
    permission_edit: bool = Form(False),
    permission_reupload: bool = Form(False),
    permission_monetize: bool = Form(False),
    _=Depends(auth),
):
    url = validate_source_url(source_url)
    if not creator_name.strip() or not evidence_reference.strip():
        raise HTTPException(400, "Enter the creator name and a reference to the written permission.")
    if not all((permission_download, permission_edit, permission_reupload, permission_monetize)):
        raise HTTPException(400, "All four permission scopes must be confirmed before adding this source.")
    clearance = {
        "creator_name": creator_name,
        "evidence_reference": evidence_reference,
        "permission_download": permission_download,
        "permission_edit": permission_edit,
        "permission_reupload": permission_reupload,
        "permission_monetize": permission_monetize,
    }
    job, created = create_job(url, clearance)
    return RedirectResponse(url=f"/?submitted={job['id']}&new={str(created).lower()}", status_code=303)


@app.post("/motion-graphics")
def submit_motion_graphics_job(
    scene_script: str = Form(...),
    _=Depends(auth),
):
    if (
        not scene_script
        or Path(scene_script).name != scene_script
        or not scene_script.lower().endswith(".json")
    ):
        raise HTTPException(400, "Choose a JSON scene filename from the configured scenes directory.")
    scenes_root = Path(settings.creative_scenes_dir).expanduser().resolve()
    candidate = scenes_root / scene_script
    if candidate.is_symlink() or not candidate.is_file():
        raise HTTPException(400, "Scene script must be an existing regular file in the configured scenes directory.")
    resolved = candidate.resolve()
    if scenes_root not in resolved.parents:
        raise HTTPException(400, "Scene script must stay inside the configured scenes directory.")
    script_digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
    try:
        job, created = create_motion_graphics_job(scene_script, script_digest)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return RedirectResponse(url=f"/?submitted={job['id']}&new={str(created).lower()}", status_code=303)

@app.post("/jobs/{job_id}/retry")
def retry(job_id: int, _=Depends(auth)):
    if not retry_job(job_id):
        raise HTTPException(409, "Only failed jobs can be retried.")
    return RedirectResponse("/", status_code=303)

@app.post("/jobs/{job_id}/markers")
def import_markers(job_id: int, timestamps: str = Form(...), _=Depends(auth)):
    if not get_job(job_id):
        raise HTTPException(404, "Job not found.")
    try:
        values = [float(x.strip()) for x in timestamps.split(",") if x.strip()]
    except ValueError as exc:
        raise HTTPException(400, "Use comma-separated timestamps in seconds.") from exc
    count = add_activity_markers(job_id, values)
    return RedirectResponse(f"/?markers={count}", status_code=303)

@app.get("/api/jobs")
def api_jobs(_=Depends(auth)):
    return list_jobs()

@app.get("/api/jobs/{job_id}")
def api_job(job_id: int, _=Depends(auth)):
    job = get_job(job_id)
    if not job:
        raise HTTPException(404, "Job not found.")
    return job
