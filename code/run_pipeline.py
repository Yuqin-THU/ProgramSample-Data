"""按 program.yml 编排 Python、Stata 和 R，并可发布 release。"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
PYTHON_CODE = ROOT / "code" / "python"
sys.path.insert(0, str(PYTHON_CODE))

from program_config import load_paths, load_yaml, validate_program  # noqa: E402
from release import publish_release  # noqa: E402


class PipelineError(RuntimeError):
    """pipeline 无法按契约完成。"""


def _resolve_executable(
    environment_key: str,
    candidates: list[str],
    label: str,
) -> str:
    configured = os.environ.get(environment_key)
    if configured:
        configured_path = Path(configured)
        if configured_path.is_file():
            return str(configured_path)
        discovered = shutil.which(configured)
        if discovered:
            return discovered
        raise PipelineError(f"找不到必需的 {label} 运行环境：{configured}")

    for candidate in candidates:
        discovered = shutil.which(candidate)
        if discovered:
            return discovered
    raise PipelineError(f"找不到必需的 {label} 运行环境")


def command_for(engine: str, script: Path) -> list[str]:
    """把声明式运行引擎解析为无 shell 的命令参数。"""

    if engine == "python":
        return [sys.executable, str(script)]
    if engine == "stata":
        executable = _resolve_executable(
            "DATA_PROGRAM_STATA",
            ["stata-mp", "stata-se", "stata"],
            "Stata",
        )
        return [executable, "-b", "do", str(script)]
    if engine == "r":
        executable = _resolve_executable(
            "DATA_PROGRAM_RSCRIPT", ["Rscript"], "R"
        )
        return [executable, str(script)]
    raise PipelineError(f"不支持的运行引擎：{engine}")


def _write_run_log(paths: Any, payload: dict[str, Any], run_id: str) -> Path:
    log_dir = paths.working / "run_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    destination = log_dir / f"{run_id}.json"
    destination.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return destination


def run_pipeline(
    root: Path,
    release_id: str | None = None,
    source_vintage: str | None = None,
) -> Path | None:
    """执行全部已登记步骤，并按请求发布 release。"""

    root = root.resolve()
    program = load_yaml(root / "program.yml")
    validate_program(program, root)
    paths = load_paths(root)
    paths.working.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    started_at = datetime.now(timezone.utc).isoformat()
    records: list[dict[str, Any]] = []
    environment = os.environ.copy()
    environment["DATA_PROGRAM_ROOT"] = str(root)

    try:
        for step in program["pipeline"]:
            script = root / step["script"]
            if not script.is_file():
                raise PipelineError(f"pipeline 脚本不存在：{step['script']}")
            try:
                command = command_for(str(step["engine"]), script)
            except PipelineError as exc:
                if bool(step["required"]):
                    raise
                records.append(
                    {
                        "step_id": step["step_id"],
                        "status": "skipped",
                        "message": str(exc),
                    }
                )
                continue

            result = subprocess.run(
                command,
                cwd=root,
                env=environment,
                text=True,
                capture_output=True,
                shell=False,
                check=False,
            )
            record = {
                "step_id": step["step_id"],
                "engine": step["engine"],
                "script": step["script"],
                "status": "passed" if result.returncode == 0 else "failed",
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }
            records.append(record)
            if result.stdout.strip():
                print(result.stdout.strip())
            if result.returncode != 0:
                raise PipelineError(
                    f"步骤失败：{step['step_id']}，退出码：{result.returncode}\n"
                    f"{result.stderr.strip()}"
                )

        release_dir: Path | None = None
        if release_id is not None:
            if not source_vintage:
                raise PipelineError("发布 release 时必须提供 source_vintage")
            release_dir = publish_release(
                root, paths, release_id, source_vintage
            )

        _write_run_log(
            paths,
            {
                "run_id": run_id,
                "status": "passed",
                "started_at_utc": started_at,
                "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                "release_id": release_id,
                "steps": records,
            },
            run_id,
        )
        print("pipeline 完成")
        return release_dir
    except Exception as exc:
        _write_run_log(
            paths,
            {
                "run_id": run_id,
                "status": "failed",
                "started_at_utc": started_at,
                "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                "release_id": release_id,
                "steps": records,
                "error": str(exc),
            },
            run_id,
        )
        raise


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="运行 data program pipeline")
    parser.add_argument("--release-id", help="可选的不可变发布编号")
    parser.add_argument("--source-vintage", help="数据源时期或版本")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        run_pipeline(ROOT, args.release_id, args.source_vintage)
    except Exception as exc:
        print(f"pipeline 失败：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
