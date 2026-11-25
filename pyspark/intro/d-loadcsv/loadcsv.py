from pathlib import Path

BASE = Path(__file__).resolve().parent  # files next to this script, wherever you run it from

from pyspark.sql import SparkSession
spark = SparkSession.builder \
    .appName("EndSessionExample") \
    .getOrCreate()

df = spark.read.csv(str(BASE / "data.csv"))
df.show()  # the header line became a data row, and columns are named _c0, _c1

# header=True uses the first line as column names; inferSchema=True detects types
df = spark.read.csv(str(BASE / "data.csv"), header=True, inferSchema=True)
df.show()
df.printSchema()  # Age is now an integer, not a string
spark.stop()





