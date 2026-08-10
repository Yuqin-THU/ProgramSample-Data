"""验证候选 Parquet，并写出机器可读与中文报告。"""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from program_config import load_paths, write_yaml
from validation import validate_candidate


ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    paths = load_paths(ROOT)
    results = validate_candidate(ROOT, paths)
    completed_at = datetime.now(timezone.utc).isoformat()
    report = {
        "status": "passed",
        "completed_at_utc": completed_at,
        "tables": [asdict(result) for result in results],
    }
    write_yaml(paths.working / "validation_report.yml", report)

    lines = [
        "# 候选数据验证报告",
        "",
        f"- 状态：通过",
        f"- 完成时间（UTC）：`{completed_at}`",
        "",
        "## 表级结果",
        "",
    ]
    for result in results:
        lines.extend(
            [
                f"### `{result.table_id}`",
                "",
                f"- 文件：`{result.file}`",
                f"- 行数：{result.row_count}",
                f"- SHA-256：`{result.sha256}`",
                f"- 内容摘要：`{result.summary}`",
                "",
            ]
        )
    (paths.working / "validation_report.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )
    print(f"候选数据验证通过：{len(results)} 张表")


if __name__ == "__main__":
    main()

