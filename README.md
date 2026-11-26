# PySpark with Airflow

Runnable examples for processing data with **PySpark** and orchestrating pipelines with **Apache Airflow**. Every PySpark script runs locally (`local[*]`), so no cluster is needed.

- **PySpark** does the work: reads, cleans, joins, and aggregates data at scale.
- **Airflow** is the manager: decides when jobs run, in what order, retries failures, and keeps logs. See `airflow/whatIsairflow.md`.

## Setup

```bash
python -m pip install pyspark pandas pyarrow
```

Spark 4 needs **Java 17 or 21**. If you have several JDKs, point Spark at a supported one:

```bash
export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
```

Scripts find their data files relative to their own folder, so you can run them from anywhere:

```bash
python pyspark/intro/e-schema-and-columns/schema_and_columns.py
```

Tested with PySpark 4.1 and Airflow 2.8.4. The DAGs also use imports and settings that work in Airflow 3.

## PySpark learning path

### `pyspark/intro/` — fundamentals

| Folder | Topic |
|---|---|
| `a-session` | SparkSession: the entry point |
| `b-dataframe`, `c-dataframe-content` | Creating DataFrames; why printing one shows no data |
| `d-loadcsv` | Reading CSV, `header` and `inferSchema` |
| `e-schema-and-columns` | Explicit schemas, `select`, `withColumn`, `when`, string/date functions, filters, sorting |
| `f-distributed` | Driver, executors, partitions |
| `g-basicoperation` | groupBy, filter, and SQL on a temp view |
| `h-lazy-evaluation` | Transformations vs. actions, `explain()`, `collect()` safely |
| `i-read-write-formats` | CSV, JSON, Parquet, save modes, `partitionBy`, partition pruning |

### `pyspark/advancedexamples/`

| Folder | Topic |
|---|---|
| `a-windowfunction` | A first window function: rank within a group |
| `b-joins` | A left join |
| `c-handlingnullvalues` | Finding and filling nulls |
| `d-userdefinedfunctions` | Python UDFs and why they are slow |
| `e-aggregations-and-pivot` | Many metrics at once, conditional sums, HAVING, pivot, rollup, percentiles |
| `f-more-window-functions` | row_number vs. rank vs. dense_rank, lag/lead, running totals, moving averages, latest record per key |
| `g-join-types-and-broadcast` | inner/left/right/full/semi/anti joins, different key names, broadcast joins |
| `h-performance-tuning` | Partitions, shuffles, repartition vs. coalesce, caching, AQE, built-ins vs. UDFs |
| `i-complex-types-and-json` | Arrays, maps, structs, `explode`, parsing JSON, higher-order functions |
| `j-pandas-udf` | Vectorized pandas UDFs and `applyInPandas` |
| `k-spark-sql` | CTEs, window functions and CASE in SQL; mixing SQL with the DataFrame API |
| `l-structured-streaming` | Streaming from a folder, checkpoints, event-time windows and watermarks |
| `m-mllib-pipeline` | MLlib: feature pipeline, logistic regression, cross-validated random forest, saving a model |

### Projects

- `pyspark/project1/` — e-commerce ETL: join orders, customers and products, compute revenue by city, write Parquet.
- `pyspark/project2-uber/` — ride-sharing pipeline: cleaning, time features, driver rankings, peak hours, partitioned Parquet.

## Airflow learning path

| Folder | What it shows |
|---|---|
| `airflow/airflow-helloworld/` | Install Airflow, first DAG with two tasks (`intro.md`) |
| `airflow/airflow-local-etl/` | Run a PySpark ETL from a DAG (`local-etl.md`) |
| `airflow/airflow-taskflow-api/` | TaskFlow `@dag`/`@task`, XCom, retries, params, `{{ ds }}` templating, BashOperator, branching, trigger rules |
| `airflow/airflow-pyspark-pipeline/` | Daily pipeline: generate file → Spark transform → data-quality check → report; idempotent per-date outputs |

Test any DAG without the scheduler or web UI (Airflow 2.5+):

```bash
python airflow/airflow-taskflow-api/taskflow_dag.py     # runs dag.test()
airflow dags test taskflow_sales_report 2025-01-01      # same, via the CLI, once the DAG is in $AIRFLOW_HOME/dags
```

### Airflow 2 vs. Airflow 3

The notes in `intro.md` and `local-etl.md` use Airflow 2.8 commands. Airflow 3 changed several of them:

| Task | Airflow 2.x | Airflow 3.x |
|---|---|---|
| Create / upgrade the database | `airflow db init` (deprecated) or `airflow db migrate` | `airflow db migrate` |
| Start the UI | `airflow webserver` | `airflow api-server` |
| Everything for local development | `airflow standalone` | `airflow standalone` |
| DAG schedule argument | `schedule_interval=` or `schedule=` | `schedule=` only |
| Decorators | `from airflow.decorators import dag, task` | `from airflow.sdk import dag, task` |
| Python / Bash operators | `airflow.operators.python`, `airflow.operators.bash` | `airflow.providers.standard.operators.python`, `...bash` |

The DAGs in this repo try the Airflow 3 imports first and fall back to Airflow 2, so they run on both.
