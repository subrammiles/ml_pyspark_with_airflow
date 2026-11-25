"""Schemas, column expressions, and everyday column functions.

Explicit schemas are faster than inferSchema (no extra pass over the data) and
catch bad data early. Columns are manipulated with expressions from
pyspark.sql.functions, which Spark can optimize.
"""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DateType, DoubleType, IntegerType, StringType, StructField, StructType

spark = (SparkSession.builder.appName("SchemaAndColumns").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

# 1) Define the schema yourself
schema = StructType([
    StructField("emp_id", IntegerType(), nullable=False),
    StructField("name", StringType()),
    StructField("dept", StringType()),
    StructField("salary", DoubleType()),
    StructField("joined", StringType()),     # arrives as text; converted below
])
rows = [
    (1, "  alice smith ", "hr", 52000.0, "2019-03-15"),
    (2, "BOB JONES", "it", 71000.0, "2021-07-01"),
    (3, "cathy lee", "it", 68000.0, "2018-11-20"),
    (4, "david kim", "sales", 45000.0, "2023-01-09"),
    (4, "david kim", "sales", 45000.0, "2023-01-09"),   # duplicate row
]
df = spark.createDataFrame(rows, schema)
df.printSchema()

# 2) select, column expressions, alias
df.select("name", F.col("salary"), (F.col("salary") * 1.1).alias("salary_plus_10pct")).show()

# 3) withColumn: add or replace columns; cast changes types
clean = (
    df.dropDuplicates()
      .withColumn("name", F.initcap(F.trim("name")))             # "  alice smith " -> "Alice Smith"
      .withColumn("dept", F.upper("dept"))
      .withColumn("joined", F.to_date("joined", "yyyy-MM-dd").cast(DateType()))
      .withColumn("years", F.floor(F.months_between(F.lit("2025-06-30"), F.col("joined")) / 12))
      .withColumn("first_name", F.split("name", " ").getItem(0))
      .withColumn("band", F.when(F.col("salary") >= 70000, "senior")
                           .when(F.col("salary") >= 50000, "mid")
                           .otherwise("junior"))
      .withColumnRenamed("emp_id", "id")
)
clean.show()
clean.printSchema()

# 4) Filtering with conditions: & (and), | (or), ~ (not), isin, between, like
clean.filter((F.col("dept") == "IT") & (F.col("salary") > 69000)).show()
clean.filter(F.col("dept").isin("HR", "SALES")).select("name", "dept").show()
clean.filter(F.col("name").like("%Lee%")).select("name").show()

# 5) Sorting, distinct, dropping columns
clean.orderBy(F.col("salary").desc()).select("name", "salary").show()
clean.select("dept").distinct().show()
print("Columns after drop:", clean.drop("first_name", "band").columns)

# 6) Spark SQL expressions as strings (same engine, different syntax)
clean.selectExpr("name", "salary / 12 AS monthly", "year(joined) AS joined_year").show()

spark.stop()
