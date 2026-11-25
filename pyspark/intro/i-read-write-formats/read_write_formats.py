"""Reading and writing data: CSV, JSON, Parquet, save modes, and partitioned output.

Parquet is the usual choice for analytics: columnar, compressed, keeps the
schema, and lets Spark read only the columns and partitions a query needs.
"""
import shutil
import tempfile
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (SparkSession.builder.appName("ReadWriteFormats").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")
out = Path(tempfile.mkdtemp())   # temporary folder for this example

sales = spark.createDataFrame(
    [("2025-01-03", "Pune", "laptop", 2, 55000.0), ("2025-01-03", "Delhi", "phone", 5, 18000.0),
     ("2025-02-11", "Pune", "phone", 3, 17500.0), ("2025-02-15", "Delhi", "laptop", 1, 60000.0),
     ("2025-03-01", "Pune", "tablet", 4, 25000.0)],
    ["date", "city", "product", "qty", "price"],
).withColumn("date", F.to_date("date")).withColumn("month", F.date_format("date", "yyyy-MM"))

# CSV: human-readable, but no types and slow for big data
sales.write.mode("overwrite").option("header", True).csv(str(out / "sales_csv"))
back = spark.read.option("header", True).option("inferSchema", True).csv(str(out / "sales_csv"))
print("CSV read back, types guessed:")
back.printSchema()
# Look at "month": inferSchema guessed TIMESTAMP for text like "2025-01".
# Guessing can be wrong; for real pipelines, pass an explicit schema.

# JSON lines: one JSON object per line; handles nested data
sales.write.mode("overwrite").json(str(out / "sales_json"))
print("JSON line:", (next((out / "sales_json").glob("part-*.json"))).read_text().splitlines()[0])

# Parquet: schema and types are stored in the file
sales.write.mode("overwrite").parquet(str(out / "sales_parquet"))
print("\nParquet read back, exact types kept:")
spark.read.parquet(str(out / "sales_parquet")).printSchema()

# Output is a FOLDER of part files, one per partition
files = sorted(p.name for p in (out / "sales_parquet").iterdir() if not p.name.startswith("."))
print(f"Files in the parquet folder ({len(files)}):", files[:3], "...")
# _SUCCESS marks a completed write; hidden .crc files are checksums.

# Partitioned output: one sub-folder per value of the column
sales.write.mode("overwrite").partitionBy("month").parquet(str(out / "sales_by_month"))
print("\nPartition folders:", sorted(p.name for p in (out / "sales_by_month").iterdir() if p.is_dir()))

# Partition pruning: filtering on the partition column reads only matching folders
feb = spark.read.parquet(str(out / "sales_by_month")).filter(F.col("month") == "2025-02")
feb.show()
print("Plan shows PartitionFilters (only the 2025-02 folder is read):")
feb.explain()

# Save modes: overwrite, append, ignore, error (default: fail if the path exists)
sales.limit(1).write.mode("append").parquet(str(out / "sales_parquet"))
print("Rows after append:", spark.read.parquet(str(out / "sales_parquet")).count())
try:
    sales.write.parquet(str(out / "sales_parquet"))       # default mode = error
except Exception as e:
    print("Default mode refuses to overwrite:", type(e).__name__)

# Fewer, larger files: coalesce before writing small results
sales.coalesce(1).write.mode("overwrite").option("header", True).csv(str(out / "single_csv"))
print("coalesce(1) output files:", [p.name for p in (out / "single_csv").glob("part-*")])

# Other sources: spark.read.jdbc (databases), .orc, .text, Delta Lake / Iceberg tables,
# and cloud paths such as s3a://bucket/path (with the right connector).
spark.stop()
shutil.rmtree(out)
