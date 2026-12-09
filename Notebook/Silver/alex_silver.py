# Databricks notebook source
alex_df = spark.read.table("bibliothecaalexandrina.a_bronze.monuments")

# COMMAND ----------

from pyspark.sql.functions import col, trim



alex_df = alex_df.select(
    col("artifact_id").cast("int"),
    col("monument_name"),
    col("quantity").cast("int"),
    col("category_main"),
    col("category_sub"),
    col("category_type"),
    col("category_full"),
    col("material_group"),
    col("material_detail"),
    col("material_full"),
    col("period"),
    col("period_inferred").cast("boolean"),
    col("sub_period"),
    col("date_detail"),
    col("year_start").cast("int"),
    col("year_end").cast("int"),
    col("date_full"),
    col("region"),
    col("governorate"),
    col("site"),
    col("site_detail"),
    col("provenance_note"),
    col("provenance_full"),
    col("hall_name"),
    col("showcase_no"),
    col("on_display").cast("boolean")
)


# COMMAND ----------

alex_df.show()

# COMMAND ----------

alex_df.write.format("delta") \
    .mode("overwrite") \
    .saveAsTable("bibliothecaalexandrina.a_silver.monuments")