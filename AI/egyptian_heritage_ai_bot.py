import asyncio
import io
import json
import os
import re
import threading
import urllib.request
from pathlib import Path

from google import genai
from google.genai import types
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# =========================================================
# 1. CONFIGURATION
# =========================================================
# Secrets: environment variables, or Databricks secrets
# (scope name from DB_SECRET_SCOPE, default "heritage_bot").
def get_secret(name: str) -> str:
    value = os.environ.get(name)
    if value:
        return value
    try:
        dbx = globals().get("dbutils")
        if dbx:
            return dbx.secrets.get(
                os.environ.get("DB_SECRET_SCOPE", "heritage_bot"), name
            )
    except Exception:
        pass
    return ""


GEMINI_API_KEY = "AQ.Ab8RN6LcWJ2ECdQagidbMwMtPt50iTA7GgvDcDpIKLUhYc1GnA"
TELEGRAM_BOT_TOKEN = "9208162939:AAGMznuvxYh-oL-LgiLlDsZo1ddQsXnwKTM"
GEMINI_MODEL = "gemini-3.5-flash-lite"

if not GEMINI_API_KEY:
    raise RuntimeError(
        "Missing GEMINI_API_KEY. Set it as an environment variable or Databricks secret."
    )
if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError(
        "Missing TELEGRAM_BOT_TOKEN. Set it as an environment variable or Databricks secret."
    )

client = genai.Client(api_key=GEMINI_API_KEY)

BASE_DIR = Path("/Volumes/data_exports/chatbot_exports/files")

MAX_FULL_CHARS = 250_000      # send a whole source if it is smaller than this
MULTI_FULL_CHARS = 40_000     # same limit when several sources are combined
SEARCH_LIMIT = 60             # records kept from a big source (single source)
MULTI_SEARCH_LIMIT = 25       # records kept per source (multi source / image)
ARTIFACTS_PER_MUSEUM = 4

SOURCE_KEYS = ("GEM", "LIBRARY", "MUSEUMS", "SITES", "ARTIFACTS")


# =========================================================
# 2. LOAD DATA
# =========================================================
def compact(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def load_records(filename: str, required: bool = True) -> list:
    path = BASE_DIR / filename
    if not path.exists():
        if required:
            raise FileNotFoundError(f"Database file not found: {path}")
        print(f"Optional file missing: {path}")
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list):
                return value
        return [data]
    return data


def load_gem_records() -> list:
    """Databricks Gold table first, gem_data.json as fallback."""
    try:
        if "spark" in globals():
            gem_df = spark.read.table("grand_egyptian_museum.g_gold.gem_monuments")
            return [
                {
                    "monument_name": row["Monument_Name"],
                    "description": row["Discription"],
                    "historical_period": row["Period"],
                    "dynasty": row["Dynasty"],
                    "hall": row["Hall"],
                }
                for row in gem_df.collect()
            ]
    except Exception as exc:
        print(f"Could not load GEM data from Spark: {exc}")

    return load_records("gem_data.json")


def make_source(title: str, records: list) -> dict:
    return {
        "title": title,
        "records": records,
        "blobs": [json.dumps(r, ensure_ascii=False).lower() for r in records],
    }


DATABASES = {
    "GEM": make_source("Grand Egyptian Museum", load_gem_records()),
    "LIBRARY": make_source(
        "Bibliotheca Alexandrina Antiquities Museum", load_records("alex_data.json")
    ),
    "MUSEUMS": make_source("Museums in Egypt", load_records("museums_data.json")),
    "SITES": make_source(
        "Archaeological Sites in Egypt", load_records("sites_data.json", False)
    ),
    "ARTIFACTS": make_source(
        "Artifacts across Egyptian museums", load_records("artifact_data.json", False)
    ),
}


# =========================================================
# 3. RETRIEVAL HELPERS
# =========================================================
def search_records(key: str, keywords, limit: int) -> list:
    src = DATABASES[key]
    kws = [str(k).strip().lower() for k in (keywords or []) if k and len(str(k).strip()) > 1]
    if not kws:
        return src["records"][:limit]

    scored = []
    for record, blob in zip(src["records"], src["blobs"]):
        score = sum(1 for k in kws if k in blob)
        if score:
            scored.append((score, record))
    scored.sort(key=lambda x: -x[0])

    if not scored:
        return src["records"][: min(limit, 15)]
    return [r for _, r in scored[:limit]]


def select_records(key: str, keywords, multi: bool) -> list:
    records = DATABASES[key]["records"]
    limit_chars = MULTI_FULL_CHARS if multi else MAX_FULL_CHARS
    if len(compact(records)) <= limit_chars:
        return records
    return search_records(key, keywords, MULTI_SEARCH_LIMIT if multi else SEARCH_LIMIT)


def build_museum_artifact_index() -> list:
    """Short list of known artifacts per museum, used to enrich museum answers."""
    grouped = {}
    for r in DATABASES["ARTIFACTS"]["records"]:
        museum = str(r.get("museum_name", "")).strip()
        if not museum:
            continue
        grouped.setdefault(museum, []).append(r)

    index = []
    for museum, items in grouped.items():
        index.append(
            {
                "museum": museum,
                "artifacts": [
                    {
                        "name": i.get("artifact_name", ""),
                        "description": str(i.get("description", ""))[:120],
                        "image_url": i.get("image_url", ""),
                    }
                    for i in items[:ARTIFACTS_PER_MUSEUM]
                ],
            }
        )
    return index


MUSEUM_ARTIFACT_INDEX = build_museum_artifact_index()


def collect_image_urls(obj, found=None) -> set:
    """Collect URLs stored under keys that contain 'image'."""
    if found is None:
        found = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if "image" in str(k).lower() and isinstance(v, str) and v.startswith("http"):
                found.add(v.strip())
            else:
                collect_image_urls(v, found)
    elif isinstance(obj, list):
        for item in obj:
            collect_image_urls(item, found)
    return found


def build_context(keys, keywords, multi: bool):
    blocks, allowed = [], set()
    for key in keys:
        records = select_records(key, keywords, multi)
        blocks.append(f"### SOURCE {key}: {DATABASES[key]['title']}\n{compact(records)}")
        collect_image_urls(records, allowed)

    if "MUSEUMS" in keys and MUSEUM_ARTIFACT_INDEX:
        blocks.append(
            "### ARTIFACTS KNOWN PER MUSEUM (use to enrich museum answers)\n"
            + compact(MUSEUM_ARTIFACT_INDEX)
        )
        collect_image_urls(MUSEUM_ARTIFACT_INDEX, allowed)

    return "\n\n".join(blocks), allowed


# =========================================================
# 4. GEMINI HELPERS
# =========================================================
def make_image_part(image_bytes: bytes, mime_type: str):
    return types.Part.from_bytes(data=image_bytes, mime_type=mime_type or "image/jpeg")


def parse_json(text: str, default=None):
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        match = re.search(r"\{.*\}", text or "", re.S)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    return default


def generate(contents, temperature=0.1, json_mode=False) -> str:
    config = types.GenerateContentConfig(
        temperature=temperature,
        response_mime_type="application/json" if json_mode else None,
    )
    response = client.models.generate_content(
        model=GEMINI_MODEL, contents=contents, config=config
    )
    return response.text or ""


def history_text(history, last_n: int = 4) -> str:
    lines = []
    for content in (history or [])[-last_n:]:
        text = " ".join(p.text for p in content.parts if getattr(p, "text", None))
        if text:
            lines.append(f"{content.role}: {text[:300]}")
    return "\n".join(lines)


def route_question(question: str, history=None) -> dict:
    """Pick the source and extract search keywords (Arabic + English)."""
    prompt = f"""
You are a routing classifier for an Egyptian heritage assistant.

Choose exactly ONE category:
GEM        - Grand Egyptian Museum and its collection
LIBRARY    - Bibliotheca Alexandrina antiquities museum
MUSEUMS    - museums in Egypt: locations, comparisons, recommendations
SITES      - archaeological sites / temples / pyramids / monuments sites
ARTIFACTS  - specific artifacts in various Egyptian museums
MULTI_SOURCE - needs two or more of the above, or the topic is unclear

Also return 3-8 search keywords (names, places, materials, periods), in BOTH
Arabic and English when possible.

Recent conversation (for follow-up questions):
{history_text(history) or "none"}

User question:
{question}

Return JSON only: {{"category": "...", "keywords": ["..."]}}
"""
    data = parse_json(generate(prompt, temperature=0, json_mode=True), {}) or {}
    category = str(data.get("category", "MULTI_SOURCE")).strip().upper()
    if category not in SOURCE_KEYS and category != "MULTI_SOURCE":
        category = "MULTI_SOURCE"
    keywords = data.get("keywords", [])
    if not isinstance(keywords, list):
        keywords = []
    return {"category": category, "keywords": keywords}


def analyze_image(image_bytes: bytes, mime_type: str, question: str) -> dict:
    """Describe the image and extract keywords so we can search every source."""
    prompt = f"""
You are an Egyptology expert looking at a photo.
User caption/question: {question}

Return JSON only:
{{
  "description": "2-3 sentences: what is visibly there (object type, material, figure, inscriptions, setting)",
  "possible_identity": "your best guess of what it is (e.g. statue of Ramesses II, Canopic jar, Karnak temple), or empty",
  "keywords": ["5-10 search keywords in BOTH Arabic and English: object type, king/god, material, period, place"]
}}
"""
    parts = [types.Part(text=prompt), make_image_part(image_bytes, mime_type)]
    data = parse_json(
        generate([types.Content(role="user", parts=parts)], 0, json_mode=True), {}
    ) or {}
    keywords = data.get("keywords", [])
    if not isinstance(keywords, list):
        keywords = []
    return {
        "description": str(data.get("description", "")),
        "possible_identity": str(data.get("possible_identity", "")),
        "keywords": keywords,
    }


def build_assistant_prompt(
    context_blocks: str,
    question: str,
    tour_context: str = "",
    image_notes: str = "",
) -> str:
    return f"""
You are a friendly, knowledgeable Egyptian museum and heritage assistant.

LANGUAGE:
- Answer entirely in the language of the user's latest question (Arabic or English).
- Use clear natural Arabic for Arabic questions. Avoid unnecessary mixing.

FACTS:
- Facts about collections, museums, halls, locations, dates come ONLY from the DATA below. Never invent them.
- Treat Unknown, Unspecified, None, null and empty values as unavailable.
- Distinguish an artifact's origin (provenance) from where it is displayed now.
- If the data does not contain enough detail to fully answer, use the closest
  relevant records and supplement them with reliable general knowledge when useful.
- Present the answer naturally. Do not tell the user whether a detail came from
  the database or from general knowledge, and do not add source-origin labels.
- Never present general knowledge as a verified fact about a specific artifact,
  museum collection, hall, location, date, or record.
- Say "not available" only when a specific requested detail cannot be established.

IMAGES (when an image is attached):
- Start with one short line of what is visibly in the image.
- Compare it with the DATA records and name the most likely match, with a
  confidence word (high / medium / low). A likely match is enough; do not demand certainty.
- If nothing matches, say what it appears to be from visible features
  (type of object, style, figure), give the 1-3 closest records, and say the
  exact identity is not confirmed by the data.
- Never state an exact date, origin or material from looks alone.
- If IMAGE NOTES are provided, use them as a visual hint, not as verified fact.

SUGGESTIONS:
- When you suggest or describe a museum and the data has artifacts for it
  (SOURCE ARTIFACTS, GEM, LIBRARY, or ARTIFACTS KNOWN PER MUSEUM), add a short
  line listing up to 3 artifacts there, each in a few words.

LOCATION:
- When coordinates exist for a museum or site, add one line with a Google Maps
  link using the exact values: https://www.google.com/maps?q=LATITUDE,LONGITUDE
  (label it "📍 Google Maps" in the answer language). Never alter or invent coordinates.
  If unavailable, say so briefly.

CONVERSATION:
- Use the conversation history to resolve "it", "this artifact", "where is it displayed".
- If still ambiguous, ask one short clarifying question.

STYLE:
- Medium length: about 80-150 words. Short paragraphs, at most 4 bullets, a few emojis.
- No long lists, no repetition, no raw JSON.

PHOTOS:
- If showing a photo would help, put up to 2 image_url values in "image_urls".
  Use ONLY URLs that appear in the DATA. Otherwise return an empty list.

TOUR CONTEXT:
{tour_context or "The user is not in a guided tour."}

IMAGE NOTES:
{image_notes or "none"}

DATA:
{context_blocks}

LATEST USER QUESTION:
{question}

Return JSON only: {{"answer": "...", "image_urls": ["..."]}}
"""


def answer_from_sources(
    keys,
    question: str,
    history=None,
    image_bytes=None,
    mime_type="image/jpeg",
    tour_context="",
    keywords=None,
    image_notes="",
    multi=False,
) -> dict:
    context_blocks, allowed = build_context(keys, keywords, multi)
    prompt = build_assistant_prompt(context_blocks, question, tour_context, image_notes)

    contents = list(history or [])
    parts = [types.Part(text=prompt)]
    if image_bytes:
        parts.append(make_image_part(image_bytes, mime_type))
    contents.append(types.Content(role="user", parts=parts))

    raw = generate(contents, temperature=0.1, json_mode=True)
    data = parse_json(raw, None)

    if isinstance(data, dict) and data.get("answer"):
        text = str(data["answer"])
        urls = data.get("image_urls", [])
        urls = [u for u in urls if isinstance(u, str) and u.strip() in allowed][:2]
    else:
        text = raw or "No answer was generated."
        urls = []
    return {"text": text, "images": urls}


def unified_chatbot(
    question: str,
    history=None,
    image_bytes=None,
    mime_type="image/jpeg",
) -> dict:
    # Image: analyse first, then search ALL sources.
    if image_bytes:
        notes = analyze_image(image_bytes, mime_type, question)
        image_notes = (
            f"Visible: {notes['description']}\n"
            f"Possible identity: {notes['possible_identity'] or 'unknown'}"
        )
        return answer_from_sources(
            SOURCE_KEYS,
            question,
            history=history,
            image_bytes=image_bytes,
            mime_type=mime_type,
            keywords=notes["keywords"],
            image_notes=image_notes,
            multi=True,
        )

    route = route_question(question, history)
    category = route["category"]

    if category == "MULTI_SOURCE":
        return answer_from_sources(
            SOURCE_KEYS, question, history=history, keywords=route["keywords"], multi=True
        )

    return answer_from_sources(
        (category,), question, history=history, keywords=route["keywords"]
    )



# =========================================================
# 5. GOVERNORATE DATA RELATIONSHIPS AND TOUR
# =========================================================
def norm(value) -> str:
    if value is None:
        return ""
    return " ".join(str(value).strip().casefold().split())


def is_missing(value) -> bool:
    return norm(value) in {"", "unknown", "unspecified", "none", "null", "n/a", "na"}


def unique_values(values):
    result, seen = [], set()
    for value in values:
        clean = str(value).strip() if value is not None else ""
        key = norm(clean)
        if clean and not is_missing(clean) and key not in seen:
            seen.add(key)
            result.append(clean)
    return result


def get_governorates():
    values = [r.get("governorate_region") for r in DATABASES["MUSEUMS"]["records"]]
    values += [r.get("governorate") for r in DATABASES["LIBRARY"]["records"]]
    return unique_values(values)


def get_museums_in_governorate(governorate: str):
    target = norm(governorate)
    return [r for r in DATABASES["MUSEUMS"]["records"]
            if norm(r.get("governorate_region")) == target]


def get_alex_artifacts_in_governorate(governorate: str):
    target = norm(governorate)
    return [r for r in DATABASES["LIBRARY"]["records"]
            if norm(r.get("governorate")) == target]


def get_sites_in_governorate(governorate: str):
    target = norm(governorate)
    return [r for r in DATABASES["SITES"]["records"]
            if target and target in norm(r.get("site_location"))]


def get_artifacts_for_museums(museums):
    names = [norm(r.get("museum_name")) for r in museums if r.get("museum_name")]
    return [a for a in DATABASES["ARTIFACTS"]["records"]
            if norm(a.get("museum_name")) and any(
                norm(a.get("museum_name")) == n or norm(a.get("museum_name")) in n
                or n in norm(a.get("museum_name")) for n in names)]


def build_governorate_tour(governorate: str, interest: str = "general"):
    museums = get_museums_in_governorate(governorate)
    artifacts = get_artifacts_for_museums(museums)
    alex_artifacts = get_alex_artifacts_in_governorate(governorate)
    sites = get_sites_in_governorate(governorate)
    gem_present = any(
        "grand egyptian museum" in norm(r.get("museum_name"))
        or norm(r.get("museum_name")) == "gem" for r in museums
    )
    gem_records = DATABASES["GEM"]["records"] if gem_present else []

    if not any((museums, artifacts, alex_artifacts, sites, gem_records)):
        return {"governorate": governorate, "stops": [],
                "notice": "No matching records were found for this governorate."}, \
               museums, artifacts, alex_artifacts, sites, gem_records

    prompt = f"""
Create a verified heritage visit plan for governorate: {governorate}.
Visitor interests: {interest or 'general'}.
Use only the supplied records. Do not invent locations, dates, directions,
opening hours, or artifact display status.

MUSEUMS (explicit governorate match):
{compact(museums)}
ARTIFACTS LINKED TO THESE MUSEUMS BY museum_name:
{compact(artifacts)}
BIBLIOTHECA ALEXANDRINA RECORDS (explicit governorate match):
{compact(alex_artifacts)}
ARCHAEOLOGICAL SITES (site_location explicitly contains governorate):
{compact(sites)}
GEM COLLECTION (only if GEM is explicitly listed among matching museums):
{compact(gem_records)}

Rules:
- Create 3-6 stops if enough records exist; otherwise use fewer.
- Prioritize museums and archaeological sites.
- Keep collections separate; never assign artifacts to another museum.
- Use only coordinates and image URLs exactly present in records.
- Return JSON only:
{{"governorate":"{governorate}","stops":[
{{"stop_name":"","stop_type":"Museum or Archaeological Site","location":"",
"description":"","related_artifacts":[],"image_url":"","coordinates":""}}],
"notice":""}}
"""
    raw = generate(prompt, temperature=0.1, json_mode=True)
    plan = parse_json(raw, {})
    if not isinstance(plan, dict) or not isinstance(plan.get("stops"), list):
        plan = {"governorate": governorate, "stops": [],
                "notice": "The tour plan could not be formatted reliably."}
    return plan, museums, artifacts, alex_artifacts, sites, gem_records


def format_governorate_tour_stop(tour, index):
    stops = tour.get("plan", {}).get("stops", [])
    stop = stops[index]
    lines = [
        f"🧭 Egypt Heritage Tour — {tour.get('governorate', '')}",
        f"Stop {index + 1} of {len(stops)}", "",
        f"📍 {stop.get('stop_name', 'Unnamed stop')}",
        stop.get("stop_type", "Heritage location")
    ]
    if stop.get("location"):
        lines.append(f"Location: {stop['location']}")
    if stop.get("description"):
        lines += ["", stop["description"]]
    if stop.get("related_artifacts"):
        lines += ["", "🏺 Related artifacts:"]
        lines += [f"• {x}" for x in stop["related_artifacts"][:3]]
    coords = str(stop.get("coordinates") or "").strip().replace(" ", "")
    if coords:
        lines += ["", f"🗺️ Google Maps: https://www.google.com/maps?q={coords.replace(',', '%2C')}"]
    if stop.get("image_url"):
        lines += [f"🖼️ Image: {stop['image_url']}"]
    lines += ["", "Use /next, /repeat, or ask a question about this stop."]
    return "\n".join(lines)


def answer_governorate_tour_question(tour, question, history=None,
                                      image_bytes=None, mime_type="image/jpeg"):
    history_string = history_text(history)
    prompt = f"""
You are an Egyptian heritage tour guide. Answer in the language of the latest question.
Use the active tour records below; do not invent historical facts, artifact locations,
hours, prices or directions. If an image is attached, describe visible features first,
then compare with these records and express uncertainty where appropriate.
TOUR: {compact(tour.get('plan', {}))}
MUSEUMS: {compact(tour.get('museums', []))}
LINKED ARTIFACTS: {compact(tour.get('artifacts', []))}
ALEXANDRIA COLLECTION: {compact(tour.get('alex_artifacts', []))}
SITES: {compact(tour.get('sites', []))}
GEM: {compact(tour.get('gem_records', []))}
CONVERSATION: {history_string or 'None'}
QUESTION: {question}
"""
    parts = [types.Part(text=prompt)]
    if image_bytes:
        parts.append(make_image_part(image_bytes, mime_type))
    return generate([types.Content(role="user", parts=parts)], temperature=0.15)


# =========================================================
# 5. AI MUSEUM TOUR GUIDE
# =========================================================
def choose_tour_source(museum_name: str) -> str:
    name = museum_name.lower()

    if any(t in name for t in ("grand egyptian", "gem", "المتحف المصري الكبير")):
        return "GEM"

    if any(t in name for t in (
        "bibliotheca", "alexandria", "مكتبة الاسكندرية", "مكتبة الإسكندرية"
    )):
        return "LIBRARY"

    return "MUSEUMS"


def get_tour_data(source_key: str, museum_name: str) -> str:
    if source_key != "MUSEUMS":
        return compact(select_records(source_key, [museum_name], False))

    tokens = [museum_name] + [w for w in re.split(r"\s+", museum_name) if len(w) > 3]
    museums = search_records("MUSEUMS", tokens, 5)
    artifacts = search_records("ARTIFACTS", tokens, 40)
    return compact({"museum_records": museums, "artifacts": artifacts})


def generate_tour(museum_name: str, duration: int, interest: str, source_key: str):
    tour_data = get_tour_data(source_key, museum_name)
    title = DATABASES[source_key]["title"]

    prompt = f"""
You are creating a factual museum tour using a database.

Museum requested: {museum_name}
Available source: {title}
Tour duration: {duration} minutes
Visitor interest: {interest}

DATABASE:
{tour_data}

STRICT RULES:
- Use only places, halls, monuments and artifacts explicitly supported by the database.
- Do not invent galleries, floors, routes, opening hours or facilities.
- If the database lacks enough information for a reliable tour, return an empty
  stops list and explain the limitation in "notice".
- Do not claim a physical walking order unless the database supports it.
- Divide the total duration across the stops (4-8 stops).
- Write descriptions in the same language as the visitor's interest text.
- Keep descriptions short (1-2 sentences).
- If a stop's record has an image_url, copy it exactly; otherwise use "".

Return valid JSON only:
{{
  "museum": "museum name",
  "duration_minutes": {duration},
  "stops": [
    {{
      "stop_name": "name supported by the database",
      "hall_or_location": "location from the database or empty string",
      "minutes": 5,
      "description": "short introduction supported by the database",
      "database_details": "relevant facts from the database",
      "image_url": ""
    }}
  ],
  "notice": "limitations, if any"
}}
"""
    raw = generate(prompt, temperature=0.1, json_mode=True)
    result = parse_json(raw, None)

    if not isinstance(result, dict):
        return {
            "museum": museum_name,
            "duration_minutes": duration,
            "stops": [],
            "notice": "The tour plan could not be formatted reliably.",
        }, []

    stops = result.get("stops", [])
    if not isinstance(stops, list):
        stops = []
    return result, stops


def format_museum_tour_stop(tour: dict, stop_index: int) -> str:
    stops = tour.get("stops", [])
    stop = stops[stop_index]

    return (
        f"🏛️ {tour.get('museum', 'Museum Tour')}\n"
        f"Stop {stop_index + 1} of {len(stops)}\n\n"
        f"📍 {stop.get('stop_name', 'Unnamed stop')}\n"
        f"Location: {stop.get('hall_or_location') or 'Not specified'}\n"
        f"Suggested time: {stop.get('minutes', 'N/A')} minutes\n\n"
        f"{stop.get('description', '')}\n\n"
        f"Highlights:\n{stop.get('database_details', '')}\n\n"
        f"Use /next for the next stop, /repeat to hear this stop again, "
        f"or ask me a question about it."
    )


# =========================================================
# 6. TELEGRAM UTILITIES
# =========================================================
async def send_long_reply(update: Update, text: str) -> None:
    if not update.message:
        return

    while text:
        if len(text) <= 4000:
            await update.message.reply_text(text)
            break

        split_at = text.rfind("\n", 0, 4000)
        if split_at == -1:
            split_at = 4000

        await update.message.reply_text(text[:split_at])
        text = text[split_at:].lstrip("\n")


def download_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


async def send_photos(update: Update, urls) -> None:
    """Send photos by URL; if Telegram can't fetch it, download and upload."""
    if not update.message:
        return

    for url in (urls or [])[:2]:
        try:
            await update.message.reply_photo(photo=url)
            continue
        except Exception as exc:
            print(f"Photo by URL failed ({url}): {exc}")

        try:
            data = await asyncio.to_thread(download_bytes, url)
            await update.message.reply_photo(photo=io.BytesIO(data))
        except Exception as exc:
            print(f"Photo upload failed ({url}): {exc}")
            await update.message.reply_text(f"🖼️ {url}")


async def send_stop(update: Update, tour: dict, index: int) -> None:
    if tour.get("tour_type") == "governorate":
        text = format_governorate_tour_stop(tour, index)
    else:
        text = format_museum_tour_stop(tour["plan"], index)
    await send_long_reply(update, text)
    url = (tour["plan"]["stops"][index].get("image_url") or "").strip()
    if url.startswith("http"):
        await send_photos(update, [url])


# =========================================================
# 7. COMMANDS
# =========================================================
async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(
            "Welcome to Egyptian Heritage AI! 🏺\n"
            "Ask about Egyptian museums, monuments, or artifacts, "
            "or send a photo.\n\n"
            "🧭 /tour — Explore Egypt by governorate\n"
            "🏛️ /gem — Grand Egyptian Museum tour\n"
            "📚 /bibliotheca — Bibliotheca Alexandrina tour\n"
            "🔎 /ask — Return to questions"
        )


async def new_chat(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["history"] = []
    context.user_data.pop("tour", None)
    context.user_data.pop("tour_state", None)

    if update.message:
        await update.message.reply_text("Conversation history and tour session cleared.")


async def ask_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("tour_state", None)
    context.user_data.pop("tour", None)
    if update.message:
        await update.message.reply_text(
            "Ask Mode is active. Ask a question or send a photo."
        )


async def start_tour(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("tour", None)
    context.user_data.pop("pending_governorate", None)
    context.user_data["tour_state"] = "in_egypt"
    if update.message:
        await update.message.reply_text(
            "Let's plan your Egypt heritage tour! 🧭\n"
            "Are you currently in Egypt? Reply Yes or No."
        )


async def start_museum_tour(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("tour", None)
    context.user_data["tour_state"] = "museum"
    if update.message:
        await update.message.reply_text(
            "Which museum would you like to explore?\n"
            "Then I'll ask for the tour duration and your interests."
        )


async def start_gem_tour(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("tour", None)
    context.user_data.pop("tour_state", None)
    await create_tour_from_answers(update, context, "Grand Egyptian Museum", 45, "general")


async def start_bibliotheca_tour(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("tour", None)
    context.user_data.pop("tour_state", None)
    await create_tour_from_answers(update, context, "Bibliotheca Alexandrina", 45, "general")


async def start_governorate_tour(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("tour", None)
    context.user_data["tour_state"] = "governorate"
    choices = get_governorates()
    preview = "\n".join(f"• {x}" for x in choices[:50]) or "No governorates are available."
    await update.message.reply_text(
        "Let's plan a governorate heritage tour.\n"
        "Which Egyptian governorate do you want to explore?\n\n" + preview
    )


async def next_stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return

    tour = context.user_data.get("tour")
    if not tour:
        await update.message.reply_text("There is no active tour. Use /tour, /gem, or /bibliotheca first.")
        return

    next_index = tour["current_stop"] + 1
    if next_index >= len(tour["plan"].get("stops", [])):
        await update.message.reply_text(
            "You have reached the end of this tour. Use /tour, /gem, or /bibliotheca to create another one."
        )
        return

    tour["current_stop"] = next_index
    await send_stop(update, tour, next_index)


async def repeat_stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return

    tour = context.user_data.get("tour")
    if not tour:
        await update.message.reply_text("There is no active tour. Use /tour, /gem, or /bibliotheca first.")
        return

    await send_stop(update, tour, tour["current_stop"])


async def end_tour(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.pop("tour", None)
    context.user_data.pop("tour_state", None)
    if update.message:
        await update.message.reply_text(
            "Your tour has ended. Use /tour, /governorate_tour, or /ask."
        )


# =========================================================
# 8. MESSAGE PROCESSING
# =========================================================
async def create_tour_from_answers(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    museum_name: str,
    duration: int,
    interest: str,
):
    source_key = choose_tour_source(museum_name)

    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action="typing"
    )

    try:
        plan, stops = await asyncio.to_thread(
            generate_tour, museum_name, duration, interest, source_key
        )

        if not stops:
            notice = plan.get(
                "notice",
                "The available database does not contain enough verified details "
                "to build this tour.",
            )
            await update.message.reply_text(
                "I couldn't create a reliable tour from the available database.\n\n"
                f"{notice}\n\n"
                "You can try another museum or use /ask."
            )
            context.user_data.pop("tour_state", None)
            return

        context.user_data["tour"] = {
            "tour_type": "museum",
            "plan": plan,
            "current_stop": 0,
            "source_key": source_key,
            "museum_name": museum_name,
        }
        context.user_data.pop("tour_state", None)

        notice = plan.get("notice")
        if notice:
            await update.message.reply_text(f"Tour note: {notice}")

        await send_stop(update, context.user_data["tour"], 0)

    except Exception as exc:
        print(f"Tour generation error: {exc}")
        await update.message.reply_text(
            "Sorry, I couldn't create the tour right now. Please try again."
        )


async def create_governorate_tour_from_answers(update, context, governorate, interest):
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    try:
        result = await asyncio.to_thread(build_governorate_tour, governorate, interest)
        plan, museums, artifacts, alex_artifacts, sites, gem_records = result
        if not plan.get("stops"):
            await update.message.reply_text(
                "I couldn't create a reliable tour from the available data.\n"
                + str(plan.get("notice", "No matching records were found."))
            )
            context.user_data.pop("tour_state", None)
            return
        tour = {
            "tour_type": "governorate",
            "plan": plan,
            "governorate": governorate,
            "current_stop": 0,
            "museums": museums,
            "artifacts": artifacts,
            "alex_artifacts": alex_artifacts,
            "sites": sites,
            "gem_records": gem_records,
        }
        context.user_data["tour"] = tour
        context.user_data.pop("tour_state", None)
        if plan.get("notice"):
            await update.message.reply_text(f"Tour note: {plan['notice']}")
        await send_stop(update, tour, 0)
    except Exception as exc:
        print(f"Governorate tour generation error: {exc}")
        traceback.print_exc()
        await update.message.reply_text("Sorry, I couldn't create the governorate tour. Please try again.")


async def process_user_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    question: str,
    image_bytes=None,
    mime_type="image/jpeg",
):
    if not update.message or not update.effective_chat:
        return

    state = context.user_data.get("tour_state")

    if state == "in_egypt" and not image_bytes:
        value = norm(question)
        if value in {"yes", "y", "yeah", "yep", "أيوه", "ايوه", "نعم", "اه", "آه"}:
            context.user_data["tour_state"] = "governorate"
            choices = get_governorates()
            preview = "\n".join(f"• {x}" for x in choices[:50]) or "No governorates are available."
            await update.message.reply_text(
                "Great! Which Egyptian governorate would you like to explore?\n\n" + preview
            )
            return
        if value in {"no", "n", "nope", "لا", "لأ", "لسه", "not yet"}:
            context.user_data["tour_state"] = "governorate"
            choices = get_governorates()
            preview = "\n".join(f"• {x}" for x in choices[:50]) or "No governorates are available."
            await update.message.reply_text(
                "No problem! You can explore Egypt remotely. Choose a governorate:\n\n" + preview
            )
            return
        await update.message.reply_text("Please reply Yes or No: are you currently in Egypt?")
        return

    if state == "governorate" and not image_bytes:
        chosen = question.strip()
        matches = get_governorates()
        match = next((x for x in matches if norm(x) == norm(chosen)), None)
        if not match:
            await update.message.reply_text(
                "I couldn't match that governorate to the database. Please use one of the listed names."
            )
            return
        context.user_data["pending_governorate"] = match
        context.user_data["tour_state"] = "governorate_interest"
        await update.message.reply_text(
            "What are you interested in? For example: museums, ancient history, archaeological sites, or a general visit."
        )
        return

    if state == "governorate_interest" and not image_bytes:
        await create_governorate_tour_from_answers(
            update, context, context.user_data.get("pending_governorate", ""), question.strip()
        )
        return

    if state == "museum" and not image_bytes:
        context.user_data["pending_tour_museum"] = question.strip()
        context.user_data["tour_state"] = "duration"
        await update.message.reply_text(
            "How long should the tour be?\nEnter the duration in minutes, for example: 30"
        )
        return

    if state == "duration" and not image_bytes:
        try:
            duration = int(question.strip())
            if duration < 5 or duration > 240:
                raise ValueError
        except ValueError:
            await update.message.reply_text("Please enter a number between 5 and 240 minutes.")
            return
        context.user_data["pending_tour_duration"] = duration
        context.user_data["tour_state"] = "interest"
        await update.message.reply_text(
            "What are you most interested in? For example: artifacts, ancient history, architecture, or a general tour."
        )
        return

    if state == "interest" and not image_bytes:
        await create_tour_from_answers(
            update, context, context.user_data.get("pending_tour_museum", "Grand Egyptian Museum"),
            context.user_data.get("pending_tour_duration", 30), question.strip()
        )
        return

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    history = context.user_data.get("history", [])
    tour = context.user_data.get("tour")

    try:
        if tour and tour.get("tour_type") == "governorate":
            if image_bytes:
                stop = tour["plan"]["stops"][tour["current_stop"]]
                contextual_question = (
                    f"{question}\\nThe user is currently on a governorate tour in "
                    f"{tour['governorate']}; current stop: {stop.get('stop_name', '')}."
                )
                result = await asyncio.to_thread(
                    unified_chatbot, contextual_question, history.copy(), image_bytes, mime_type
                )
            else:
                answer = await asyncio.to_thread(
                    answer_governorate_tour_question, tour, question, history.copy(),
                    None, mime_type
                )
                result = {"text": answer, "images": []}
        elif tour:
            stop = tour["plan"]["stops"][tour["current_stop"]]
            tour_context = (
                f"Guided tour of {tour['museum_name']}. Current stop: "
                f"{stop.get('stop_name', '')}. Location: {stop.get('hall_or_location', '')}. "
                f"Details: {stop.get('database_details', '')}. Answer as a friendly guide."
            )
            keys = (tour["source_key"], "ARTIFACTS") if tour["source_key"] == "MUSEUMS" else (tour["source_key"],)
            keywords = [tour["museum_name"], stop.get("stop_name", "")]
            if image_bytes:
                result = await asyncio.to_thread(
                    unified_chatbot, question, history.copy(), image_bytes, mime_type
                )
            else:
                result = await asyncio.to_thread(
                    answer_from_sources, keys, question, history.copy(), None, mime_type,
                    tour_context, keywords, "", len(keys) > 1
                )
        else:
            result = await asyncio.to_thread(
                unified_chatbot, question, history.copy(), image_bytes, mime_type
            )

        answer = result["text"]
        user_parts = [types.Part(text=question)]
        if image_bytes:
            user_parts.append(make_image_part(image_bytes, mime_type))
        history.extend([
            types.Content(role="user", parts=user_parts),
            types.Content(role="model", parts=[types.Part(text=answer)])
        ])
        context.user_data["history"] = history[-8:]
        await send_long_reply(update, answer)
        if result.get("images"):
            await send_photos(update, result["images"])
    except Exception as exc:
        print("ERROR:", str(exc))
        traceback.print_exc()
        await update.message.reply_text("Sorry, something went wrong. Please try again.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    await process_user_message(update, context, update.message.text)


async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return

    image_bytes = None
    mime_type = "image/jpeg"

    try:
        if update.message.photo:
            telegram_file = await context.bot.get_file(update.message.photo[-1].file_id)
            image_bytes = bytes(await telegram_file.download_as_bytearray())

        elif update.message.document and update.message.document.mime_type:
            document = update.message.document
            mime_type = document.mime_type

            if not mime_type.startswith("image/"):
                await update.message.reply_text("Please send an image file.")
                return

            telegram_file = await context.bot.get_file(document.file_id)
            image_bytes = bytes(await telegram_file.download_as_bytearray())

        if not image_bytes:
            await update.message.reply_text("I couldn't read this image.")
            return

        question = (
            update.message.caption
            or "ايه ده؟ عرّفني على الأثر أو المكان في الصورة."
        )

        await process_user_message(
            update, context, question, image_bytes=image_bytes, mime_type=mime_type
        )

    except Exception as exc:
        print(f"Image processing error: {exc}")
        await update.message.reply_text(
            "Sorry, I couldn't process this image. Please try another image."
        )


# =========================================================
# 9. MAIN APPLICATION
# =========================================================
def main() -> None:
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("new", new_chat))
    app.add_handler(CommandHandler("ask", ask_mode))
    app.add_handler(CommandHandler("tour", start_tour))
    app.add_handler(CommandHandler("museumtour", start_museum_tour))
    app.add_handler(CommandHandler("gem", start_gem_tour))
    app.add_handler(CommandHandler("bibliotheca", start_bibliotheca_tour))
    app.add_handler(CommandHandler("governorate_tour", start_governorate_tour))
    app.add_handler(CommandHandler("gtour", start_governorate_tour))
    app.add_handler(CommandHandler("next", next_stop))
    app.add_handler(CommandHandler("repeat", repeat_stop))
    app.add_handler(CommandHandler("endtour", end_tour))

    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_text))
    app.add_handler(
        MessageHandler(filters.PHOTO | filters.Document.IMAGE, handle_image)
    )

    def _run_bot():
        asyncio.set_event_loop(asyncio.new_event_loop())
        app.run_polling(stop_signals=None)

    thread = threading.Thread(target=_run_bot, name="egyptian-heritage-ai-bot")
    thread.start()
    thread.join()


if __name__ == "__main__":
    main()
