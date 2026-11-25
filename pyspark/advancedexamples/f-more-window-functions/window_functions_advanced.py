"""More window functions: row_number vs rank vs dense_rank, lag/lead,
running totals, moving averages, and "latest record per key".
"""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window

spark = (SparkSession.builder.appName("WindowFunctions").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

sales = spark.createDataFrame(
    [("Pune", "2025-01-01", 100), ("Pune", "2025-01-02", 120), ("Pune", "2025-01-03", 120),
     ("Pune", "2025-01-04", 90), ("Pune", "2025-01-05", 150),
     ("Delhi", "2025-01-01", 200), ("Delhi", "2025-01-02", 180), ("Delhi", "2025-01-03", 220),
     ("Delhi", "2025-01-04", 220), ("Delhi", "2025-01-05", 260)],
    ["city", "date", "revenue"],
).withColumn("date", F.to_date("date"))

by_city_date = Window.partitionBy("city").orderBy("date")
by_city_revenue = Window.partitionBy("city").orderBy(F.col("revenue").desc())

# 1) Ranking: how ties are handled
sales.select(
    "city", "date", "revenue",
    F.row_number().over(by_city_revenue).alias("row_number"),  # 1,2,3,4 (ties broken arbitrarily)
    F.rank().over(by_city_revenue).alias("rank"),              # 1,2,2,4 (gap after tie)
    F.dense_rank().over(by_city_revenue).alias("dense_rank"),  # 1,2,2,3 (no gap)
).orderBy("city", "rank").show()

# 2) lag / lead: previous and next row, e.g. day-over-day change
sales.select(
    "city", "date", "revenue",
    F.lag("revenue").over(by_city_date).alias("prev_day"),
    F.lead("revenue").over(by_city_date).alias("next_day"),
    (F.col("revenue") - F.lag("revenue").over(by_city_date)).alias("change"),
).orderBy("city", "date").show()

# 3) Running total and 3-day moving average with an explicit frame
running = by_city_date.rowsBetween(Window.unboundedPreceding, Window.currentRow)
last3 = by_city_date.rowsBetween(-2, Window.currentRow)
sales.select(
    "city", "date", "revenue",
    F.sum("revenue").over(running).alias("running_total"),
    F.round(F.avg("revenue").over(last3), 1).alias("moving_avg_3d"),
).orderBy("city", "date").show()

# 4) Share of total within the group (window without orderBy = whole partition)
whole_city = Window.partitionBy("city")
sales.select(
    "city", "date", "revenue",
    F.round(F.col("revenue") / F.sum("revenue").over(whole_city) * 100, 1).alias("pct_of_city"),
).orderBy("city", "date").show()

# 5) Latest record per key: a very common data-engineering task
customers = spark.createDataFrame(
    [(1, "a@old.com", "2024-01-01"), (1, "a@new.com", "2025-03-01"),
     (2, "b@mail.com", "2024-06-10"), (3, "c@one.com", "2023-02-02"), (3, "c@two.com", "2024-12-24")],
    ["customer_id", "email", "updated_at"],
)
latest = Window.partitionBy("customer_id").orderBy(F.col("updated_at").desc())
(customers.withColumn("rn", F.row_number().over(latest))
          .filter(F.col("rn") == 1).drop("rn")
          .orderBy("customer_id").show())

spark.stop()
