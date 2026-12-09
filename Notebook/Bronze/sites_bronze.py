# Databricks notebook source
Archaeological_Sites = (spark.read
      .option("header", True)
      .option("multiLine", True)
      .option("quote", '"')
      .option("escape", '"')
      .option("encoding", "UTF-8")
      .csv("/Volumes/data_behind_egypt/l_bronze/files/sites_clean_single1.csv"))

df.count()  # لازم يطلع 34

# COMMAND ----------

Archaeological_Sites.show()

# COMMAND ----------

Archaeological_Sites.printSchema()

# COMMAND ----------

Archaeological_Sites = Archaeological_Sites.drop(
    "url"
)

# COMMAND ----------

Archaeological_Sites = Archaeological_Sites.withColumnRenamed("location", "site_location")

# COMMAND ----------

Archaeological_Sites = Archaeological_Sites.withColumnRenamed("description", "site_description")

# COMMAND ----------

Archaeological_Sites.show()

# COMMAND ----------

Archaeological_Sites.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable("data_behind_egypt.l_bronze.archaeological_sites")