# Databricks notebook source
museum_df = spark.read.format("csv") \
    .option("header", "true") \
    .load("/Volumes/grand_egyptian_museum/g_bronze/data/egypt_museums_final_with_halls-v4.csv")

# COMMAND ----------

museum_df.show()

# COMMAND ----------

museum_df.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable("grand_egyptian_museum.g_bronze.gem_monuments")