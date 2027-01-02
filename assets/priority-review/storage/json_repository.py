"""Safe local JSON repository with atomic writes and immutable snapshots."""
from __future__ import annotations

import json
import hashlib
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Dict

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FORBIDDEN_ID = re.compile(r"[/\\\x00-\x1f\x7f]")


def safe_object_id(object_id: str) -> str:
    """Map any non-traversal ID to an ASCII, Windows-safe filename token.

    Chinese case IDs, spaces and punctuation are hashed instead of rejected so
    local repositories work on Windows filesystems without path escaping.
    """
    if not isinstance(object_id, str) or not object_id or len(object_id) > 128:
        raise RepositoryError("invalid collection or object id")
    if _FORBIDDEN_ID.search(object_id) or ".." in object_id:
        raise RepositoryError("invalid collection or object id")
    if _ID_RE.fullmatch(object_id) and not object_id.endswith("."):
        return object_id
    return "u-" + hashlib.sha256(object_id.encode("utf-8")).hexdigest()[:48]


class RepositoryError(ValueError):
    pass


class JsonRepository:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _target(self, collection: str, object_id: str) -> Path:
        if not _ID_RE.fullmatch(collection):
            raise RepositoryError("invalid collection or object id")
        filename = safe_object_id(object_id)
        directory = (self.root / collection).resolve()
        if self.root not in directory.parents:
            raise RepositoryError("collection path escapes repository root")
        directory.mkdir(parents=True, exist_ok=True)
        return directory / (filename + ".json")

    def count_objects(self, collection: str, prefix: str = "") -> int:
        """Count stored objects whose filename token starts with ``prefix``."""
        if not _ID_RE.fullmatch(collection):
            raise RepositoryError("invalid collection")
        directory = (self.root / collection).resolve()
        if self.root not in directory.parents or not directory.is_dir():
            return 0
        return sum(1 for item in directory.iterdir()
                   if item.is_file() and item.name.startswith(prefix) and item.name.endswith(".json"))

    def put_immutable(self, collection: str, object_id: str, value: Dict[str, Any]) -> Path:
        target = self._target(collection, object_id)
        if target.exists():
            raise RepositoryError(f"immutable object already exists: {collection}/{object_id}")
        payload = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        fd, temp_name = tempfile.mkstemp(prefix=".tmp-", dir=str(target.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            # Exclusive create semantics: do not overwrite a concurrently-created object.
            try:
                os.link(temp_name, target)
            except FileExistsError as exc:
                raise RepositoryError(f"immutable object already exists: {collection}/{object_id}") from exc
        finally:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass
        return target

    def get(self, collection: str, object_id: str) -> Dict[str, Any]:
        target = self._target(collection, object_id)
        if not target.is_file():
            raise FileNotFoundError(target)
        return json.loads(target.read_text(encoding="utf-8"))
