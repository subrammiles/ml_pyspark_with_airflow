from pathlib import Path

BASE = Path(__file__).resolve().parent  # files next to this script, wherever you run it from

from pyspark.sql import SparkSession
spark = SparkSession.builder \
    .appName("EndSessionExample") \
    .getOrCreate()

df = spark.read.csv(str(BASE / "data.csv"))

x=df.rdd.getNumPartitions()

print(x)

spark.stop()





