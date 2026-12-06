# MovieLens 内容向量索引

需要 Python 3 和支持 REST v2 的 Milvus。以下命令在 feeder 根目录执行。

```sh
python milvus/load_movie_vectors.py ../recommender-systems/data/movielens-1m/movie_stats.jsonl
```

MILVUS_URL 默认是 http://localhost:19530，MILVUS_COLLECTION 默认是 ml1m_movie_content_v1。启用鉴权时通过 MILVUS_TOKEN 传入 token。脚本创建并加载 collection，然后按 movie_id 分批 upsert。重跑可覆盖相同 ID。更新完整数据快照时，使用新 collection，导入成功后再切换读侧配置。

## 向量契约

- 前 18 维是 MovieLens 类型，顺序与 rs-engine 的 MovieFeatureMapper.GENRES 一致。电影使用 multi-hot，用户使用 genre_pref 中的非负权重。
- 后 9 维是 1930s 至 2010s。电影年代或用户 fav_eras 命中的坐标权重为 0.25。未知或超出范围的年代不参与编码。
- 27 维 FloatVector 使用 FLAT 和 COSINE。没有有效坐标的电影跳过写入。没有有效偏好的用户跳过向量查询。
- movie_id 是字符串主键。popularity_score 用于在线特征服务降级时的热度排序。
- 导入从 movie_stats.jsonl 直接编码。读写双方使用同一维度定义，调整坐标、顺序或权重时需要重建索引并升级 collection 版本。

## 开启在线召回

导入完成后，让 rs-engine 的 online profile 使用同一个 MILVUS_URL 和 MILVUS_COLLECTION。需要鉴权时设置 MILVUS_TOKEN。将 movie-online/exp/default.parameters.json 的 milvus_vector_enabled 设为 true。默认配额 200，单路预算 150 ms，已拉取、已评分和屏蔽 ID 在 Milvus 查询中排除。

## 类型名归一化

`movie_stats.jsonl` 保留 MovieLens 原始写法（`Children's`），`GENRES` 枚举用 `Children`。
`load_movie_vectors.py` 编码前会归一，避免 Children 维恒为 0。
