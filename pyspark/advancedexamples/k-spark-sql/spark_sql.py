"""Spark SQL: query DataFrames with SQL, including CTEs, joins, and window functions.

SQL and the DataFrame API compile to the same optimized plan, so pick
whichever is clearer. Teams often mix both.
"""
from pyspark.sql import SparkSession

spark = (SparkSession.builder.appName("SparkSQL").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

spark.createDataFrame(
    [(1, 10, "2025-01-05", 250.0), (2, 11, "2025-01-06", 90.0), (3, 10, "2025-02-01", 410.0),
     (4, 12, "2025-02-03", 60.0), (5, 11, "2025-02-20", 300.0), (6, 10, "2025-03-02", 120.0)],
    ["order_id", "customer_id", "order_date", "amount"],
).createOrReplaceTempView("orders")
spark.createDataFrame(
    [(10, "Asha", "Pune"), (11, "Ben", "Delhi"), (12, "Chen", "Pune")],
    ["customer_id", "name", "city"],
).createOrReplaceTempView("customers")

# A CTE (WITH ...), a join, aggregation, and HAVING
spark.sql("""
    WITH customer_totals AS (
        SELECT customer_id, COUNT(*) AS orders, SUM(amount) AS spend
        FROM orders
        GROUP BY customer_id
    )
    SELECT c.name, c.city, t.orders, t.spend
    FROM customer_totals t
    JOIN customers c USING (customer_id)
    WHERE t.spend > 200
    ORDER BY t.spend DESC
""").show()

# Window functions in SQL: monthly revenue and month-over-month change
spark.sql("""
    SELECT month, revenue,
           revenue - LAG(revenue) OVER (ORDER BY month) AS change,
           SUM(revenue) OVER (ORDER BY month) AS running_total
    FROM (
        SELECT date_format(to_date(order_date), 'yyyy-MM') AS month, SUM(amount) AS revenue
        FROM orders GROUP BY 1
    )
    ORDER BY month
""").show()

# Each customer's biggest order (QUALIFY-style, with a subquery)
spark.sql("""
    SELECT name, order_id, amount FROM (
        SELECT c.name, o.order_id, o.amount,
               ROW_NUMBER() OVER (PARTITION BY o.customer_id ORDER BY o.amount DESC) AS rn
        FROM orders o JOIN customers c ON o.customer_id = c.customer_id
    ) WHERE rn = 1
    ORDER BY name
""").show()

# CASE WHEN for bucketing
spark.sql("""
    SELECT order_id, amount,
           CASE WHEN amount >= 300 THEN 'large'
                WHEN amount >= 100 THEN 'medium'
                ELSE 'small' END AS size
    FROM orders ORDER BY order_id
""").show()

# Mixing: SQL result is a DataFrame, so you can keep going with the API
big = spark.sql("SELECT * FROM orders WHERE amount > 200")
print("SQL -> DataFrame -> API count:", big.filter("customer_id = 10").count())

# Useful metadata commands
spark.sql("SHOW TABLES").show()
spark.sql("DESCRIBE orders").show()

spark.stop()
