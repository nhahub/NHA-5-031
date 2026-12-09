# Databricks notebook source
museum_df = spark.read.table("data_behind_egypt.l_silver.museums")

# COMMAND ----------

museum_df = museum_df.drop("country", "ownership_type")

# COMMAND ----------

museum_df.show()

# COMMAND ----------

museum_df.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable("data_behind_egypt.l_gold.museums")

# COMMAND ----------

