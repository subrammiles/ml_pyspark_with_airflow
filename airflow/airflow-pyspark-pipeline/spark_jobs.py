"""The work each pipeline step does. Kept separate from the DAG file so it can
be tested on its own (python spark_jobs.py) and the DAG stays small.
"""
import csv
import random
from pathlib import Path


def generate_raw_orders(path: str, run_date: str, n: int = 500) -> str:
    """Simulate the daily file that lands from an upstream system."""
    random.seed(run_date)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["order_id", "customer_id", "city", "amount", "status"])
        for i in range(n):
            amount = round(random.uniform(5, 500), 2) if random.random() > 0.03 else ""  # some missing
            writer.writerow([i, random.randint(1, 80), random.choice(["Pune", "Delhi", "Mumbai"]),
                             amount, random.choice(["paid", "paid", "paid", "refunded"])])
    return path


def spark_transform(input_path: str, output_path: str) -> dict:
    """Clean the raw file and write daily city metrics as Parquet."""
    from pyspark.sql import SparkSession
    from pyspark.sql import functions as F

    spark = (SparkSession.builder.appName("orders_daily").master("local[2]")
             .config("spark.ui.showConsoleProgress", "false").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        schema = "order_id INT, customer_id INT, city STRING, amount DOUBLE, status STRING"
        raw = spark.read.csv(input_path, header=True, schema=schema)
        clean = raw.filter(F.col("amount").isNotNull() & (F.col("status") == "paid"))
        metrics = clean.groupBy("city").agg(
            F.count("*").alias("orders"),
            F.round(F.sum("amount"), 2).alias("revenue"),
            F.countDistinct("customer_id").alias("customers"),
        )
        metrics.write.mode("overwrite").parquet(output_path)
        stats = {"raw_rows": raw.count(), "clean_rows": clean.count(), "cities": metrics.count()}
    finally:
        spark.stop()
    print("Spark job stats:", stats)
    return stats


def check_quality(output_path: str, min_rows: int = 1) -> None:
    """Fail the task (and therefore the run) if the output looks wrong."""
    import pandas as pd

    df = pd.read_parquet(output_path)
    problems = []
    if len(df) < min_rows:
        problems.append(f"expected at least {min_rows} rows, got {len(df)}")
    if df.isna().any().any():
        problems.append("output contains nulls")
    if (df["revenue"] <= 0).any():
        problems.append("non-positive revenue")
    if problems:
        raise ValueError("Data quality check failed: " + "; ".join(problems))
    print(f"Quality OK: {len(df)} rows\n{df.sort_values('revenue', ascending=False).to_string(index=False)}")


if __name__ == "__main__":
    base = Path(__file__).resolve().parent / "data"
    raw = generate_raw_orders(str(base / "raw/orders_2025-01-01.csv"), "2025-01-01")
    out = str(base / "processed/city_metrics/2025-01-01")
    spark_transform(raw, out)
    check_quality(out)
