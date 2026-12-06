package org.recsyscraft.feeder.redis;

import com.fasterxml.jackson.databind.ObjectMapper;

import io.lettuce.core.RedisClient;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

import java.util.logging.Logger;

/**
 * Explicit CLI import: atomically replace one popularity ZSET after validating the complete file.
 */
public final class LoadPopularity {

    private static final Logger logger = Logger.getLogger(LoadPopularity.class.getName());

    private LoadPopularity() {}

    public static void main(String[] args) throws IOException {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: LoadPopularity DATA_DIR REDIS_URI POPULARITY_KEY");
        }

        Map<String, Double> scores = new LinkedHashMap<>();
        ObjectMapper json = new ObjectMapper();
        try (BufferedReader reader =
                Files.newBufferedReader(Path.of(args[0], "movie_stats.jsonl"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                var row = json.readTree(line);
                String id = row.path("movie_id").asText();
                if (id.isBlank() || !row.path("popularity_score").isNumber()) {
                    throw new IOException("Invalid popularity row");
                }

                double score = row.get("popularity_score").doubleValue();
                if (!Double.isFinite(score) || scores.put(id, score) != null) {
                    throw new IOException("Invalid or duplicate popularity ID");
                }
            }
        }

        if (scores.isEmpty()) {
            throw new IOException("Empty popularity data");
        }

        RedisClient client = RedisClient.create(args[1]);
        String staging = args[2] + ":import:" + UUID.randomUUID();
        try (var connection = client.connect()) {
            try {
                for (var entry : scores.entrySet()) {
                    connection.sync().zadd(staging, entry.getValue(), entry.getKey());
                }

                connection.sync().rename(staging, args[2]);
                logger.info(
                        "Loaded " + scores.size() + " popularity entries into " + args[2]);
            } finally {
                connection.sync().del(staging);
            }

        } finally {
            client.shutdown();
        }
    }
}
