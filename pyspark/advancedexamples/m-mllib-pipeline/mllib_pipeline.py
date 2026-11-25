"""Machine learning on Spark (MLlib): Pipelines, feature transformers, models,
evaluation, cross-validation, and saving a fitted pipeline.

Same ideas as scikit-learn, but the data can be distributed across a cluster.
Task: predict whether a customer will churn.
"""
import shutil
import tempfile

from pyspark.ml import Pipeline, PipelineModel
from pyspark.ml.classification import LogisticRegression, RandomForestClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import OneHotEncoder, StandardScaler, StringIndexer, VectorAssembler
from pyspark.ml.tuning import CrossValidator, ParamGridBuilder
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (SparkSession.builder.appName("MLlib").master("local[*]")
         .config("spark.ui.showConsoleProgress", "false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")

# Synthetic churn data: churn is more likely with short tenure, many support
# calls, and the "basic" plan
n = 4_000
df = (spark.range(n)
      .withColumn("tenure_months", (F.rand(1) * 60).cast("int"))
      .withColumn("monthly_bill", F.round(F.rand(2) * 80 + 20, 2))
      .withColumn("support_calls", (F.rand(3) * 8).cast("int"))
      .withColumn("plan", F.when(F.rand(4) < 0.5, "basic").when(F.rand(5) < 0.6, "standard").otherwise("premium"))
      .withColumn("score", -1.0 - 0.06 * F.col("tenure_months") + 0.45 * F.col("support_calls")
                  + F.when(F.col("plan") == "basic", 0.8).otherwise(0.0) + F.randn(6))
      .withColumn("label", (F.col("score") > 0).cast("double"))
      .drop("score"))
print(f"Rows: {df.count()}, churn rate: {df.agg(F.avg('label')).first()[0]:.2f}")
df.show(5)

train, test = df.randomSplit([0.8, 0.2], seed=42)

# Pipeline stages: text -> index -> one-hot; then all features -> one vector -> scale
plan_indexer = StringIndexer(inputCol="plan", outputCol="plan_idx")
plan_onehot = OneHotEncoder(inputCols=["plan_idx"], outputCols=["plan_vec"])
assembler = VectorAssembler(inputCols=["tenure_months", "monthly_bill", "support_calls", "plan_vec"],
                            outputCol="raw_features")
scaler = StandardScaler(inputCol="raw_features", outputCol="features")
lr = LogisticRegression(featuresCol="features", labelCol="label")

pipeline = Pipeline(stages=[plan_indexer, plan_onehot, assembler, scaler, lr])
model = pipeline.fit(train)               # fits every stage on TRAINING data only

predictions = model.transform(test)
predictions.select("tenure_months", "support_calls", "plan", "label", "prediction", "probability").show(5, truncate=False)

auc = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderROC")
accuracy = predictions.filter(F.col("label") == F.col("prediction")).count() / predictions.count()
print(f"Logistic regression: test AUC {auc.evaluate(predictions):.3f}, accuracy {accuracy:.3f}")

# Coefficients (on scaled features) show direction and strength
coefs = model.stages[-1].coefficients.toArray()
names = ["tenure_months", "monthly_bill", "support_calls", "plan=" + model.stages[0].labels[0], "plan=" + model.stages[0].labels[1]]
for name, c in zip(names, coefs):
    print(f"  {name:<16} {c:+.2f}")

# Cross-validation over a parameter grid, with a different model
rf = RandomForestClassifier(featuresCol="features", labelCol="label", seed=42)
rf_pipeline = Pipeline(stages=[plan_indexer, plan_onehot, assembler, scaler, rf])
grid = ParamGridBuilder().addGrid(rf.numTrees, [20, 50]).addGrid(rf.maxDepth, [3, 6]).build()
cv = CrossValidator(estimator=rf_pipeline, estimatorParamMaps=grid, evaluator=auc, numFolds=3, seed=42)
cv_model = cv.fit(train)
best_rf = cv_model.bestModel.stages[-1]
print(f"\nRandom forest CV best: numTrees={best_rf.getNumTrees}, maxDepth={best_rf.getMaxDepth()}")
print(f"Random forest test AUC: {auc.evaluate(cv_model.transform(test)):.3f}")

# Save the whole fitted pipeline (preprocessing + model) and load it later
path = tempfile.mkdtemp() + "/churn_model"
model.write().overwrite().save(path)
reloaded = PipelineModel.load(path)
new_customers = spark.createDataFrame(
    [(1, 2, 75.0, 6, "basic"), (2, 48, 40.0, 0, "premium")],
    ["id", "tenure_months", "monthly_bill", "support_calls", "plan"])
reloaded.transform(new_customers).select("id", "prediction", "probability").show(truncate=False)
shutil.rmtree(path.rsplit("/", 1)[0])

spark.stop()
