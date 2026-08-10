"""从权威契约生成独立 registry 可消费的候选条目。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from program_config import load_yaml, write_yaml


class RegistryError(RuntimeError):
    """registry 条目无法由权威文件一致生成。"""


def build_registry_entry(root: Path, release_id: str) -> dict[str, Any]:
    """从 program、schema 和 release manifest 派生 registry 条目。"""

    root = root.resolve()
    program = load_yaml(root / "program.yml")
    schema = load_yaml(root / "schema.yml")
    manifest = load_yaml(root / "manifests" / f"{release_id}.yml")
    if manifest.get("release_id") != release_id:
        raise RegistryError("manifest 的 release_id 与请求不一致")
    if manifest.get("validation_status") != "passed":
        raise RegistryError("只有通过验证的 release 可以进入 registry")
    if manifest.get("program_id") != program.get("program_id"):
        raise RegistryError("manifest 与 program_id 不一致")
    if manifest.get("schema_version") != schema.get("schema_version"):
        raise RegistryError("manifest 与 schema_version 不一致")

    schema_tables = sorted(str(table_id) for table_id in schema["tables"])
    released_tables = sorted(
        str(table["table_id"]) for table in manifest.get("tables", [])
    )
    if released_tables != schema_tables:
        raise RegistryError("release 表清单与 schema 不一致")

    entry = {
        "program_id": program["program_id"],
        "title": program["title"],
        "status": program["status"],
        "maintainers": program.get("maintainers", []),
        "access": program["access"],
        "recommended_release": release_id,
        "schema_version": schema["schema_version"],
        "tables": schema_tables,
        "last_validation_at": manifest["completed_at_utc"],
    }
    if "repository" in program:
        entry["repository"] = program["repository"]
    return entry


def write_registry_entry(root: Path, release_id: str) -> Path:
    """把派生的 registry 候选写入 program 根目录。"""

    destination = root.resolve() / "registry_entry.yml"
    write_yaml(destination, build_registry_entry(root, release_id))
    return destination

