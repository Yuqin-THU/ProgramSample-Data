"""从锁定 release 生成版本化、可重建的 DTA export。"""

from __future__ import annotations

import argparse
import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

import pandas as pd
import pyarrow as pa

from program_config import load_paths, load_yaml, sha256_file, write_yaml


SUPPORTED_OPERATORS = {"eq", "ne", "gt", "ge", "lt", "le", "in"}


class ExportError(RuntimeError):
    """view 或 export 不满足交付契约。"""


def validate_view(view: Mapping[str, Any], view_id: str | None = None) -> None:
    """验证 view 只引用 release 表，并使用受支持的结构化规则。"""

    if "source" in view or not view.get("source_table"):
        raise ExportError("view 只能读取 release 中声明的 source_table")
    if view_id is not None and view.get("view_id") != view_id:
        raise ExportError("view_id 与文件名不一致")
    if not re.fullmatch(r"[a-z][a-z0-9_]*", str(view.get("view_id", ""))):
        raise ExportError("view_id 必须使用小写英文、数字和下划线")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(view.get("view_version", ""))):
        raise ExportError("view_version 必须使用语义版本号")
    if view.get("format") != "dta":
        raise ExportError("首版模板只实现 DTA export")

    output_name = Path(str(view.get("output_name", "")))
    if output_name.name != str(output_name) or output_name.suffix != ".dta":
        raise ExportError("DTA 输出名称必须是不含目录的 .dta 文件名")
    columns = view.get("columns")
    if not isinstance(columns, list) or not columns:
        raise ExportError("view 必须声明非空 columns")
    for item in view.get("filters", []):
        if item.get("operator") not in SUPPORTED_OPERATORS:
            raise ExportError(f"不支持的筛选操作符：{item.get('operator')}")


def apply_filters(
    frame: pd.DataFrame,
    filters: list[dict[str, Any]],
) -> pd.DataFrame:
    """按白名单操作符依次执行结构化筛选。"""

    result = frame
    for item in filters:
        column = str(item["column"])
        operator = str(item["operator"])
        value = item["value"]
        if operator not in SUPPORTED_OPERATORS:
            raise ExportError(f"不支持的筛选操作符：{operator}")
        if column not in result.columns:
            raise ExportError(f"筛选字段不存在：{column}")
        series = result[column]
        if operator == "eq":
            mask = series.eq(value)
        elif operator == "ne":
            mask = series.ne(value)
        elif operator == "gt":
            mask = series.gt(value)
        elif operator == "ge":
            mask = series.ge(value)
        elif operator == "lt":
            mask = series.lt(value)
        elif operator == "le":
            mask = series.le(value)
        else:
            if not isinstance(value, list):
                raise ExportError("in 操作符的 value 必须是列表")
            mask = series.isin(value)
        result = result.loc[mask].copy()
    return result.reset_index(drop=True)


def logical_fingerprint(frame: pd.DataFrame) -> str:
    """根据规范化 Arrow IPC 内容计算逻辑内容指纹。"""

    table = pa.Table.from_pandas(frame.reset_index(drop=True), preserve_index=False)
    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, table.schema) as writer:
        writer.write_table(table)
    return hashlib.sha256(sink.getvalue().to_pybytes()).hexdigest()


def _release_table_file(manifest: dict[str, Any], table_id: str) -> str:
    for table in manifest.get("tables", []):
        if table.get("table_id") == table_id:
            return str(table["file"])
    raise ExportError(f"release 未发布所需表：{table_id}")


def export_view(root: Path, release_id: str, view_id: str) -> dict[str, Any]:
    """从一个精确 release 生成 DTA 和交付 manifest。"""

    root = root.resolve()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-r[1-9]\d*", release_id):
        raise ExportError("release_id 必须使用 YYYY-MM-DD-rN")
    if not re.fullmatch(r"[a-z][a-z0-9_]*", view_id):
        raise ExportError("view_id 必须使用小写英文、数字和下划线")

    paths = load_paths(root)
    view = load_yaml(root / "views" / f"{view_id}.yml")
    validate_view(view, view_id)
    release_dir = paths.releases / release_id
    manifest = load_yaml(release_dir / "manifest.yml")
    if manifest.get("validation_status") != "passed":
        raise ExportError("view 只能读取已通过验证的 release")

    source_table = str(view["source_table"])
    source_file = _release_table_file(manifest, source_table)
    frame = pd.read_parquet(release_dir / source_file)
    frame = apply_filters(frame, list(view.get("filters", [])))
    columns = [str(column) for column in view["columns"]]
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise ExportError(f"view 引用了不存在的字段：{missing}")
    frame = frame[columns].copy()
    fingerprint = logical_fingerprint(frame)

    export_dir = (
        paths.exports / release_id / view_id / str(view["view_version"])
    )
    export_dir.mkdir(parents=True, exist_ok=True)
    output = export_dir / str(view["output_name"])
    temporary = export_dir / f".{output.name}.tmp"
    manifest_path = export_dir / "manifest.yml"
    if output.exists() and not manifest_path.exists():
        raise ExportError("export 文件存在但缺少 manifest，拒绝覆盖")

    stata_frame = frame.copy()
    for column in stata_frame.columns:
        if isinstance(stata_frame[column].dtype, pd.StringDtype):
            stata_frame[column] = stata_frame[column].astype(object)
    stata_frame.to_stata(
        temporary,
        write_index=False,
        version=118,
        time_stamp=datetime(2000, 1, 1),
    )

    result = {
        "release_id": release_id,
        "view_id": view_id,
        "view_version": view["view_version"],
        "source_table": source_table,
        "output_file": output.name,
        "row_count": len(frame),
        "content_fingerprint": fingerprint,
        "export_file_hash": sha256_file(temporary),
    }
    if manifest_path.exists():
        existing = load_yaml(manifest_path)
        if existing.get("content_fingerprint") != fingerprint:
            temporary.unlink(missing_ok=True)
            raise ExportError(
                "同一 export 身份产生不同逻辑内容，请提高 view_version"
            )
    temporary.replace(output)
    write_yaml(manifest_path, result)
    return {**result, "output_path": str(output)}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="从 release 生成版本化 export")
    parser.add_argument("--release-id", required=True)
    parser.add_argument("--view", required=True, dest="view_id")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(__file__).resolve().parents[2]
    try:
        result = export_view(root, args.release_id, args.view_id)
    except Exception as exc:
        print(f"export 失败：{exc}")
        return 1
    print(f"export 完成：{result['output_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
