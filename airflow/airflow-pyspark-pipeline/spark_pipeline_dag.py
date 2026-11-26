"""A daily data pipeline: Airflow orchestrates, Spark does the heavy lifting.

  generate_raw_file -> spark_transform -> quality_check -> publish_report

Each run works on its own date ({{ ds }}), so re-running a day or backfilling
past days overwrites just that day's output (an idempotent pipeline).

Setup: copy this file AND spark_jobs.py into $AIRFLOW_HOME/dags/. Needs
pyspark, pandas and pyarrow in Airflow's environment, and Java 17 or 21.
Quick local test without the scheduler:  python spark_pipeline_dag.py
"""
from datetime import datetime, timedelta
from pathlib import Path

try:  # Airflow 3
    from airflow.sdk import dag, task
except ImportError:  # Airflow 2
    from airflow.decorators import dag, task

from spark_jobs import check_quality, generate_raw_orders, spark_transform

DATA = Path(__file__).resolve().parent / "data"


@dag(
    dag_id="spark_orders_pipeline",
    start_date=datetime(2025, 1, 1),
    schedule="0 6 * * *",              # every day at 06:00
    catchup=False,
    max_active_runs=1,                  # one Spark job at a time on a laptop
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["spark", "etl"],
)
def spark_orders_pipeline():

    @task
    def generate_raw_file(ds=None) -> str:
        # In production this step is usually a sensor that WAITS for the file
        # (e.g. S3KeySensor / FileSensor) instead of creating it.
        return generate_raw_orders(str(DATA / f"raw/orders_{ds}.csv"), ds)

    @task(execution_timeout=timedelta(minutes=30))   # kill the task if Spark hangs
    def transform(raw_path: str, ds=None) -> str:
        out = str(DATA / f"processed/city_metrics/{ds}")
        spark_transform(raw_path, out)
        return out                                     # pass the PATH, not the data

    @task
    def quality_check(output_path: str) -> str:
        check_quality(output_path, min_rows=3)          # raises -> task fails -> no report
        return output_path

    @task
    def publish_report(output_path: str, ds=None):
        import pandas as pd
        df = pd.read_parquet(output_path)
        print(f"Report for {ds}: total revenue {df['revenue'].sum():,.2f} across {len(df)} cities")

    publish_report(quality_check(transform(generate_raw_file())))


dag_object = spark_orders_pipeline()

if __name__ == "__main__":
    dag_object.test()

# On a real cluster, run the Spark step with SparkSubmitOperator
# (pip install apache-airflow-providers-apache-spark), a Databricks / EMR
# operator, or a KubernetesPodOperator, so Spark does not run inside the
# Airflow worker itself.
