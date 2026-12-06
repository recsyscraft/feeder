# Feeder

RecSys Craft 的离线数据导入工具。输入来自同级 recommender-systems 仓库的数据准备流程。RS Engine 读取导入后的 Redis 热门榜、Redis 展示 snippet、Elasticsearch 标签索引和 Milvus 内容向量。用户和电影特征由 Feature Server 的 `LoadSampleData` 导入。

| 目标 | 输入 | 导入入口 |
| --- | --- | --- |
| Redis 热门榜 | movie_stats.jsonl | LoadPopularity |
| Redis 展示 snippet | movie_snippets.jsonl | LoadSnippets |
| Elasticsearch 标签索引 | movie_stats.jsonl | [es/](es/) |
| Milvus 内容向量 | movie_stats.jsonl | [milvus/](milvus/) |

打包产物是可执行 jar（`Main-Class` 为 `LoadPopularity`）。只跑热门榜时用 `java -jar`，其他导入工具用 `java -cp` 指定入口类：

```sh
mvn package
```

## Redis 热门榜

需要 Java 11 或以上、Maven 和可连接的 Redis。在本仓库根目录执行：

```sh
java -jar target/feeder-1.0-SNAPSHOT.jar ../recommender-systems/data/movielens-1m redis://localhost:6379/0 rs:ml1m:v1:popularity
```

第一个参数是包含 movie_stats.jsonl 的目录。导入程序先校验电影 ID 和热度分，再将数据写入临时 ZSET，最后原子替换目标键。目标键应与 rs-engine 的 POPULARITY_KEY 一致。

## Redis 展示 snippet

```sh
java -cp target/feeder-1.0-SNAPSHOT.jar org.recsyscraft.feeder.redis.LoadSnippets \
  ../recommender-systems/data/movielens-1m redis://localhost:6379/0 rs:ml1m:v1:snippets
```

输入是该目录下的 `movie_snippets.jsonl`（由 `tools/build_movie_snippets.py` 生成）。写入形态为一个 HASH：`field = movie_id`，`value = snippet 的紧凑 JSON`，校验整份文件后写入临时 HASH 再原子替换，目标键应与 rs-engine 的 SNIPPET_KEY 一致。在线链路从 snippet 获取展示字段。新增展示字段时，更新数据和 RS Engine 的输出白名单。

## Elasticsearch 标签索引

需要 Python 3、curl 和可连接的 Elasticsearch。[导入说明](es/README.md)包含索引创建、Bulk 数据生成和 rs-engine 启用步骤。

## Milvus 内容向量

[导入说明](milvus/README.md)包含 collection、向量契约和在线召回配置。

## 贡献与许可证

构建与贡献见 [CONTRIBUTING.md](CONTRIBUTING.md)，依赖及数据说明见 [THIRD_PARTY.md](THIRD_PARTY.md)。

[MIT](LICENSE)
