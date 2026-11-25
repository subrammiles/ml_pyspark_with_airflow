"""Performance basics: partitions, shuffles, repartition vs coalesce, caching,
adaptive query execution (AQE), and why built-in functions beat Python UDFs.
"""
import time

from pyspark import StorageLevel
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (SparkSession.builder.appName("Performance").master("local[4]")
         .config("spark.ui.showConsoleProgress", "false")
         .config("spark.sql.shuffle.partitions", "8")   # default 200 is too many for small local data
         .getOrCreate())
spark.sparkContext.setLogLevel("ERROR")


def timed(label, fn):
    start = time.perf_counter()
    result = fn()
    print(f"{label:<45} {time.perf_counter() - start:6.2f}s")
    return result


df = spark.range(0, 3_000_000).select(
    "id",
    (F.col("id") % 1000).alias("customer_id"),
    (F.rand(seed=7) * 100).alias("amount"),
)

# 1) Partitions = units of parallel work (one task per partition)
print("Partitions after range():", df.rdd.getNumPartitions())
print("After repartition(16):   ", df.repartition(16).rdd.getNumPartitions(), "(full shuffle)")
print("After coalesce(2):       ", df.coalesce(2).rdd.getNumPartitions(), "(merges, no shuffle)")
# repartition: increase or rebalance (shuffles all data); coalesce: reduce cheaply.
# repartition("customer_id") co-locates rows with the same key (useful before writes/joins).

# 2) Shuffles happen on groupBy, join, distinct, orderBy, repartition
agg = df.groupBy("customer_id").agg(F.sum("amount").alias("total"))
print("\nspark.sql.shuffle.partitions setting:", spark.conf.get("spark.sql.shuffle.partitions"))
print("Partitions after groupBy:", agg.rdd.getNumPartitions(),
      "(AQE merged the small shuffle partitions at runtime; see 5 below)")

# 3) Cache when you reuse the same DataFrame in several actions
expensive = df.withColumn("score", F.sqrt("amount") * F.log1p("id")).filter("score > 50")
timed("count #1 (computed from scratch)", expensive.count)
timed("count #2 (computed again)", expensive.count)
expensive.persist(StorageLevel.MEMORY_AND_DISK)   # cache() = MEMORY_AND_DISK for DataFrames
timed("count #3 (fills the cache)", expensive.count)
timed("count #4 (read from cache)", expensive.count)
expensive.unpersist()   # free memory when done

# 4) Built-in functions vs a Python UDF doing the same thing
upper_udf = F.udf(lambda s: s.upper() if s else None, "string")
names = spark.range(0, 1_000_000).select(F.concat(F.lit("user_"), F.col("id")).alias("name"))
timed("built-in upper()", lambda: names.select(F.upper("name").alias("u")).agg(F.max("u")).first())
timed("Python UDF upper()", lambda: names.select(upper_udf("name").alias("u")).agg(F.max("u")).first())
# Python UDFs move every row from the JVM to Python and back. If you need
# Python, prefer pandas UDFs (see j-pandas-udf).

# 5) Adaptive Query Execution (on by default since Spark 3.2): at runtime Spark
#    merges tiny shuffle partitions, switches to broadcast joins, and splits skewed ones.
print("\nAQE enabled:", spark.conf.get("spark.sql.adaptive.enabled"))

# 6) Filter and select early: less data moves through every later step.
#    With Parquet, Spark pushes filters and column selection down to the file reader.

spark.stop()
