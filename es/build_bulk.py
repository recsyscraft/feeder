import json
import sys

# movie_stats.jsonl keeps the raw MovieLens spelling ("Children's") while rs-engine matches
# user top_genres ("Children") by exact term. Normalize here so the tag recall does not drop
# the ~6.5% of movies tagged "Children's".
GENRE_ALIASES = {"Children's": "Children"}


def normalize_genres(genres):
    return [GENRE_ALIASES.get(genre, genre) for genre in genres]


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python build_bulk.py MOVIE_STATS_JSONL INDEX")

    path, index = sys.argv[1:]
    with open(path, encoding="utf-8") as movies:
        for line in movies:
            if not line.strip():
                continue
            row = json.loads(line)
            movie_id = str(row["movie_id"])
            print(json.dumps({"index": {"_index": index, "_id": movie_id}}))
            print(
                json.dumps(
                    {
                        "movie_id": movie_id,
                        "tags": normalize_genres(row["genres"]),
                        "popularity_score": row["popularity_score"],
                    },
                    allow_nan=False,
                )
            )


if __name__ == "__main__":
    main()
