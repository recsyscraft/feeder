"""Build and upsert the MovieLens content index using Milvus REST v2."""

import logging
import argparse
import json
import math
import os
import time
from urllib.request import Request, urlopen

# Must match rs-engine MovieFeatureMapper.GENRES and MilvusVectorSource.
GENRES = (
    "Action",
    "Adventure",
    "Animation",
    "Children",
    "Comedy",
    "Crime",
    "Documentary",
    "Drama",
    "Fantasy",
    "Film-Noir",
    "Horror",
    "Musical",
    "Mystery",
    "Romance",
    "Sci-Fi",
    "Thriller",
    "War",
    "Western",
)
ERAS = range(1930, 2020, 10)
BATCH_SIZE = 500

# movie_stats.jsonl keeps the raw MovieLens spelling ("Children's"), while the online
# reader (MovieFeatureMapper.GENRES) and user profiles use "Children". Normalize on the
# feeding side so the Children dimension actually fires; otherwise it stays 0 for ~6.5% of movies.
GENRE_ALIASES = {"Children's": "Children"}


logger = logging.getLogger(__name__)


def normalize_genres(genres):
    """Map raw MovieLens genre spellings onto the online reader's vocabulary."""
    return {GENRE_ALIASES.get(genre, genre) for genre in genres}


def read_movies(path):
    movies = {}
    with open(path, encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            row = json.loads(line)
            movie_id = str(row["movie_id"])
            genres = normalize_genres(row["genres"])
            year = row.get("year") or 0
            decade = year // 10 * 10
            score = row["popularity_score"]
            if (
                not movie_id.strip()
                or len(movie_id.encode("utf-8")) > 128
                or movie_id in movies
            ):
                raise ValueError(f"Invalid or duplicate movie ID: {movie_id!r}")
            if not math.isfinite(score):
                raise ValueError(f"Invalid popularity score for {movie_id}")
            movies[movie_id] = {
                "movie_id": movie_id,
                "popularity_score": score,
                "vector": [float(genre in genres) for genre in GENRES]
                + [0.25 if decade == era else 0.0 for era in ERAS],
            }
    return [movie for movie in movies.values() if any(movie["vector"])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movie_stats_jsonl")
    parser.add_argument(
        "--url", default=os.getenv("MILVUS_URL", "http://localhost:19530")
    )
    parser.add_argument(
        "--collection", default=os.getenv("MILVUS_COLLECTION", "ml1m_movie_content_v1")
    )
    args = parser.parse_args()
    movies = read_movies(args.movie_stats_jsonl)
    if not movies:
        parser.error("No movies with usable content vectors")

    headers = {"Content-Type": "application/json"}
    token = os.getenv("MILVUS_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    def post(endpoint, **fields):
        request = Request(
            f"{args.url.rstrip('/')}/v2/vectordb/{endpoint}",
            json.dumps(
                {"collectionName": args.collection, **fields}, allow_nan=False
            ).encode(),
            headers,
        )
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
        if result.get("code") != 0:
            raise RuntimeError(f"{endpoint} failed: {result}")
        return result.get("data", {})

    if not post("collections/has")["has"]:
        post(
            "collections/create",
            schema={
                "autoID": False,
                "enableDynamicField": False,
                "fields": [
                    {
                        "fieldName": "movie_id",
                        "dataType": "VarChar",
                        "isPrimary": True,
                        "elementTypeParams": {"max_length": "128"},
                    },
                    {
                        "fieldName": "vector",
                        "dataType": "FloatVector",
                        "elementTypeParams": {"dim": str(len(GENRES) + len(ERAS))},
                    },
                    {"fieldName": "popularity_score", "dataType": "Double"},
                ],
            },
            indexParams=[
                {
                    "fieldName": "vector",
                    "indexName": "vector_idx",
                    "metricType": "COSINE",
                    "params": {"index_type": "FLAT"},
                }
            ],
        )

    post("collections/load")
    deadline = time.monotonic() + 60
    while post("collections/get_load_state")["loadState"] != "LoadStateLoaded":
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Collection did not load: {args.collection}")
        time.sleep(1)

    for start in range(0, len(movies), BATCH_SIZE):
        batch = movies[start : start + BATCH_SIZE]
        result = post("entities/upsert", data=batch)
        if result.get("upsertCount") != len(batch):
            raise RuntimeError(f"Incomplete upsert at row {start}: {result}")
    logger.info("Upserted %d movie vectors into %s", len(movies), args.collection)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
