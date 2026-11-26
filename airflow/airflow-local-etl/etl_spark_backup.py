from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, round as spark_round

# Resolve data/ relative to this file, so the job works no matter which
# directory Airflow (or you) start it from.
DATA_DIR = Path(__file__).resolve().parent / "data"


def run_etl():
    spark = SparkSession.builder \
        .appName("SimpleETL") \
        .master("local[*]") \
        .getOrCreate()

    # Read CSV
    df = spark.read.csv(str(DATA_DIR / "raw.csv"), header=True, inferSchema=True)

    # Transform: Keep only adults
    df_filtered = df.filter(col("age") >= 18)

    # Transform: Increase salary by 10%
    df_transformed = df_filtered.withColumn(
        "salary",
        spark_round(col("salary") * 1.1, 2)   # round: 50000 * 1.1 = 55000.00000000001 in floating point
    )

    # Save output
    df_transformed.write.mode("overwrite").csv(
        str(DATA_DIR / "processed.csv"),
        header=True
    )

    spark.stop()


if __name__ == "__main__":
    run_etl()
