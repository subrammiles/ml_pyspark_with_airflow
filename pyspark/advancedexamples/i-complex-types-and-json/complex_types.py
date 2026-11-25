"""Nested data: arrays, structs, maps, explode, and parsing JSON strings.

Event and API data is often nested. Spark can keep nested columns and
flatten them when needed.
"""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, DoubleType, IntegerType, StringType, StructField, StructType

spark = (SparkSession.builder.appName("ComplexTypes").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

orders = spark.createDataFrame(
    [(1, "Asha", ["laptop", "mouse"], {"source": "web", "coupon": "NEW10"}),
     (2, "Ben", ["phone"], {"source": "app"}),
     (3, "Chen", [], {"source": "web"})],
    "order_id INT, customer STRING, items ARRAY<STRING>, meta MAP<STRING, STRING>",
)
orders.printSchema()

# Arrays
orders.select(
    "order_id",
    F.size("items").alias("n_items"),
    F.array_contains("items", "phone").alias("has_phone"),
    # 1-based index. Spark 4 runs in ANSI mode: element_at RAISES an error on an
    # empty array, try_element_at returns null instead.
    F.try_element_at("items", F.lit(1)).alias("first_item"),
).show()

# explode: one row per array element (rows with empty arrays disappear)
orders.select("order_id", F.explode("items").alias("item")).show()
# explode_outer keeps rows with empty or null arrays
orders.select("order_id", F.explode_outer("items").alias("item")).show()

# Back again: collect_list aggregates rows into an array
(orders.select("customer", F.explode("items").alias("item"))
       .groupBy("customer").agg(F.collect_list("item").alias("items")).show())

# Maps: look up keys
orders.select("order_id", F.col("meta")["source"].alias("source"),
              F.col("meta").getItem("coupon").alias("coupon")).show()

# Parsing JSON strings (e.g. a column of raw API responses)
raw = spark.createDataFrame(
    [('{"user": {"id": 7, "country": "IN"}, "cart": [{"sku": "A1", "price": 9.5}, {"sku": "B2", "price": 20.0}]}',),
     ('{"user": {"id": 9, "country": "US"}, "cart": [{"sku": "C3", "price": 5.0}]}',)],
    ["payload"],
)
schema = StructType([
    StructField("user", StructType([StructField("id", IntegerType()), StructField("country", StringType())])),
    StructField("cart", ArrayType(StructType([StructField("sku", StringType()), StructField("price", DoubleType())]))),
])
parsed = raw.select(F.from_json("payload", schema).alias("data"))
parsed.printSchema()

# Structs: reach inside with dot notation; flatten with select
flat = parsed.select(
    F.col("data.user.id").alias("user_id"),
    F.col("data.user.country").alias("country"),
    F.explode("data.cart").alias("line"),
).select("user_id", "country", "line.sku", "line.price")
flat.show()

# Higher-order functions work on arrays without exploding them
parsed.select(
    F.col("data.user.id").alias("user_id"),
    F.aggregate("data.cart", F.lit(0.0), lambda acc, x: acc + x["price"]).alias("cart_total"),
    F.transform("data.cart", lambda x: x["sku"]).alias("skus"),
).show()

# And the reverse: build JSON from columns
flat.select(F.to_json(F.struct("user_id", "sku", "price")).alias("json")).show(truncate=False)

spark.stop()
