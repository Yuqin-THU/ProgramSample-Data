"""registry entry 生成测试。"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


TEMPLATE_ROOT = Path(__file__).resolve().parents[1]
PYTHON_CODE = TEMPLATE_ROOT / "code" / "python"
sys.path.insert(0, str(PYTHON_CODE))

from program_config import load_yaml  # noqa: E402
from registry import build_registry_entry  # noqa: E402


class RegistryTests(unittest.TestCase):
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

    def test_registry_entry_is_derived_from_release(self) -> None:
        entry = build_registry_entry(self.root, "2026-08-01-r1")

        self.assertEqual(
            entry["program_id"],
            load_yaml(self.root / "program.yml")["program_id"],
        )
        self.assertEqual(entry["recommended_release"], "2026-08-01-r1")
        self.assertEqual(entry["schema_version"], "1.0.0")
        self.assertEqual(entry["tables"], ["entity_period"])

    def test_pipeline_refreshes_registry_entry(self) -> None:
        entry = load_yaml(self.root / "registry_entry.yml")

        self.assertEqual(entry["recommended_release"], "2026-08-01-r1")
        self.assertEqual(entry["last_validation_at"], load_yaml(
            self.root / "manifests" / "2026-08-01-r1.yml"
        )["completed_at_utc"])


if __name__ == "__main__":
    unittest.main()
