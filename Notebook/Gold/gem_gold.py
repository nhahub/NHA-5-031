# Databricks notebook source
gem_df = spark.read.table("grand_egyptian_museum.g_silver.gem_monuments")

# COMMAND ----------

gem_df.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable("grand_egyptian_museum.g_gold.gem_monuments")

# COMMAND ----------

gem_df.printSchema()