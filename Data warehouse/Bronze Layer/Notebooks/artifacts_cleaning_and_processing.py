# Databricks notebook source
# MAGIC %md
# MAGIC ### BRONZE LAYER

# COMMAND ----------

artifact_df = (
    spark.read.format("csv")
    .option("header", "true")
    .option("multiLine", "true")
    .option("escape", '"')
    .load("/Volumes/egyptian_artifacts/raw_data/artifact_data/artifacts_with_images.csv")
)

print("CSV row count:", artifact_df.count())
display(artifact_df.limit(5))

(
    artifact_df.write.format("delta")
    .mode("overwrite")
    .saveAsTable("egyptian_artifacts.artifact_bronze.artifacts")
)

print(
    "Table row count:",
    spark.table("egyptian_artifacts.artifact_bronze.artifacts").count(),
)

# COMMAND ----------

# MAGIC %md
# MAGIC ###SILVER LAYER

# COMMAND ----------

artifact_df = spark.read.table("egyptian_artifacts.artifact_bronze.artifacts")

print("CSV row count:", artifact_df.count())
display(artifact_df.limit(5))

(
    artifact_df.write.format("delta")
    .mode("overwrite")
    .saveAsTable("egyptian_artifacts.artifact_silver.artifacts")
)

print(
    "Table row count:",
    spark.table("egyptian_artifacts.artifact_silver.artifacts").count(),
)

# COMMAND ----------

# MAGIC %md
# MAGIC ###GOLD LAYER

# COMMAND ----------

artifact_df = spark.read.table("egyptian_artifacts.artifact_silver.artifacts")

print("CSV row count:", artifact_df.count())
display(artifact_df.limit(5))

(
    artifact_df.write.format("delta")
    .mode("overwrite")
    .saveAsTable("egyptian_artifacts.artifact_gold.artifacts")
)

print(
    "Table row count:",
    spark.table("egyptian_artifacts.artifact_gold.artifacts").count(),
)

# COMMAND ----------

# MAGIC %md
# MAGIC #Exporting the Gold Table to Exported Data for the Chatbot

# COMMAND ----------

import json
from pathlib import Path

vol = Path("/Volumes/data_exports/chatbot_exports/files")
vol.mkdir(parents=True, exist_ok=True)

# COMMAND ----------

artifact_df = spark.read.table("egyptian_artifacts.artifact_gold.artifacts")
artifact_records = [row.asDict(recursive=True) for row in artifact_df.collect()]
(vol / "artifact_data.json").write_text(
    json.dumps(artifact_records, ensure_ascii=False, separators=(",", ":"), default=str),
    encoding="utf-8",
)