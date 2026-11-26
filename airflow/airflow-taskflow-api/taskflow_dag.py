"""Airflow essentials with the TaskFlow API.

Covers: @dag / @task decorators, passing data between tasks (XCom),
default_args with retries, params, Jinja templating ({{ ds }}), a BashOperator,
branching, trigger rules, and testing a DAG locally with dag.test().

Works with Airflow 2.4+ and Airflow 3. Copy this file into $AIRFLOW_HOME/dags/,
or run it directly to execute one test run:  python taskflow_dag.py
"""
import random
from datetime import datetime, timedelta

try:  # Airflow 3
    from airflow.sdk import dag, task
    from airflow.providers.standard.operators.bash import BashOperator
    from airflow.providers.standard.operators.empty import EmptyOperator
except ImportError:  # Airflow 2
    from airflow.decorators import dag, task
    from airflow.operators.bash import BashOperator
    from airflow.operators.empty import EmptyOperator

default_args = {
    "owner": "data-team",
    "retries": 2,                          # re-run a failed task up to 2 times
    "retry_delay": timedelta(seconds=5),   # wait between attempts (minutes in real life)
}


@dag(
    dag_id="taskflow_sales_report",
    start_date=datetime(2025, 1, 1),
    schedule="@daily",                     # cron strings like "0 6 * * *" also work
    catchup=False,                         # don't run every missed day since start_date
    default_args=default_args,
    params={"min_order_value": 50},        # can be changed when triggering manually
    tags=["tutorial", "taskflow"],
)
def sales_report():

    @task
    def extract() -> list[dict]:
        """Pretend to call an API. The return value is stored as an XCom."""
        random.seed(1)
        return [{"order_id": i, "region": random.choice(["north", "south"]),
                 "amount": round(random.uniform(10, 200), 2)} for i in range(1, 21)]

    @task
    def transform(orders: list[dict], params=None) -> dict:
        """Receives extract()'s output automatically. Small data only: XComs
        live in Airflow's database, so pass file paths for anything large."""
        threshold = params["min_order_value"]
        kept = [o for o in orders if o["amount"] >= threshold]
        totals = {}
        for o in kept:
            totals[o["region"]] = round(totals.get(o["region"], 0) + o["amount"], 2)
        print(f"Kept {len(kept)} of {len(orders)} orders (min value {threshold})")
        return {"orders": len(kept), "totals": totals}

    @task.branch
    def choose_path(summary: dict) -> str:
        """Return the task_id to run next; the other branch is skipped."""
        return "alert_big_day" if summary["orders"] >= 15 else "normal_day"

    @task
    def alert_big_day():
        print("Big sales day! (in real life: send a Slack message or email)")

    normal_day = EmptyOperator(task_id="normal_day")

    # Templating: {{ ds }} is the run's logical date (YYYY-MM-DD)
    archive = BashOperator(
        task_id="archive",
        bash_command='echo "Archiving report for {{ ds }} (run id: {{ run_id }})"',
        trigger_rule="none_failed_min_one_success",   # run after whichever branch ran
    )

    @task
    def load(summary: dict, ds=None):
        """Airflow fills in context values such as ds when you name them as arguments."""
        print(f"[{ds}] Loading summary: {summary}")

    summary = transform(extract())
    branch = choose_path(summary)
    branch >> [alert_big_day(), normal_day] >> archive
    summary >> load(summary)


dag_object = sales_report()

if __name__ == "__main__":
    # Runs every task once, in-process, without the scheduler (Airflow 2.5+)
    dag_object.test()
