from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class Scene(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    title: str
    script: str
    durationSec: int
    imageAsset: Optional[str] = None
    clipAsset: Optional[str] = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    title: str
    status: str
    scenes: List[Scene]
    createdAt: str
    updatedAt: str


class CreateProjectInput(BaseModel):
    title: str = Field(..., min_length=1)


class UpdateProjectInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    title: str
    status: str
    scenes: List[Scene]
    createdAt: str
    updatedAt: str


class CreateJobInput(BaseModel):
    projectId: str
    sceneId: Optional[str] = None


class JobError(BaseModel):
    code: str
    message: str


class JobResult(BaseModel):
    assetUrl: Optional[str] = None


class JobOut(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    type: str
    projectId: str
    sceneId: Optional[str] = None
    status: str
    progress: int
    result: Optional[JobResult] = None
    error: Optional[JobError] = None
    attempts: int
    createdAt: str
    updatedAt: str
