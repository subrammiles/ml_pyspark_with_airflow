from datetime import datetime

from airflow import DAG

try:  # Airflow 3
    from airflow.providers.standard.operators.python import PythonOperator
except ImportError:  # Airflow 2
    from airflow.operators.python import PythonOperator

# etl_spark.py must sit next to this DAG file in the dags/ folder
# (this repo keeps a copy as etl_spark_backup.py).
from etl_spark import run_etl

with DAG(
    dag_id="spark_etl_pipeline",
    start_date=datetime(2024, 1, 1),
    schedule="@daily",          # `schedule_interval` was removed in Airflow 3
    catchup=False,
) as dag:

    spark_task = PythonOperator(
        task_id="run_spark_etl",
        python_callable=run_etl
    )

    spark_task
