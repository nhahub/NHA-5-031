# Databricks notebook source
alex_df = spark.read.format("csv") \
    .option("header", "true") \
    .load("/Volumes/bibliothecaalexandrina/process&clean/data/bibliotheca_alex_clean.csv")

# COMMAND ----------

alex_df.printSchema()

# COMMAND ----------

alex_df.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable("bibliothecaalexandrina.a_bronze.monuments")