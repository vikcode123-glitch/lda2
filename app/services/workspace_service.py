from pathlib import Path


class WorkspaceService:
    def __init__(self, permissions):
        self.permissions = {
            Path(folder).resolve(): set(actions)
            for folder, actions in permissions.items()
        }

    def resolve_path(self, path, action):
        target = Path(path).resolve()

        matching = [
            (root, actions)
            for root, actions
            in self.permissions.items()
            if target.is_relative_to(root)
        ]

        if not matching:
            raise PermissionError(
                "Path is outside allowed folders"
            )

        root, actions = max(
            matching,
            key=lambda item: len(item[0].parts),
        )

        if action not in actions:
            raise PermissionError(
                f"{action} permission denied"
            )

        return target

    def read(self, path):
        target = self.resolve_path(path, "read")

        if not target.is_file():
            raise FileNotFoundError("File not found")

        if target.stat().st_size > 1_000_000:
            raise ValueError("File is too large")

        return {
            "path": str(target),
            "content": target.read_text(
                encoding="utf-8"
            ),
        }

    def write(self, path, content):
        target = self.resolve_path(path, "write")

        if len(content.encode("utf-8")) > 1_000_000:
            raise ValueError("File is too large")

        target.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        target.write_text(
            content,
            encoding="utf-8",
        )

        return {"path": str(target)}

    def list_files(self, path):
        target = self.resolve_path(path, "read")

        if not target.is_dir():
            raise FileNotFoundError(
                "Folder not found"
            )

        files = []

        for item in target.iterdir():
            try:
                self.resolve_path(item, "read")
                files.append(item.name)
            except PermissionError:
                continue

        return files