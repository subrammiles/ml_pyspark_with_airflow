"""Pandas UDFs: run Python/pandas code on Spark data in batches (vectorized).

A normal Python UDF is called once per ROW. A pandas UDF is called once per
BATCH of rows with a pandas Series, and data moves via Apache Arrow, which is
much faster. Needs: pip install pandas pyarrow
"""
import time

import pandas as pd
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (SparkSession.builder.appName("PandasUDF").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

df = spark.range(0, 2_000_000).select("id", (F.rand(seed=3) * 1000).alias("amount_usd"))


# 1) Row-at-a-time Python UDF
@F.udf("double")
def to_inr_udf(x):
    return x * 83.0 if x is not None else None


# 2) Vectorized pandas UDF: receives and returns a pandas Series
@F.pandas_udf("double")
def to_inr_pandas(x: pd.Series) -> pd.Series:
    return x * 83.0


df.select(F.sum("amount_usd")).first()   # warm-up, so the first timing is not penalised

for label, fn in [("built-in expression", F.col("amount_usd") * 83.0),
                  ("Python UDF (row by row)", to_inr_udf("amount_usd")),
                  ("pandas UDF (batches)", to_inr_pandas("amount_usd"))]:
    start = time.perf_counter()
    total = df.select(fn.alias("inr")).agg(F.sum("inr")).first()[0]
    print(f"{label:<26} {time.perf_counter() - start:5.2f}s  total={total:,.0f}")
# Order of preference: built-in functions > pandas UDF > Python UDF.

# 3) Grouped pandas function: run any pandas code per group with applyInPandas
readings = spark.createDataFrame(
    [("s1", 1, 20.0), ("s1", 2, 21.0), ("s1", 3, 35.0), ("s1", 4, 22.0),
     ("s2", 1, 50.0), ("s2", 2, 52.0), ("s2", 3, 51.0), ("s2", 4, 80.0)],
    ["sensor", "t", "value"],
)


def flag_outliers(pdf: pd.DataFrame) -> pd.DataFrame:
    """Mark readings more than 1.2 standard deviations from that sensor's mean."""
    z = (pdf["value"] - pdf["value"].mean()) / pdf["value"].std()
    return pdf.assign(z_score=z.round(2), outlier=z.abs() > 1.2)


(readings.groupBy("sensor")
         .applyInPandas(flag_outliers, schema="sensor string, t long, value double, z_score double, outlier boolean")
         .orderBy("sensor", "t").show())

# 4) Small results to pandas for plotting or reports (all rows go to the driver!)
summary = readings.groupBy("sensor").agg(F.avg("value").alias("avg")).toPandas()
print(type(summary).__name__, "\n", summary)

spark.stop()
