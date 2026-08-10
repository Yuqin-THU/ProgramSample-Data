"""读取并验证 data program 的基础契约。"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import yaml


class ContractError(RuntimeError):
    """声明式契约无效。"""


@dataclass(frozen=True)
class StoragePaths:
    """data program 使用的四类存储根。"""

    raw: Path
    working: Path
    releases: Path
    exports: Path


def load_yaml(path: Path) -> dict[str, Any]:
    """读取以 mapping 为根节点的 UTF-8 YAML 文件。"""

    if not path.is_file():
        raise ContractError(f"YAML 文件不存在：{path}")
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ContractError(f"YAML 无法解析：{path}") from exc
    if not isinstance(value, dict):
        raise ContractError(f"YAML 根节点必须是 mapping：{path}")
    return value


def write_yaml(path: Path, value: Mapping[str, Any]) -> None:
    """以稳定键顺序写出 UTF-8 YAML。"""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(dict(value), allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def load_paths(root: Path, config_path: Path | None = None) -> StoragePaths:
    """从本地配置、环境变量或模板示例解析存储路径。"""

    root = root.resolve()
    selected = config_path
    if selected is None and os.environ.get("DATA_PROGRAM_PATHS"):
        selected = Path(os.environ["DATA_PROGRAM_PATHS"])
    if selected is None:
        selected = root / "config" / "paths.yml"
    if not selected.is_absolute():
        selected = root / selected
    if not selected.exists():
        selected = root / "config" / "paths.example.yml"

    config = load_yaml(selected)

    def resolve(name: str) -> Path:
        if name not in config:
            raise ContractError(f"路径配置缺少键：{name}")
        path = Path(os.path.expandvars(str(config[name]))).expanduser()
        return path.resolve() if path.is_absolute() else (root / path).resolve()

    return StoragePaths(
        raw=resolve("raw"),
        working=resolve("working"),
        releases=resolve("releases"),
        exports=resolve("exports"),
    )


def validate_program(program: Mapping[str, Any], root: Path) -> None:
    """验证 program 身份、下载语言和 pipeline 脚本声明。"""

    program_id = str(program.get("program_id", ""))
    if not re.fullmatch(r"[a-z][a-z0-9_]*", program_id):
        raise ContractError("program_id 必须使用小写英文、数字和下划线")

    pipeline = program.get("pipeline")
    if not isinstance(pipeline, list) or not pipeline:
        raise ContractError("pipeline 必须是非空列表")

    seen: set[str] = set()
    extensions = {"python": ".py", "stata": ".do", "r": ".R"}
    for step in pipeline:
        if not isinstance(step, dict):
            raise ContractError("pipeline 中的每个步骤必须是 mapping")
        step_id = str(step.get("step_id", ""))
        engine = str(step.get("engine", ""))
        script = Path(str(step.get("script", "")))
        if not step_id or step_id in seen:
            raise ContractError(f"step_id 缺失或重复：{step_id}")
        seen.add(step_id)
        if engine not in extensions:
            raise ContractError(f"不支持的运行引擎：{engine}")
        if step_id == "download" and engine != "python":
            raise ContractError("下载步骤必须使用 Python")
        if script.is_absolute() or ".." in script.parts:
            raise ContractError(f"脚本必须是仓库内相对路径：{script}")
        if script.suffix != extensions[engine]:
            raise ContractError(f"脚本扩展名与运行引擎不一致：{script}")
        if not isinstance(step.get("required"), bool):
            raise ContractError(f"步骤 required 必须是布尔值：{step_id}")


def sha256_file(path: Path) -> str:
    """分块计算文件 SHA-256。"""

    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
