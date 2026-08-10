"""对 working 中的候选 Parquet 执行内容验证。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow.parquet as pq

from program_config import StoragePaths, load_yaml, sha256_file


class ValidationError(RuntimeError):
    """候选数据不满足 schema 契约。"""


@dataclass(frozen=True)
class TableValidation:
    """一张候选表的内容验证结果。"""

    table_id: str
    file: str
    row_count: int
    sha256: str
    summary: dict[str, Any]


def _plain_scalar(value: Any) -> Any:
    return value.item() if hasattr(value, "item") else value


def _validate_table(
    table_id: str,
    table_spec: dict[str, Any],
    candidate_dir: Path,
) -> tuple[pd.DataFrame, TableValidation]:
    path = candidate_dir / str(table_spec["file"])
    if not path.is_file():
        raise ValidationError(f"缺少候选表：{path.name}")

    arrow_schema = pq.read_schema(path)
    expected = [
        (str(column["name"]), str(column["type"]))
        for column in table_spec["columns"]
    ]
    actual = [(field.name, str(field.type)) for field in arrow_schema]
    if actual != expected:
        raise ValidationError(
            f"schema 不一致：{table_id}; expected={expected}; actual={actual}"
        )

    frame = pd.read_parquet(path)
    primary_key = [str(column) for column in table_spec["primary_key"]]
    if frame[primary_key].isna().any(axis=None):
        raise ValidationError(f"主键缺失：{table_id}")
    if frame.duplicated(primary_key).any():
        raise ValidationError(f"主键重复：{table_id}")

    for column in table_spec["columns"]:
        name = str(column["name"])
        series = frame[name]
        if not bool(column.get("nullable", True)) and series.isna().any():
            raise ValidationError(f"必需字段存在缺失值：{table_id}.{name}")
        allowed = column.get("allowed_values")
        if allowed is not None and not series.dropna().isin(allowed).all():
            raise ValidationError(f"字段包含未允许值：{table_id}.{name}")

    summary: dict[str, Any] = {}
    for item in table_spec.get("summaries", []):
        column = str(item["column"])
        kind = str(item["kind"])
        series = frame[column]
        if kind == "min_max":
            summary[column] = {
                "min": _plain_scalar(series.min()),
                "max": _plain_scalar(series.max()),
            }
        elif kind == "distinct_count":
            summary[column] = {
                "distinct_count": int(series.nunique(dropna=True))
            }
        else:
            raise ValidationError(f"不支持的摘要类型：{kind}")

    return frame, TableValidation(
        table_id=table_id,
        file=path.name,
        row_count=len(frame),
        sha256=sha256_file(path),
        summary=summary,
    )


def _validate_relationships(
    relationships: list[dict[str, Any]],
    frames: dict[str, pd.DataFrame],
) -> None:
    for relation in relationships:
        name = str(relation["name"])
        from_table = str(relation["from_table"])
        to_table = str(relation["to_table"])
        from_columns = [str(value) for value in relation["from_columns"]]
        to_columns = [str(value) for value in relation["to_columns"]]
        if len(from_columns) != len(to_columns):
            raise ValidationError(f"表间关系键长度不一致：{name}")

        child = frames[from_table][from_columns].dropna().drop_duplicates()
        parent = frames[to_table][to_columns].dropna().drop_duplicates()
        child_keys = set(child.itertuples(index=False, name=None))
        parent_keys = set(parent.itertuples(index=False, name=None))
        if not child_keys.issubset(parent_keys):
            raise ValidationError(f"表间关系验证失败：{name}")


def validate_candidate(
    root: Path,
    paths: StoragePaths,
) -> list[TableValidation]:
    """验证全部候选表并返回基于实际内容的摘要。"""

    contract = load_yaml(root / "schema.yml")
    tables = contract.get("tables")
    if not isinstance(tables, dict) or not tables:
        raise ValidationError("schema.yml 必须声明至少一张表")

    candidate_dir = paths.working / "release_candidate"
    frames: dict[str, pd.DataFrame] = {}
    results: list[TableValidation] = []
    for table_id, table_spec in tables.items():
        frame, result = _validate_table(
            str(table_id), dict(table_spec), candidate_dir
        )
        frames[str(table_id)] = frame
        results.append(result)

    relationships = contract.get("relationships", [])
    if not isinstance(relationships, list):
        raise ValidationError("relationships 必须是列表")
    _validate_relationships(relationships, frames)
    return results

