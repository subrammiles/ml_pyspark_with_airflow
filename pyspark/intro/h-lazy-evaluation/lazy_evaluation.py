"""Lazy evaluation: transformations build a plan; actions run it.

Transformations (select, filter, withColumn, join, groupBy...) return a new
DataFrame instantly without touching data. Actions (show, count, collect,
write...) make Spark optimize the whole plan and execute it.
"""
import time

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (SparkSession.builder.appName("LazyEvaluation").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

df = spark.range(0, 5_000_000).withColumn("value", F.rand(seed=1) * 100)

# Transformations: instant, nothing is computed yet
start = time.perf_counter()
result = (
    df.withColumn("bucket", (F.col("id") % 10).cast("int"))
      .filter(F.col("value") > 50)
      .groupBy("bucket")
      .agg(F.count("*").alias("n"), F.round(F.avg("value"), 2).alias("avg_value"))
)
print(f"Building the plan took {time.perf_counter() - start:.2f}s (no data processed yet)")

# Action: now Spark does the work
start = time.perf_counter()
result.orderBy("bucket").show()
print(f"The action took {time.perf_counter() - start:.2f}s")

# explain(): see what Spark will actually run. Read from the bottom up.
# Note the optimizer moved the filter before the aggregation, and the
# "Exchange" step: a SHUFFLE, where data moves between partitions (expensive).
result.explain()

# Common actions
print("count():", df.count())
print("first():", df.first())
print("take(2):", df.take(2))
# collect() brings ALL rows to the driver: only safe for small results.
small = result.collect()
print("collect() on a small result:", len(small), "rows")

# Each action re-runs the whole plan from the start. If you use the same
# DataFrame in several actions, cache it (see advancedexamples/h-performance-tuning).

# The Spark UI (http://localhost:4040 while a session runs) shows each job,
# its stages, and the shuffles between them.
spark.stop()
