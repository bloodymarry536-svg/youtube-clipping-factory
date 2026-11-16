from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse
import secrets

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates

from .config import settings
from .db import add_activity_markers, create_job, get_job, init_db, list_jobs, retry_job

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
    })

def validate_source_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(400, "Please enter a valid http or https video URL.")
    if parsed.hostname not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        raise HTTPException(400, "This MVP currently accepts YouTube URLs only.")
    return url.strip()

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
