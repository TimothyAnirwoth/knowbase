from pathlib import Path
from uuid import UUID

import aiofiles


class LocalStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).expanduser().resolve()

    def _path_for(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Invalid storage key")
        return path

    async def save(self, key: str, content: bytes) -> None:
        path = self._path_for(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        async with aiofiles.open(path, "wb") as output:
            await output.write(content)

    async def read(self, key: str) -> bytes:
        path = self._path_for(key)
        async with aiofiles.open(path, "rb") as source:
            return await source.read()

    async def delete(self, key: str) -> None:
        path = self._path_for(key)
        if path.exists():
            path.unlink()
            parent = path.parent
            if parent != self.root and parent.exists() and not any(parent.iterdir()):
                parent.rmdir()

    @staticmethod
    def build_key(owner_id: UUID, document_id: UUID, extension: str) -> str:
        return f"{owner_id}/{document_id}.{extension}"
