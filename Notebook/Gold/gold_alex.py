# Databricks notebook source
alex_df = spark.read.table("bibliothecaalexandrina.a_silver.monuments")

# COMMAND ----------

alex_df.columns

# COMMAND ----------



alex_df = alex_df.drop(
    "category_sub",
    "category_type",
    "category_full",
    "material_full",
    "period_inferred",
    "date_full",
    "provenance_note",
    "site_detail"
)

# COMMAND ----------

alex_df.write.format("delta") \
    .mode("overwrite") \
    .saveAsTable("bibliothecaalexandrina.a_gold.monuments")