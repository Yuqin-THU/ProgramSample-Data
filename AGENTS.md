# Data Program 项目规则

本目录是一个独立数据产品仓库的模板。每次复制后只负责一种来源级或产品级数据，不得把多个无关数据产品、具体论文分析或项目专属样本混入同一 program。

## 语言与命名

- README、AGENTS、维护文档、代码注释、运行提示和验证报告使用简体中文。
- 文件名、目录名、代码标识符、YAML 键、状态码、版本号和表名使用英文。
- 不得把个人绝对路径、访问令牌、账号或受限数据写入版本管理文件。

## 数据生命周期

- `data/raw/` 保存获取时的原始对象，只能新增，不得原地覆盖。
- `data/working/` 保存可替换的中间结果、日志和发布候选。
- `data/releases/` 保存通过内容验证的不可变 Parquet release。
- `data/exports/` 保存从锁定 release 生成的可重建交付文件。
- 研究项目不得直接依赖 raw 或 working 数据。

## 代码与执行

- `code/python/`、`code/stata/`、`code/r/` 是固定语言目录，不再增加按阶段划分的子目录。
- 下载步骤只能使用 Python；清洗、构建和验证可以组合使用 Python、Stata 与 R。
- 使用编号文件名表达执行顺序，并在 `program.yml` 中登记实际 pipeline。
- 未在 pipeline 中使用的语言不构成运行环境依赖。

## 发布与证据

- Parquet 是唯一权威 release 格式；DTA、RDS 和 CSV 属于 export。
- release 通过 `release_id`、`schema_version` 和 `source_vintage` 分别记录发布、结构和来源版本。
- 已存在的 release 不得覆盖；修订必须使用新的 `release_id`。
- 文件存在或进程启动不是成功证据。发布必须检查内容、schema、主键、约束、hash 和完成状态。
- registry 只负责发现；研究项目必须锁定具体 release、表和必要的 view 版本。

## 项目记忆

- 完成任何实质文件变更后，在本目录根 `MEMORY.md` 追加简短、事实性的中文记录。
- 记录用户请求、变更文件、实际行为变化和剩余事项，不得编造验证结果。

