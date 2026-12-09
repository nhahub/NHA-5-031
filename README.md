# NHA-5-031

<img width="3000" height="1688" alt="DEPI Team 31 — Data Behind Egypt Infographic_page-0001" src="https://github.com/user-attachments/assets/702bbbcb-adf7-40e3-a765-ca66645cd007" />

# Data Behind Egypt

A data engineering, analytics, and AI assistant project that gathers, cleans, centralizes, and visualizes data on **Egyptian monuments, museums, artifacts, and historical/archaeological sites**.

## Project Overview & Goal

Information about Egyptian monuments, museums, artifacts, and archaeological sites is often scattered across different websites, pages, and raw files. **Data Behind Egypt** brings these collections into a unified pipeline and analytics layer so visitors, researchers, and travelers can:

* Explore museum collections, artifacts, monuments, and historical/archaeological sites in one place.
* Browse sites across Egypt to plan trips ahead of time and discover lesser-known spots before traveling.
* Inspect geographic distribution and category patterns through an interactive dashboard and map.
* Query curated museum data in English or Arabic through a persistent Telegram chatbot.

---

## Architecture

```text
Web Sources (Ministry of Tourism, Bibliotheca Alexandrina, GEM, etc.)
   │
   ▼
Python Web Scraping (BeautifulSoup4, Selenium, Pandas, openpyxl, re, json, csv, time)
   │  └── Raw CSV / Excel files
   ▼
Databricks Data Warehouse (Medallion Architecture — SQL, Spark SQL, Python)
   ├── Bronze : Raw ingested records preserved cleanly
   ├── Silver : Cleaned text, standardized fields, deduplicated records, explicit null handling
   └── Gold   : Curated, analysis-ready tables & exports (filtered columns for downstream use)
   ├──▶ Power BI Dashboard (Charts & Egypt Map visualization)
   └──▶ Databricks Job -> Telegram AI Chatbot (Gemini + python-telegram-bot, asyncio & threading)
```

---

## Project Structure

```text
data behind egypt/
├─ AI/                         # Telegram AI chatbot source code (Gemini + python-telegram-bot)
├─ Data/
│  ├─ Chatbot Data/            # Exported JSON datasets used by the Telegram chatbot
│  └─ Dashboard Data/          # Curated datasets and Power BI files used for visualization
├─ Notebook/
│  ├─ Bronze/                  # Raw ingestion notebooks (CSV/Excel to Bronze)
│  ├─ Silver/                  # Data cleaning, deduplication, sorting, and null-handling notebooks
│  └─ Gold/                    # Curation, column filtering, and export notebooks
├─ SQL/
│  ├─ Bronze/                  # Bronze table/schema definitions and queries
│  ├─ Silver/                  # Silver transformation, cleaning, and validation SQL scripts
│  └─ Gold/                    # Gold curated view/table SQL scripts
├─ Web/                        # Unified Website (HTML, CSS, JavaScript)
└─ README.md
```

## Unified Website

Demo Link: https://mohamedsultan007.github.io/Data_Behind_Egypt/

<img width="1600" height="823" alt="WhatsApp Image 2026-12-09 at 16 59 05" src="https://github.com/user-attachments/assets/cdbff9c2-9ff8-4291-8022-29bb6634a794" />


## PowerBI Dashboards

<img width="1344" height="757" alt="Screenshot 2026-12-08 192901" src="https://github.com/user-attachments/assets/e19130d2-5409-42da-bd0a-eeb5e616cbc1" />

<img width="1344" height="756" alt="Screenshot 2026-12-08 193118" src="https://github.com/user-attachments/assets/4fd287dc-f99e-452b-8915-baeb07efe2c9" />
