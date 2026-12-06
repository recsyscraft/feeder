# MovieLens 标签倒排索引

每部电影对应一个 ES 文档。文档的 _id 和 movie_id 都使用字符串形式的 MovieLens ID。tags 来自 movie_stats.jsonl 的 genres，写入前会归一化 Children 类型。popularity_score 与 Redis 热度源使用同一份数据。

在此目录运行以下命令，将文件路径和 ES 地址替换为实际值。

```powershell
curl.exe --fail-with-body -X PUT "http://localhost:9200/ml1m-movie-tags-v1" -H "Content-Type: application/json" --data-binary "@ml1m-movie-tags-v1.json"
cmd /c "python build_bulk.py PATH_TO_MOVIE_STATS_JSONL ml1m-movie-tags-v1 > movies.bulk.ndjson"
curl.exe --fail-with-body -X POST "http://localhost:9200/_bulk?refresh=wait_for" -H "Content-Type: application/x-ndjson" --data-binary "@movies.bulk.ndjson"
```

检查 Bulk 响应的 errors 为 false。重复导入会按电影 ID 更新同一文档。全量切换到新数据版本时，可以创建新索引并将服务指向该索引。启用鉴权的集群需要为导入命令提供有相应写权限的凭据。

在 rs-engine 的 online profile 中设置 ES_URL、ES_TAG_INDEX 和可选的 ES_API_KEY，再将 movie-online/exp/default.parameters.json 中的 es_tag_enabled 设为 true。ES_URL 默认是 http://localhost:9200，ES_TAG_INDEX 默认是 ml1m-movie-tags-v1。ES_API_KEY 使用 Elasticsearch 返回的 encoded 值。

标签源每次最多取 200 条，排除已拉取、已评分和屏蔽的电影。没有 top_genres 时跳过 ES 请求。有多个标签命中时优先取命中数较多的电影，再按热度和电影 ID 排序。标签候选先占用合并配额，Redis 候选补充剩余位置。

## 类型名归一化

`movie_stats.jsonl` 保留 MovieLens 原始写法（`Children's`），而 rs-engine 的用户画像 `top_genres`
和 `MovieFeatureMapper.GENRES` 用 `Children`。`build_bulk.py` 写入前把 `Children's` 归一为
`Children`，否则相关电影的标签永远命中不到用户偏好。
