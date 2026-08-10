"""合成数据 pipeline 和多语言 runner 测试。"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


TEMPLATE_ROOT = Path(__file__).resolve().parents[1]
CODE_ROOT = TEMPLATE_ROOT / "code"
sys.path.insert(0, str(CODE_ROOT))

from run_pipeline import PipelineError, command_for  # noqa: E402


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name) / "data_program"
        shutil.copytree(
            TEMPLATE_ROOT,
            self.root,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_runner_builds_validated_release(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "code/run_pipeline.py",
                "--release-id",
                "2026-08-01-r1",
                "--source-vintage",
                "fixture-v1",
            ],
            cwd=self.root,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        release_dir = self.root / "data" / "releases" / "2026-08-01-r1"
        self.assertTrue((release_dir / "entity_period.parquet").is_file())
        self.assertTrue((release_dir / "manifest.yml").is_file())
        self.assertIn("pipeline 完成", result.stdout)

    def test_required_missing_r_runtime_is_explicit(self) -> None:
        with patch.dict(
            os.environ,
            {"DATA_PROGRAM_RSCRIPT": "missing-rscript-for-template-test"},
        ):
            with self.assertRaisesRegex(
                PipelineError, "找不到必需的 R 运行环境"
            ):
                command_for("r", self.root / "code" / "r" / "03_clean_example.R")


if __name__ == "__main__":
    unittest.main()
