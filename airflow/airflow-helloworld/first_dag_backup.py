from datetime import datetime

from airflow import DAG

try:  # Airflow 3
    from airflow.providers.standard.operators.python import PythonOperator
except ImportError:  # Airflow 2
    from airflow.operators.python import PythonOperator


def print_hello():
    print("Hello from Airflow!")


def print_world():
    print("World from Airflow!")


with DAG(
    dag_id="my_first_dag",
    start_date=datetime(2024, 1, 1),
    schedule="@daily",          # `schedule_interval` was removed in Airflow 3; `schedule` works in 2.4+ and 3
    catchup=False,
    tags=["tutorial"],
) as dag:

    task1 = PythonOperator(
        task_id="print_hello",
        python_callable=print_hello
    )

    task2 = PythonOperator(
        task_id="print_world",
        python_callable=print_world
    )

    task1 >> task2
