# 数据程序模板

本模板用于建立一个可被多个研究项目复用的底层数据产品仓库。每个实例只管理一种内聚的数据产品，从原始获取、跨语言清洗、Parquet 发布到按需导出，形成可验证的数据生产链。

## 核心边界

- `data/raw/` 是不可原地修改的原始来源边界。
- `data/working/` 保存可反复生成的中间结果。
- `data/releases/` 保存不可变的权威 Parquet 数据。
- `data/exports/` 保存由版本化 view 生成的 DTA 等交付文件。
- 项目专属的样本选择、处理变量和结果变量仍属于消费数据的研究项目。

## 代码布局

`code/` 下固定设置 `python/`、`stata/`、`r/` 三个扁平目录。下载由 Python 完成；清洗和验证可以使用任意已登记语言。`code/run_pipeline.py` 根据 `program.yml` 依次调用脚本。

## 快速检查

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
powershell -ExecutionPolicy Bypass -File scripts/validate_template.ps1
```

## 运行示例

进入 `Data/` 后，可以从合成 raw 数据构建一个不可变 release，再从该 release 生成项目可用的 DTA export：

```powershell
python code/run_pipeline.py --release-id 2026-08-01-r1 --source-vintage fixture-v1
python code/python/export_view.py --release-id 2026-08-01-r1 --view entity_period_core
```

发布时会重新核对 `source_manifest.yml` 中每个 raw 文件的存在性和 SHA-256；raw 内容被改动后，发布会直接失败。相同 `release_id` 不允许覆盖。需要另一种项目交付口径时，应新增或升级 `views/*.yml`，继续从已锁定 release 生成 export，而不是修改 release 本身。

模板使用小型合成数据演示完整流程，不包含真实、受限或授权数据。生产使用前应修改 `program.yml`、`schema.yml`、来源说明和本地路径配置。
