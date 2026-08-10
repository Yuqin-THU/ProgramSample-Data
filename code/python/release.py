"""验证并创建不可变 Parquet release。"""

from __future__ import annotations

import re
import shutil
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from program_config import (
    StoragePaths,
    load_yaml,
    sha256_file,
    validate_program,
    write_yaml,
)
from registry import build_registry_entry
from validation import validate_candidate


class ReleaseError(RuntimeError):
    """release 无法安全发布。"""


def _code_hashes(root: Path, program: dict[str, Any]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for step in program["pipeline"]:
        relative = str(step["script"])
        path = root / relative
        if not path.is_file():
            raise ReleaseError(f"pipeline 脚本不存在：{relative}")
        hashes[relative] = sha256_file(path)
    return hashes


def _verify_raw_sources(paths: StoragePaths, source_manifest: Mapping[str, Any]) -> None:
    """核对 source manifest 声明的 raw 文件仍是发布时的内容。"""

    files = source_manifest.get("files")
    if not isinstance(files, list) or not files:
        raise ReleaseError("source manifest 必须声明非空 files 列表")

    raw_root = paths.raw.resolve()
    for item in files:
        if not isinstance(item, Mapping):
            raise ReleaseError("source manifest 的文件条目必须是 mapping")
        relative = Path(str(item.get("path", "")))
        expected = str(item.get("sha256", "")).lower()
        if not relative.parts or relative.is_absolute() or ".." in relative.parts:
            raise ReleaseError(f"source manifest 路径无效：{relative}")
        if not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ReleaseError(f"source manifest 哈希无效：{relative}")

        source = (raw_root / relative).resolve()
        if not source.is_relative_to(raw_root):
            raise ReleaseError(f"source manifest 路径超出 raw 根目录：{relative}")
        if not source.is_file():
            raise ReleaseError(f"raw 文件不存在：{relative}")
        actual = sha256_file(source)
        if actual != expected:
            raise ReleaseError(f"raw 文件哈希不匹配：{relative}")


def publish_release(
    root: Path,
    paths: StoragePaths,
    release_id: str,
    source_vintage: str,
) -> Path:
    """发布一个新 release；任何已有身份都会导致失败。"""

    root = root.resolve()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-r[1-9]\d*", release_id):
        raise ReleaseError("release_id 必须使用 YYYY-MM-DD-rN")

    final_dir = paths.releases / release_id
    tracked_manifest = root / "manifests" / f"{release_id}.yml"
    if final_dir.exists() or tracked_manifest.exists():
        raise ReleaseError(f"release_id 已存在：{release_id}")

    program = load_yaml(root / "program.yml")
    validate_program(program, root)
    schema = load_yaml(root / "schema.yml")
    source_manifest = load_yaml(paths.working / "source_manifest.yml")
    _verify_raw_sources(paths, source_manifest)
    tables = validate_candidate(root, paths)

    manifest = {
        "program_id": program["program_id"],
        "release_id": release_id,
        "schema_version": schema["schema_version"],
        "source_vintage": source_vintage,
        "source_id": source_manifest["source_id"],
        "source_files": source_manifest["files"],
        "tables": [asdict(table) for table in tables],
        "code_files": _code_hashes(root, program),
        "validation_status": "passed",
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    paths.releases.mkdir(parents=True, exist_ok=True)
    publishing_dir = paths.releases / f".publishing-{release_id}"
    registry_pending = root / ".registry_entry.yml.pending"
    if publishing_dir.exists():
        raise ReleaseError(f"存在未清理的发布候选：{publishing_dir.name}")
    if registry_pending.exists():
        raise ReleaseError("存在未清理的 registry 候选")
    publishing_dir.mkdir()

    try:
        candidate_dir = paths.working / "release_candidate"
        for table in tables:
            shutil.copy2(candidate_dir / table.file, publishing_dir / table.file)
        write_yaml(publishing_dir / "manifest.yml", manifest)
        write_yaml(tracked_manifest, manifest)
        write_yaml(registry_pending, build_registry_entry(root, release_id))
        publishing_dir.rename(final_dir)
        registry_pending.replace(root / "registry_entry.yml")
    except Exception:
        registry_pending.unlink(missing_ok=True)
        if tracked_manifest.exists() and not final_dir.exists():
            tracked_manifest.unlink()
        raise

    return final_dir
