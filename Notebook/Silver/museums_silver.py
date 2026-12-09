# Databricks notebook source
museum_df = spark.read.table("data_behind_egypt.l_bronze.museums")

# COMMAND ----------

from pyspark.sql.functions import col, avg, round, trim

# Drop columns
museum_df = museum_df.drop("category_count", "artifact_category")

# Convert Number of Artifacts to numeric
museum_df = museum_df.withColumn(
    "number_of_artifacts",
    col("number_of_artifacts").cast("int")
)

# Calculate average
avg_artifacts = museum_df.select(
    round(avg("number_of_artifacts")).alias("avg_artifacts")
).first()["avg_artifacts"]

# Fill NULL values
museum_df = museum_df.fillna(
    {"number_of_artifacts": avg_artifacts}
)

# Trim string columns
string_cols = [
    field.name for field in museum_df.schema.fields
    if field.dataType.simpleString() == "string"
]

for c in string_cols:
    museum_df = museum_df.withColumn(c, trim(col(c)))

# Drop duplicates
museum_df = museum_df.dropDuplicates()

# Drop Annual Visitors
museum_df = museum_df.drop("annual_visitors")

# COMMAND ----------

museum_df.columns

# COMMAND ----------

from pyspark.sql.functions import col

museum_df = museum_df.withColumn(
    "number_of_artifacts",
    col("number_of_artifacts").cast("int")
)

# COMMAND ----------

museum_df = museum_df.withColumn(
    "year_founded",
    col("year_founded").cast("int")
)

# COMMAND ----------

museum_df.show()

# COMMAND ----------

museum_df.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable("data_behind_egypt.l_silver.museums")