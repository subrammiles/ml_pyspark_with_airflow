"""Structured Streaming: the same DataFrame API, applied to data that keeps arriving.

Spark treats a stream as a table that grows. Each trigger processes the new
rows (a micro-batch) and updates the result. Here a folder receives new JSON
files while the query runs; in production the source is often Kafka.
"""
import json
import shutil
import tempfile
import time
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (SparkSession.builder.appName("Streaming").master("local[2]")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.sql.shuffle.partitions", "4").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

base = Path(tempfile.mkdtemp())
incoming, checkpoint = base / "incoming", base / "checkpoint"
incoming.mkdir()


def drop_file(batch_no, events):
    """Simulate a system writing a new file of events."""
    path = incoming / f"events_{batch_no}.json"
    path.write_text("\n".join(json.dumps(e) for e in events))


# Streams need a schema up front
schema = "event_time TIMESTAMP, page STRING, user STRING"
events = spark.readStream.schema(schema).json(str(incoming))
print("Is streaming:", events.isStreaming)

# A normal-looking aggregation: page views per page
page_counts = events.groupBy("page").agg(F.count("*").alias("views"), F.approx_count_distinct("user").alias("users"))

query = (page_counts.writeStream
         .outputMode("complete")          # rewrite the full result each trigger
         .format("memory")                # keep results in an in-memory table (for demos)
         .queryName("page_counts")
         .option("checkpointLocation", str(checkpoint))   # lets a query restart where it stopped
         .trigger(processingTime="1 second")
         .start())

batches = [
    [{"event_time": "2025-06-01T10:00:01", "page": "/home", "user": "u1"},
     {"event_time": "2025-06-01T10:00:02", "page": "/cart", "user": "u2"}],
    [{"event_time": "2025-06-01T10:00:05", "page": "/home", "user": "u3"},
     {"event_time": "2025-06-01T10:00:06", "page": "/home", "user": "u1"}],
    [{"event_time": "2025-06-01T10:00:09", "page": "/checkout", "user": "u2"}],
]
for i, batch in enumerate(batches, 1):
    drop_file(i, batch)
    query.processAllAvailable()           # wait until Spark has processed the new file
    print(f"\nAfter file {i}:")
    spark.sql("SELECT * FROM page_counts ORDER BY views DESC, page").show()

print("Last progress: rows in last batch =", query.lastProgress["numInputRows"])
query.stop()

# Windowed aggregation over EVENT time, with a watermark for late data
windowed = (spark.readStream.schema(schema).json(str(incoming))
            .withWatermark("event_time", "10 seconds")      # accept events up to 10s late
            .groupBy(F.window("event_time", "5 seconds"), "page").count())
q2 = (windowed.writeStream.outputMode("update").format("memory").queryName("windows")
      .option("checkpointLocation", str(base / "checkpoint2")).start())
q2.processAllAvailable()
print("Views per 5-second window:")
spark.sql("SELECT window.start, window.end, page, count FROM windows ORDER BY window.start, page").show(truncate=False)
q2.stop()

# Output modes: append (only new final rows), update (changed rows), complete (whole table).
# Real sinks: Kafka, files/Parquet, Delta tables, or foreachBatch for custom writes.
spark.stop()
time.sleep(0.5)
shutil.rmtree(base)
