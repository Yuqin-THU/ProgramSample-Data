# 项目记忆

本文件记录通过 Codex 会话完成的实质性项目工作。条目应简短、事实明确，便于后续会话快速了解实际变更。

## 条目

## 2026-08-01 - 建立数据产品模板
- Request: 构建一个中文数据产品级模板；每个 program 一个仓库，代码按 Python、Stata、R 扁平组织，Parquet 为权威不可变格式，并支持从同一 release 生成多个项目 export。
- Files changed: 新增或更新本目录的 `AGENTS.md`、`README.md`、契约 YAML、路径配置、代码、测试、验证器、数据层说明和项目记忆。
- Changes made: 实现 Python 下载和多语言编排、raw SHA-256 完整性检查、Parquet 候选验证、不可变 release、版本化 DTA view export、registry entry 生成与中文验证报告。18 项单元测试和 `scripts/validate_template.ps1` 均通过；模板数据目录没有生成载荷残留。
- Remaining TODOs: 独立 registry 仓库不在首版范围内；复制模板后需替换合成来源、schema、view、维护者和本地路径配置。

## 2026-08-02 - 通用化独立 Data program 测试契约
- Request: 让实时引用 `Data/` 的个人 skill 可以设置新 program 身份，并让复制后的 Data program 作为独立仓库通过测试。
- Files changed: `tests/test_registry.py`、`tests/test_contracts.py`、`MEMORY.md`。
- Changes made: registry 测试改为从 `program.yml` 读取 `program_id`；文档契约测试改为验证本仓库的独立数据产品规则，不再读取父目录文件。源模板 18 项测试通过，真实复制后的 Data program 单元测试和结构验证均通过。
- Remaining TODOs: 无；独立 registry 服务仍属于模板首版以外的后续工作。

## 2026-08-10 - 初始化独立 Git 仓库
- Request: 将 Data 示例初始化为可分享的独立 Git 仓库。
- Files changed: `.git/` 元数据和 `MEMORY.md`。
- Changes made: 在 Data 模板根目录初始化 Git；现有 `.gitignore` 继续生效。
- Remaining TODOs: 创建初始提交并推送到远程仓库。

## 2026-08-10 - 绑定公开 GitHub 仓库
- Request: 将独立 Data 示例绑定到 GitHub。
- Files changed: `.git/config` 和 `MEMORY.md`。
- Changes made: 创建公开仓库 `Yuqin-THU/ProgramSample-Data`，并将其配置为本地 `origin`。
- Remaining TODOs: 创建初始提交并推送到 GitHub。

## 2026-08-10 - 发布初始仓库快照
- Request: 创建初始提交并推送到 GitHub。
- Files changed: Git 历史、默认分支和 `MEMORY.md`。
- Changes made: 公开发布前检查未发现凭据或大文件；18 项单元测试和模板验证均通过；初始快照提交到 `main` 并推送至 `origin`。
- Remaining TODOs: 无。
