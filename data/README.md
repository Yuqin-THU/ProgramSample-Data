# 数据生命周期

数据按 raw、working、releases 和 exports 分层。生产数据通常位于外部存储，本目录只保留边界说明。研究项目应读取锁定的 release 或带 manifest 的 export，不得直接消费 raw 或 working 文件。

