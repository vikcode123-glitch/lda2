from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.dependencies import get_workspace_service


router = APIRouter(
    prefix="/api/workspace",
    tags=["workspace"],
)


class FileWriteRequest(BaseModel):
    path: str
    content: str


@router.get("/read")
def read_file(
    path: str,
    service=Depends(get_workspace_service),
):
    return service.read(path)


@router.post("/write")
def write_file(
    body: FileWriteRequest,
    service=Depends(get_workspace_service),
):
    return service.write(
        body.path,
        body.content,
    )


@router.get("/files")
def list_files(
    path: str = "workspace",
    service=Depends(get_workspace_service),
):
    return service.list_files(path)