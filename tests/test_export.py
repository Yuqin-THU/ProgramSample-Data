"""版本化 view 和 DTA export 测试。"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd


TEMPLATE_ROOT = Path(__file__).resolve().parents[1]
PYTHON_CODE = TEMPLATE_ROOT / "code" / "python"
sys.path.insert(0, str(PYTHON_CODE))

from export_view import ExportError, export_view, validate_view  # noqa: E402
from program_config import load_yaml  # noqa: E402


class ExportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name) / "data_program"
        shutil.copytree(
            TEMPLATE_ROOT,
            self.root,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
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

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_view_exports_dta_from_pinned_release(self) -> None:
        result = export_view(
            self.root,
            release_id="2026-08-01-r1",
            view_id="entity_period_core",
        )

        output = Path(result["output_path"])
        exported = pd.read_stata(output)
        manifest = load_yaml(output.parent / "manifest.yml")
        self.assertEqual(exported.shape, (2, 3))
        self.assertEqual(result["release_id"], "2026-08-01-r1")
        self.assertEqual(result["view_version"], "1.0.0")
        self.assertEqual(manifest["content_fingerprint"], result["content_fingerprint"])
        self.assertTrue(result["export_file_hash"])

    def test_view_cannot_read_working_data(self) -> None:
        with self.assertRaisesRegex(ExportError, "view 只能读取 release"):
            validate_view(
                {
                    "view_id": "invalid_view",
                    "view_version": "1.0.0",
                    "source": "data/working/entity_period.parquet",
                    "format": "dta",
                }
            )


if __name__ == "__main__":
    unittest.main()
