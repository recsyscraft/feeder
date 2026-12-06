package org.recsyscraft.feeder.redis;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import io.lettuce.core.LettuceFutures;
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import java.util.logging.Logger;

/**
 * Explicit CLI import: atomically replace one snippet HASH after validating the complete file.
 *
 * <p>Hash layout: field = movie_id, value = compact JSON of the display payload. rs-engine reads it
 * with a single HMGET per request and never joins it with ranking features.
 */
public final class LoadSnippets {

    private static final Logger logger = Logger.getLogger(LoadSnippets.class.getName());

    private LoadSnippets() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: LoadSnippets DATA_DIR REDIS_URI SNIPPET_KEY");
        }

        ObjectMapper json = new ObjectMapper();
        Map<String, String> snippets = new LinkedHashMap<>();
        try (BufferedReader reader =
                Files.newBufferedReader(Path.of(args[0], "movie_snippets.jsonl"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isBlank()) {
                    continue;
                }

                JsonNode row = json.readTree(line);
                String id = row.path("movie_id").asText();
                JsonNode snippet = row.get("snippet");
                if (id.isBlank() || snippet == null || !snippet.isObject()) {
                    throw new IOException("Invalid snippet row");
                }

                if (snippets.put(id, json.writeValueAsString(snippet)) != null) {
                    throw new IOException("Duplicate snippet movie_id: " + id);
                }
            }
        }

        if (snippets.isEmpty()) {
            throw new IOException("Empty snippet data");
        }

        RedisClient client = RedisClient.create(args[1]);
        String staging = args[2] + ":import:" + UUID.randomUUID();
        try (var connection = client.connect()) {
            try {
                List<RedisFuture<?>> futures = new ArrayList<>(snippets.size());
                connection.setAutoFlushCommands(false);
                var async = connection.async();
                for (var entry : snippets.entrySet()) {
                    futures.add(async.hset(staging, entry.getKey(), entry.getValue()));
                }

                connection.flushCommands();
                if (!LettuceFutures.awaitAll(
                        30, TimeUnit.SECONDS, futures.toArray(new RedisFuture[0]))) {
                    throw new IOException("Snippet import timed out");
                }

                // Re-enable auto-flush before the synchronous swap, otherwise RENAME stays
                // buffered and the sync call blocks until the command timeout.
                connection.setAutoFlushCommands(true);

                connection.sync().rename(staging, args[2]);
                logger.info("Loaded " + snippets.size() + " movie snippets into " + args[2]);
            } finally {
                connection.setAutoFlushCommands(true);
                connection.sync().del(staging);
            }

        } finally {
            client.shutdown();
        }
    }
}
