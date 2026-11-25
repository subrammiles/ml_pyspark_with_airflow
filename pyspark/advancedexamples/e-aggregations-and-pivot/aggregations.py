"""Aggregations: groupBy with several metrics, conditional aggregates, pivot, rollup."""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (SparkSession.builder.appName("Aggregations").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

orders = spark.createDataFrame(
    [(1, "North", "laptop", "2025-01", 2, 1100.0, "paid"),
     (2, "North", "phone", "2025-01", 5, 400.0, "paid"),
     (3, "South", "laptop", "2025-01", 1, 1150.0, "refunded"),
     (4, "South", "phone", "2025-02", 3, 390.0, "paid"),
     (5, "North", "tablet", "2025-02", 2, 600.0, "paid"),
     (6, "South", "tablet", "2025-02", 4, 580.0, "paid"),
     (7, "North", "laptop", "2025-02", 1, 1080.0, "refunded"),
     (8, "East", "phone", "2025-02", 6, 410.0, "paid")],
    ["order_id", "region", "product", "month", "qty", "unit_price", "status"],
).withColumn("amount", F.col("qty") * F.col("unit_price"))

# 1) Several metrics in one pass
orders.groupBy("region").agg(
    F.count("*").alias("orders"),
    F.sum("amount").alias("revenue"),
    F.round(F.avg("amount"), 1).alias("avg_order"),
    F.max("amount").alias("largest"),
    F.countDistinct("product").alias("products"),
    F.collect_set("product").alias("product_list"),
).orderBy("region").show(truncate=False)

# 2) Conditional aggregation: sum/count only rows that match a condition
orders.groupBy("region").agg(
    F.sum(F.when(F.col("status") == "paid", F.col("amount")).otherwise(0)).alias("paid_revenue"),
    F.sum(F.when(F.col("status") == "refunded", 1).otherwise(0)).alias("refunds"),
).orderBy("region").show()

# 3) Group by several columns, then filter groups (SQL's HAVING)
(orders.groupBy("region", "month").agg(F.sum("amount").alias("revenue"))
       .filter(F.col("revenue") > 2000)
       .orderBy("region", "month").show())

# 4) Pivot: turn values of one column into columns (a cross-tab)
orders.groupBy("region").pivot("month", ["2025-01", "2025-02"]).agg(F.sum("amount")).na.fill(0).orderBy("region").show()
# Listing the pivot values (["2025-01", "2025-02"]) saves Spark an extra pass to find them.

# 5) rollup: subtotals per region AND a grand total (null = "all")
(orders.rollup("region", "product").agg(F.sum("amount").alias("revenue"))
       .orderBy(F.col("region").asc_nulls_last(), F.col("product").asc_nulls_last())
       .show())

# 6) Approximate distinct counts: much faster on huge data
print("approx_count_distinct(product):",
      orders.agg(F.approx_count_distinct("product")).first()[0])

# 7) Percentiles / median
orders.groupBy("product").agg(F.percentile_approx("amount", 0.5).alias("median_amount")).show()

spark.stop()
