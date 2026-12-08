import os
import sys
import uuid
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CORE_PY = os.path.join(ROOT_DIR, "packages", "core", "py")
PROVIDER_PY = os.path.join(ROOT_DIR, "packages", "providers", "local", "py")
for path in [CORE_PY, PROVIDER_PY]:
    if path not in sys.path:
        sys.path.append(path)

from paths import ASSETS_DIR  # type: ignore
from project_store import create_project, list_projects, load_project, save_project  # type: ignore
from job_queue import LocalJobQueue  # type: ignore
from models import CreateProjectInput, UpdateProjectInput, CreateJobInput, ProjectOut, JobOut  # type: ignore

app = FastAPI(title="youtube_autotool api")
queue = LocalJobQueue()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")


@app.post("/api/projects")
def api_create_project(payload: CreateProjectInput):
    project_id = str(uuid.uuid4())
    scenes = [
        {
            "id": str(uuid.uuid4()),
            "title": "Intro",
            "script": "Hook the audience with a bold statement.",
            "durationSec": 4,
        },
        {
            "id": str(uuid.uuid4()),
            "title": "Main",
            "script": "Deliver the key points in two beats.",
            "durationSec": 4,
        },
        {
            "id": str(uuid.uuid4()),
            "title": "Outro",
            "script": "Wrap up and invite action.",
            "durationSec": 4,
        },
    ]
    create_project(project_id, payload.title, scenes)
    return {"projectId": project_id}


@app.get("/api/projects", response_model=List[ProjectOut])
def api_list_projects():
    return list_projects()


@app.get("/api/projects/{project_id}", response_model=ProjectOut)
def api_get_project(project_id: str):
    project = load_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@app.put("/api/projects/{project_id}", response_model=ProjectOut)
def api_update_project(project_id: str, payload: UpdateProjectInput):
    if payload.id != project_id:
        raise HTTPException(status_code=400, detail="Project id mismatch")
    existing = load_project(project_id)
    project = payload.model_dump()
    if existing and "jobLog" in existing:
        project["jobLog"] = existing["jobLog"]
    save_project(project)
    return project


def _create_job(job_type: str, payload: CreateJobInput):
    job_id = str(uuid.uuid4())
    job = {
        "id": job_id,
        "type": job_type,
        "projectId": payload.projectId,
        "sceneId": payload.sceneId,
        "status": "queued",
        "progress": 0,
        "result": None,
        "error": None,
        "attempts": 0,
        "createdAt": None,
        "updatedAt": None,
    }
    return queue.enqueue(job)


@app.post("/api/jobs/image", response_model=JobOut)
def api_job_image(payload: CreateJobInput):
    return _create_job("image", payload)


@app.post("/api/jobs/clip", response_model=JobOut)
def api_job_clip(payload: CreateJobInput):
    return _create_job("clip", payload)


@app.post("/api/jobs/render", response_model=JobOut)
def api_job_render(payload: CreateJobInput):
    return _create_job("render", payload)


@app.get("/api/jobs/{job_id}", response_model=JobOut)
def api_get_job(job_id: str):
    job = queue.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/api/jobs", response_model=List[JobOut])
def api_list_jobs():
    return queue.list_jobs()
