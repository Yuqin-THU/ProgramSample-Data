"""Parquet 内容验证和不可变发布测试。"""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


TEMPLATE_ROOT = Path(__file__).resolve().parents[1]
PYTHON_CODE = TEMPLATE_ROOT / "code" / "python"
sys.path.insert(0, str(PYTHON_CODE))

from program_config import (  # noqa: E402
    StoragePaths,
    load_yaml,
    sha256_file,
    write_yaml,
)
from release import ReleaseError, publish_release  # noqa: E402
from validation import ValidationError, validate_candidate  # noqa: E402


class ReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name) / "program"
        self.root.mkdir()
        shutil.copy2(TEMPLATE_ROOT / "program.yml", self.root / "program.yml")
        shutil.copy2(TEMPLATE_ROOT / "schema.yml", self.root / "schema.yml")
        (self.root / "manifests").mkdir()

        for relative in [
            "code/python/01_download.py",
            "code/python/02_prepare.py",
            "code/python/90_validate.py",
        ]:
            script = self.root / relative
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text(f'# 合成测试脚本：{relative}\n', encoding="utf-8")

        data_root = self.root / "data"
        self.paths = StoragePaths(
            raw=data_root / "raw",
            working=data_root / "working",
            releases=data_root / "releases",
            exports=data_root / "exports",
        )
        for path in self.paths.__dict__.values():
            path.mkdir(parents=True, exist_ok=True)
        self.candidate = self.paths.working / "release_candidate"
        self.candidate.mkdir()
        source_file = self.paths.raw / "source_entities.csv"
        source_file.write_text(
            "entity_id,period,value,category\n"
            "A,2025,1.0,core\n"
            "B,2025,2.0,other\n",
            encoding="utf-8",
        )
        write_yaml(
            self.paths.working / "source_manifest.yml",
            {
                "source_id": "synthetic_fixture",
                "files": [
                    {
                        "path": source_file.name,
                        "sha256": sha256_file(source_file),
                    }
                ],
            },
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write_candidate(self, duplicate: bool = False) -> None:
        entity_ids = ["A", "A"] if duplicate else ["A", "B"]
        frame = pd.DataFrame(
            {
                "entity_id": entity_ids,
                "period": pd.Series([2025, 2025], dtype="int64"),
                "value": pd.Series([1.0, 2.0], dtype="float64"),
                "category": ["core", "other"],
            }
        )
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
        pq.write_table(table, self.candidate / "entity_period.parquet")

    def test_duplicate_primary_key_blocks_validation(self) -> None:
        self.write_candidate(duplicate=True)

        with self.assertRaisesRegex(ValidationError, "主键重复"):
            validate_candidate(self.root, self.paths)

    def test_publish_writes_content_manifest_and_refuses_overwrite(self) -> None:
        self.write_candidate()

        release_dir = publish_release(
            self.root, self.paths, "2026-08-01-r1", "fixture-v1"
        )

        manifest = load_yaml(self.root / "manifests" / "2026-08-01-r1.yml")
        self.assertEqual(manifest["validation_status"], "passed")
        self.assertEqual(manifest["tables"][0]["row_count"], 2)
        self.assertTrue((release_dir / "entity_period.parquet").is_file())
        self.assertEqual(
            load_yaml(release_dir / "manifest.yml")["release_id"],
            "2026-08-01-r1",
        )

        with self.assertRaisesRegex(ReleaseError, "release_id 已存在"):
            publish_release(
                self.root, self.paths, "2026-08-01-r1", "fixture-v1"
            )

    def test_tampered_raw_source_blocks_release(self) -> None:
        self.write_candidate()
        (self.paths.raw / "source_entities.csv").write_text(
            "tampered\n", encoding="utf-8"
        )

        with self.assertRaisesRegex(ReleaseError, "raw 文件哈希不匹配"):
            publish_release(
                self.root, self.paths, "2026-08-01-r1", "fixture-v1"
            )


if __name__ == "__main__":
    unittest.main()
