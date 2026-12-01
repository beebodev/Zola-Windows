"""Model folder check. Copy only, no download. A mismatch fails closed."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

FAIL_PREFIX = "model manifest mismatch or missing: "


def models_root() -> Path:
    override = os.environ.get("ZOLA_SPEECH_MODELS")
    if override:
        return Path(override)
    return Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechModels"


def manifest_message(root: Path) -> str:
    return f"{FAIL_PREFIX}{root}"


class ModelManifestError(Exception):
    def __init__(self, root: Path):
        self.root = Path(root)
        super().__init__(manifest_message(self.root))


def check_manifest(root: Path | None = None) -> Path:
    """Hash every file named in manifest.json. Raise ModelManifestError on any miss."""
    root = Path(root) if root is not None else models_root()
    man = root / "manifest.json"
    if not man.is_file():
        raise ModelManifestError(root)
    try:
        rows = json.loads(man.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise ModelManifestError(root)
    if not isinstance(rows, list) or not rows:
        raise ModelManifestError(root)
    for row in rows:
        rel = str(row.get("path") or "")
        expect = str(row.get("sha256") or "")
        size = row.get("bytes")
        path = root / rel
        if not rel or not expect or not isinstance(size, int) or not path.is_file():
            raise ModelManifestError(root)
        if path.stat().st_size != size:
            raise ModelManifestError(root)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != expect:
            raise ModelManifestError(root)
    return root
