# Databricks notebook source
gem_df = spark.read.table("grand_egyptian_museum.g_bronze.gem_monuments")

# COMMAND ----------

from pyspark.sql.functions import col, trim



# NULL in Dynasty -> 0
gem_df = gem_df.fillna({"Dynasty": "0"})

# Trim all string columns
text_cols = [
    field.name for field in gem_df.schema.fields
    if field.dataType.simpleString() == "string"
]

for c in text_cols:
    gem_df = gem_df.withColumn(c, trim(col(c)))



# COMMAND ----------

from pyspark.sql.functions import col

gem_df = gem_df.withColumn(
    "Dynasty",
    col("Dynasty").cast("int")
)

# COMMAND ----------

gem_df.printSchema()

# COMMAND ----------

gem_df.show()

# COMMAND ----------

gem_df.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable("grand_egyptian_museum.g_silver.gem_monuments")