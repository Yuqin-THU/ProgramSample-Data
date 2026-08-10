# 数据字典

## 权威表

模板发布 `entity_period.parquet`，用于演示一张带复合主键的标准化表。实际 program 的权威字段以根目录 `schema.yml` 为机器可读事实来源，本文件负责提供面向研究者的中文解释。

| 字段 | 类型 | 含义 | 约束 |
| --- | --- | --- | --- |
| `entity_id` | string | 实体的稳定示例标识符 | 非缺失，和 `period` 共同唯一 |
| `period` | int64 | 示例观测期 | 非缺失 |
| `value` | double | 示例数值 | 非缺失 |
| `category` | string | 示例类别 | `core` 或 `other` |

实例化后必须同步更新表说明、变量定义、单位、主键、缺失值规则和必要的跨表关系。

