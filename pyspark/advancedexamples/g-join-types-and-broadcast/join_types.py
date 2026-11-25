"""All join types, joining on different column names, and broadcast joins."""
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (SparkSession.builder.appName("JoinTypes").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

employees = spark.createDataFrame(
    [(1, "Alice", 101), (2, "Bob", 102), (3, "Cathy", 103), (4, "David", None)],
    ["emp_id", "name", "dept_id"])
departments = spark.createDataFrame(
    [(101, "HR"), (102, "IT"), (104, "Finance")],
    ["dept_id", "dept_name"])

for how in ["inner", "left", "right", "full"]:
    print(f"how='{how}'")
    employees.join(departments, on="dept_id", how=how).orderBy("emp_id").show()
# inner: only matches | left: all employees | right: all departments | full: everything

# Semi and anti joins: filter one table by another; no columns are added
print("left_semi: employees whose department exists")
employees.join(departments, "dept_id", "left_semi").show()
print("left_anti: employees with NO matching department (data-quality check)")
employees.join(departments, "dept_id", "left_anti").show()

# Different key names: use an explicit condition, then drop the duplicate key
managers = spark.createDataFrame([(101, "Hema"), (102, "Ivan")], ["department", "manager"])
(employees.join(managers, employees.dept_id == managers.department, "left")
          .drop("department").orderBy("emp_id").show())

# Watch out: NULL keys never match (David has no dept_id), and duplicate keys
# multiply rows. Check counts before and after a join.

# Broadcast join: copy a SMALL table to every executor, so the big table does
# not need to be shuffled. Spark does this automatically below
# spark.sql.autoBroadcastJoinThreshold (10 MB by default); the hint forces it.
big = spark.range(0, 1_000_000).withColumn("dept_id", (F.col("id") % 3 + 101).cast("long"))
joined = big.join(F.broadcast(departments), "dept_id")
print("Plan with broadcast hint:")
joined.explain()   # look for BroadcastHashJoin instead of SortMergeJoin
print("Rows per department:")
joined.groupBy("dept_name").count().orderBy("dept_name").show()

# Cross join (every row with every row): rarely what you want on big data
print("crossJoin rows:", employees.crossJoin(departments).count(), "= 4 x 3")

spark.stop()
