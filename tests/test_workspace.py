import pytest

from app.services.workspace_service import (
    WorkspaceService
)


def test_allowed_file(tmp_path):
    service = WorkspaceService({
        tmp_path: ["read", "write"]
    })

    path = tmp_path / "test.txt"

    service.write(path, "Hello")

    assert service.read(path)["content"] == "Hello"


def test_outside_folder(tmp_path):
    allowed = tmp_path / "allowed"
    allowed.mkdir()

    service = WorkspaceService({
        allowed: ["read", "write"]
    })

    with pytest.raises(PermissionError):
        service.read(
            allowed / ".." / "private.txt"
        )


def test_read_only_folder(tmp_path):
    service = WorkspaceService({
        tmp_path: ["read"]
    })

    with pytest.raises(PermissionError):
        service.write(
            tmp_path / "test.txt",
            "Not allowed",
        )


def test_nested_permissions(tmp_path):
    reference = tmp_path / "reference"
    reference.mkdir()

    service = WorkspaceService({
        tmp_path: ["read", "write"],
        reference: ["read"],
    })

    with pytest.raises(PermissionError):
        service.write(
            reference / "test.txt",
            "Not allowed",
        )