# 贡献指南

需要 JDK 11 或以上及 Maven。在仓库根目录运行 `mvn verify`。
Java 使用四空格缩进，导入工具的输入格式和命令行参数变更须同步 README。

联调需要 Redis、Elasticsearch 或 Milvus，命令见 README 及各导入目录说明。使用独立测试实例和键空间；导入会替换目标键或写入目标索引，不要使用生产数据验证。

Pull Request 请说明输入样例、验证命令和预期写入结果。不要提交凭据或下载数据。
