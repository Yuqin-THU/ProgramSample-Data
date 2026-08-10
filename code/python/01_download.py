"""把合成 fixture 作为原始对象写入 raw，演示不覆盖式下载。"""

from __future__ import annotations

from pathlib import Path

from program_config import load_paths, sha256_file, write_yaml


ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    paths = load_paths(ROOT)
    source = ROOT / "tests" / "fixtures" / "source_entities.csv"
    destination = paths.raw / source.name
    paths.raw.mkdir(parents=True, exist_ok=True)

    source_hash = sha256_file(source)
    if destination.exists():
        if sha256_file(destination) != source_hash:
            raise RuntimeError(f"raw 中已有同名但内容不同的对象：{destination.name}")
    else:
        destination.write_bytes(source.read_bytes())

    paths.working.mkdir(parents=True, exist_ok=True)
    write_yaml(
        paths.working / "source_manifest.yml",
        {
            "source_id": "synthetic_fixture",
            "files": [{"path": destination.name, "sha256": source_hash}],
        },
    )
    print(f"原始对象已核对：{destination.name}")


if __name__ == "__main__":
    main()

