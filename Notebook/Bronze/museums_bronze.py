# Databricks notebook source
pip install pandas

# COMMAND ----------

pip install openpyxl

# COMMAND ----------

import pandas as pd
df=pd.read_excel("/Volumes/data_behind_egypt/l_bronze/files/egypt_museums_final_updated.xlsx")
df

# COMMAND ----------

df = df.drop(columns=["Category Count", "Artifact Category"])

# COMMAND ----------

avg_artifacts = round(df["Number of Artifacts"].mean())
df["Number of Artifacts"] = df["Number of Artifacts"].fillna(avg_artifacts)
df["Number of Artifacts"] = df["Number of Artifacts"].astype(int)

# COMMAND ----------

text_cols = df.select_dtypes(include=["object", "string"]).columns
df[text_cols] = df[text_cols].apply(lambda s: s.str.strip())
df = df.drop_duplicates().reset_index(drop=True)

# COMMAND ----------

df

# COMMAND ----------

df = df.drop(columns=["Annual Visitors"])
df

# COMMAND ----------

import pandas as pd
df = pd.read_csv("/Volumes/data_behind_egypt/l_bronze/files/egypt_museums_clean.csv")
df

# COMMAND ----------

df = df.rename(columns={
    "Museum Name":             "museum_name",
    "Country":                 "country",
    "Governorate / Region":    "governorate_region",
    "Number of Artifacts":     "number_of_artifacts",
    "Coordinates (Lat, Long)": "coordinates_lat_long",
    "Year Founded":            "year_founded",
    "Ownership Type":          "ownership_type",
})


# COMMAND ----------

df.to_csv("/Volumes/data_behind_egypt/l_bronze/files/egypt_museums_renamed.csv", index=False)

# COMMAND ----------

museum_df = spark.read.format("excel") \
    .option("header", "true") \
    .load("/Volumes/data_behind_egypt/l_bronze/files/egypt_museums_final_updated.xlsx")

# COMMAND ----------

museum_df.printSchema()

# COMMAND ----------

headers = museum_df.first()

museum_df = museum_df.filter(museum_df["_c0"] != headers["_c0"])

museum_df = museum_df.toDF(*headers)
museum_df.show()


# COMMAND ----------

museum_df.printSchema()

# COMMAND ----------

museum_df = museum_df.toDF(
    "museum_name",
    "country",
    "governorate_region",
    "number_of_artifacts",
    "artifact_category",
    "category_count",
    "coordinates",
    "year_founded",
    "annual_visitors",
    "ownership_type"
)

# COMMAND ----------

museum_df.show()

# COMMAND ----------

museum_df.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable("data_behind_egypt.l_bronze.museums")