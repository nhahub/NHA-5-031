# Databricks notebook source
Archaeological_Sites = spark.read.table("data_behind_egypt.l_bronze.archaeological_sites")

# COMMAND ----------

Archaeological_Sites.show()

# COMMAND ----------

Archaeological_Sites = Archaeological_Sites.drop(
    "opening_hours",
    "slug",
    "main_image_file",
    "services",
    "tips",
    "tickets",  
)

# COMMAND ----------

Archaeological_Sites.show()

# COMMAND ----------

Archaeological_Sites.printSchema()

# COMMAND ----------

Archaeological_Sites.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable("data_behind_egypt.l_gold.archaeological_sites")

# COMMAND ----------

import json
from pathlib import Path

vol = Path("/Volumes/data_exports/chatbot_exports/files")
vol.mkdir(parents=True, exist_ok=True)

# COMMAND ----------

Archaeological_Sites = spark.read.table("data_behind_egypt.l_gold.archaeological_sites")
sites_records = [row.asDict(recursive=True) for row in Archaeological_Sites.collect()]
(vol / "sites_data.json").write_text(
    json.dumps(sites_records, ensure_ascii=False, separators=(",", ":"), default=str),
    encoding="utf-8",
)