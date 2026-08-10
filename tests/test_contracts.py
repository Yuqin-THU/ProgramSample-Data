"""数据程序模板的静态契约测试。"""

from __future__ import annotations

import unittest
import re
import sys
import tempfile
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
PYTHON_CODE = ROOT / "code" / "python"
sys.path.insert(0, str(PYTHON_CODE))

from program_config import (  # noqa: E402
    ContractError,
    load_paths,
    load_yaml,
    validate_program,
    write_yaml,
)


class ContractTests(unittest.TestCase):
    def test_required_contract_files_exist(self) -> None:
        required = [
            "AGENTS.md",
            "CLAUDE.md",
            "MEMORY.md",
            "README.md",
            ".gitignore",
            "requirements.txt",
            "program.yml",
            "schema.yml",
            "registry_entry.yml",
            "config/paths.example.yml",
            "views/entity_period_core.yml",
            "docs/source.md",
            "docs/codebook.md",
            "scripts/validate_template.ps1",
        ]
        missing = [relative for relative in required if not (ROOT / relative).is_file()]
        self.assertEqual(missing, [], f"缺少必需文件：{missing}")

    def test_code_tree_is_flat_by_language(self) -> None:
        missing = [
            language
            for language in ["python", "stata", "r"]
            if not (ROOT / "code" / language).is_dir()
        ]
        self.assertEqual(missing, [], f"缺少语言目录：{missing}")

    def test_data_lifecycle_directories_exist(self) -> None:
        missing = [
            stage
            for stage in ["raw", "working", "releases", "exports"]
            if not (ROOT / "data" / stage).is_dir()
        ]
        self.assertEqual(missing, [], f"缺少数据生命周期目录：{missing}")

    def test_paths_can_be_redirected_to_external_roots(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            config_path = temp_root / "paths.yml"
            values = {
                "raw": str(temp_root / "raw"),
                "working": str(temp_root / "working"),
                "releases": str(temp_root / "releases"),
                "exports": str(temp_root / "exports"),
            }
            config_path.write_text(
                yaml.safe_dump(values, allow_unicode=True), encoding="utf-8"
            )

            paths = load_paths(ROOT, config_path)

            self.assertEqual(paths.raw, (temp_root / "raw").resolve())
            self.assertEqual(paths.working, (temp_root / "working").resolve())
            self.assertEqual(paths.releases, (temp_root / "releases").resolve())
            self.assertEqual(paths.exports, (temp_root / "exports").resolve())

    def test_download_step_must_use_python(self) -> None:
        program = load_yaml(ROOT / "program.yml")
        program["pipeline"][0]["engine"] = "stata"

        with self.assertRaisesRegex(ContractError, "下载步骤必须使用 Python"):
            validate_program(program, ROOT)

    def test_yaml_round_trip_preserves_chinese(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "value.yml"
            write_yaml(destination, {"title": "示例数据"})
            self.assertEqual(load_yaml(destination)["title"], "示例数据")

    def test_required_docs_are_substantive_and_chinese(self) -> None:
        required_docs = [
            "README.md",
            "AGENTS.md",
            "docs/source.md",
            "docs/codebook.md",
            "data/raw/README.md",
            "data/working/README.md",
            "data/releases/README.md",
            "data/exports/README.md",
        ]
        for relative in required_docs:
            text = (ROOT / relative).read_text(encoding="utf-8")
            self.assertGreater(len(text.encode("utf-8")), 120, relative)
            self.assertRegex(text, r"[\u4e00-\u9fff]", relative)

    def test_template_has_no_private_absolute_paths(self) -> None:
        slash = chr(92)
        windows_users = r"[A-Z]:" + re.escape(slash + "Users" + slash)
        unix_users = re.escape("/" + "Users" + "/")
        forbidden = re.compile(windows_users + "|" + unix_users, re.IGNORECASE)
        extensions = {".md", ".py", ".do", ".R", ".yml", ".yaml", ".txt", ".ps1"}
        for path in ROOT.rglob("*"):
            if path.is_file() and (path.suffix in extensions or path.name == ".gitignore"):
                self.assertIsNone(
                    forbidden.search(path.read_text(encoding="utf-8")), path
                )

    def test_documents_define_an_independent_data_product(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("一种内聚的数据产品", readme)
        self.assertIn("独立数据产品仓库", agents)
        self.assertIn("不可变 Parquet release", agents)


if __name__ == "__main__":
    unittest.main()
