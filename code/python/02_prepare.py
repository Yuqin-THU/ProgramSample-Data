"""把合成 raw 数据转换为满足 schema 的候选 Parquet。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from program_config import load_paths


ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    paths = load_paths(ROOT)
    source = paths.raw / "source_entities.csv"
    if not source.is_file():
        raise FileNotFoundError(f"缺少原始对象：{source.name}")

    frame = pd.read_csv(
        source,
        dtype={"entity_id": "string", "period": "int64", "category": "string"},
    )
    frame["value"] = frame["value"].astype("float64")
    table = pa.Table.from_pandas(frame, preserve_index=False).cast(
        pa.schema(
            [
                pa.field("entity_id", pa.string(), nullable=False),
                pa.field("period", pa.int64(), nullable=False),
                pa.field("value", pa.float64(), nullable=False),
                pa.field("category", pa.string(), nullable=False),
            ]
        )
    )

    candidate = paths.working / "release_candidate"
    candidate.mkdir(parents=True, exist_ok=True)
    output = candidate / "entity_period.parquet"
    temporary = candidate / "entity_period.parquet.tmp"
    pq.write_table(table, temporary)
    temporary.replace(output)
    print(f"候选 Parquet 已生成：{output.name}，{table.num_rows} 行")


if __name__ == "__main__":
    main()

