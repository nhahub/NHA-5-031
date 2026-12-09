# Databricks notebook source
"""Clean & standardize bibliotheca_alex.csv with pandas.

Usage: python clean_bibliotheca_alex.py [input.csv] [output.csv]
"""
import re
import unicodedata

import pandas as pd

SRC = "/Volumes/bibliothecaalexandrina/process&clean/data/bibliotheca_alex.csv"

OUT = "/Volumes/bibliothecaalexandrina/process&clean/data/bibliotheca_alex_clean.csv"

UNKNOWN, UNSPEC = "Unknown", "Unspecified"
UNKNOWN_TOKENS = {"unknown", "n/a", "na", "none", "-", "?", ""}

ORD_WORDS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
    "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11,
    "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15,
    "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19,
    "twentieth": 20,
}

PERIOD_RULES = [
    (r"ancient egyptian", "Ancient Egyptian Period"),
    (r"graeco|greco", "Graeco-Roman Period"),
    (r"byzantine", "Byzantine Period"),
    (r"islamic", "Islamic Period"),
    (r"ottoman", "Ottoman Period"),
    (r"coptic", "Coptic Period"),
]

SUB_RULES = [
    (r"first intermediate", "First Intermediate Period"),
    (r"second intermediate", "Second Intermediate Period"),
    (r"third intermediate", "Third Intermediate Period"),
    (r"late period", "Late Period"),
    (r"new kingdom", "New Kingdom"),
    (r"middle kingdom", "Middle Kingdom"),
    (r"old kingdom", "Old Kingdom"),
    (r"predynastic", "Predynastic Period"),
    (r"early dynastic", "Early Dynastic Period"),
    (r"ptolemaic", "Ptolemaic Period"),
    (r"roman", "Roman Period"),
    (r"mamluk", "Mamluk Period"),
    (r"fatimid", "Fatimid Period"),
    (r"ayyubid", "Ayyubid Period"),
    (r"umayyad", "Umayyad Period"),
    (r"abbasid", "Abbasid Period"),
    (r"tulunid", "Tulunid Period"),
]


# ---------------------------------------------------------------- helpers
def ordinal(n):
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def norm_text(x):
    """Unicode / quotes / dashes / whitespace normalization."""
    if pd.isna(x):
        return None
    s = unicodedata.normalize("NFKC", str(x))
    s = re.sub(r"[\u200b-\u200f\u202a-\u202e\u064b-\u065f\ufeff]", "", s)
    s = s.replace("\u2019", "'").replace("\u2018", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = re.sub(r"[\u2012\u2013\u2014]", "-", s)
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r"\s*\n\s*", "\n", s).strip()
    return s or None


def fill_unknown(s):
    return UNKNOWN if s is None or s.strip().lower() in UNKNOWN_TOKENS else s


def cap(s):
    return s[:1].upper() + s[1:] if s else s


def balance_parens(s):
    out, depth = [], 0
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            if depth == 0:
                continue
            depth -= 1
        out.append(ch)
    return "".join(out) + ")" * depth


def split_top(s, sep=","):
    """Split on `sep` outside parentheses."""
    out, cur, depth = [], [], 0
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(depth - 1, 0)
        if ch == sep and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return [p.strip() for p in out if p.strip()]


def split_parens(s):
    """Return (text outside parentheses, [top-level parenthetical notes])."""
    base, notes, buf, depth = [], [], [], 0
    for ch in s:
        if ch == "(":
            if depth > 0:
                buf.append(ch)
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                notes.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        elif depth > 0:
            buf.append(ch)
        else:
            base.append(ch)
    text = re.sub(r"\s+", " ", "".join(base)).strip()
    return text, [n for n in notes if n and n != "?"]


def parse_multi(s, prefix_regex):
    """Strip 'Category:' / 'Material(s):' prefix, split lines, de-duplicate."""
    if s is None:
        return []
    s = re.sub(rf"^{prefix_regex}\s*:\s*", "", s, flags=re.I)
    lines = [p.strip() for p in s.split("\n") if p.strip()]
    return list(dict.fromkeys(lines))


# ---------------------------------------------------------------- column parsers
def parse_category(s):
    lines = parse_multi(s, r"category")
    if not lines or fill_unknown(lines[0]) == UNKNOWN:
        return dict(category_main=UNKNOWN, category_sub=UNKNOWN,
                    category_type=UNKNOWN, category_full=UNKNOWN)
    parts = [p.strip() for p in lines[0].split(",") if p.strip()]
    return dict(
        category_main=cap(parts[0]),
        category_sub=cap(parts[1]) if len(parts) > 1 else UNSPEC,
        category_type=cap(", ".join(parts[2:])) if len(parts) > 2 else UNSPEC,
        category_full=" | ".join(cap(l) for l in lines),
    )


def parse_material(s):
    lines = parse_multi(s, r"material\(s\)")
    if not lines or fill_unknown(lines[0]) == UNKNOWN:
        return dict(material_group=UNKNOWN, material_detail=UNKNOWN, material_full=UNKNOWN)
    parts = [p.strip() for p in lines[0].split(",") if p.strip()]
    return dict(
        material_group=cap(parts[0]),
        material_detail=cap(", ".join(parts[1:])) if len(parts) > 1 else UNSPEC,
        material_full=" | ".join(cap(l) for l in lines),
    )


def std_century(s):
    for word, n in ORD_WORDS.items():
        s = re.sub(rf"\b{word}\b(?=\s+cent)", ordinal(n), s, flags=re.I)
    s = re.sub(r"\bcent(?:ury)?\b\.?\s*", "century ", s, flags=re.I)
    return re.sub(r"\s+", " ", s).strip()


def parse_years(s):
    # 1) explicit range, e.g. (1550-1069 BCE), (332 BCE-395 CE), (641-1517)
    m = re.search(r"(\d{1,4})\s*(BCE|CE)?\s*-\s*(\d{1,4})\s*(BCE|CE)?", s)
    if m:
        a, e1, b, e2 = m.groups()
        e_end = e2 or e1 or "CE"
        e_start = e1 or e_end
        y1 = int(a) * (-1 if e_start == "BCE" else 1)
        y2 = int(b) * (-1 if e_end == "BCE" else 1)
        return min(y1, y2), max(y1, y2)
    # 2) centuries, e.g. "4th to 5th century CE", "2nd to 1st century BCE"
    if re.search(r"century", s, re.I):
        text = s[: s.lower().rfind("century")]
        nums = [int(n) for n in re.findall(r"(\d+)(?:st|nd|rd|th)", text)]
        if nums:
            lo, hi = min(nums), max(nums)
            if "BCE" in s:
                return -hi * 100, -((lo - 1) * 100 + 1)
            return (lo - 1) * 100 + 1, hi * 100
    # 3) single year, e.g. "537 CE", "1780"
    m = re.search(r"\b(\d{3,4})\s*(BCE|CE)?\b", s)
    if m:
        y = int(m.group(1)) * (-1 if m.group(2) == "BCE" else 1)
        return y, y
    return None, None


def parse_date(s):
    s = fill_unknown(s)
    if s == UNKNOWN:
        return dict(date_full=UNKNOWN, period=UNKNOWN, sub_period=UNKNOWN,
                    date_detail=UNKNOWN, year_start=None, year_end=None)
    s = std_century(s)
    parts = split_top(s)
    period, rest = UNSPEC, parts
    for pat, name in PERIOD_RULES:
        if parts and re.search(pat, parts[0], re.I):
            period, rest = name, parts[1:]
            break
    sub = UNSPEC
    if rest:
        base, _ = split_parens(rest[0])
        for pat, name in SUB_RULES:
            if re.search(pat, base, re.I):
                sub, rest = name, rest[1:]
                break
    y1, y2 = parse_years(s)
    return dict(date_full=s, period=period, sub_period=sub,
                date_detail=", ".join(rest) or UNSPEC, year_start=y1, year_end=y2)


def parse_provenance(s):
    s = balance_parens(fill_unknown(s))
    parts = split_top(s)
    region, notes = split_parens(parts[0])
    if region.lower() == "unknown":
        region = UNKNOWN
    elif re.match(r"upper egypt", region, re.I):
        region = "Upper Egypt"
    elif re.match(r"lower egypt", region, re.I):
        region = "Lower Egypt"
    gov = site = detail = UNKNOWN if region == UNKNOWN else UNSPEC
    if region != UNKNOWN:
        if len(parts) > 1:
            gov, n = split_parens(parts[1])
            notes += n
        if len(parts) > 2:
            site = parts[2]
        if len(parts) > 3:
            detail = ", ".join(parts[3:])
    return dict(region=region, governorate=gov, site=site, site_detail=detail,
                provenance_note="; ".join(notes) or UNSPEC, provenance_full=s)


def parse_hall(s):
    s = fill_unknown(s)
    s = re.sub(r"\bGreco-", "Graeco-", s)
    if s == UNKNOWN:
        return dict(hall_name=UNKNOWN, showcase_no=UNSPEC, on_display=False)
    if re.match(r"where to find\s*:\s*storeroom", s, re.I):
        return dict(hall_name="Storeroom", showcase_no=UNSPEC, on_display=False)
    m = re.match(r"(.+?),\s*showcase\s+(\S+)$", s, re.I)
    if m:
        return dict(hall_name=m.group(1).strip(), showcase_no=m.group(2).upper(), on_display=True)
    return dict(hall_name=s, showcase_no=UNSPEC, on_display=True)


def period_from_year(y):
    if y < -332:
        return "Ancient Egyptian Period"
    if y < 395:
        return "Graeco-Roman Period"
    if y < 641:
        return "Byzantine Period"
    if y < 1517:
        return "Islamic Period"
    if y < 1922:
        return "Ottoman Period"
    return "Modern Period"


# ---------------------------------------------------------------- pipeline
raw = pd.read_csv(SRC, encoding="utf-8-sig")
raw.columns = ["monument_name", "category", "date", "provenance", "material", "hall"]  # 'Matrial' typo fixed
raw = raw.apply(lambda col: col.map(norm_text))

df = pd.DataFrame({"monument_name": raw["monument_name"].map(lambda x: cap(fill_unknown(x)))})
for col, fn in [("category", parse_category), ("material", parse_material),
                ("date", parse_date), ("provenance", parse_provenance), ("hall", parse_hall)]:
    df = df.join(pd.DataFrame(raw[col].map(fn).tolist(), index=raw.index))

# period missing but a year/century is given -> infer period from the mid-year (flagged)
df["period_inferred"] = False
mask = (df["period"] == UNSPEC) & df["year_start"].notna()
df.loc[mask, "period"] = ((df.loc[mask, "year_start"] + df.loc[mask, "year_end"]) / 2).map(period_from_year)
df.loc[mask, "period_inferred"] = True

# exact duplicates -> one row + quantity (the source has no ID column)
cols = list(df.columns)
df = df.groupby(cols, dropna=False, sort=False).size().reset_index(name="quantity")
df.insert(0, "artifact_id", range(1, len(df) + 1))
df[["year_start", "year_end"]] = df[["year_start", "year_end"]].astype("Int64")

order = ["artifact_id", "monument_name", "quantity",
         "category_main", "category_sub", "category_type", "category_full",
         "material_group", "material_detail", "material_full",
         "period", "period_inferred", "sub_period", "date_detail", "year_start", "year_end", "date_full",
         "region", "governorate", "site", "site_detail", "provenance_note", "provenance_full",
         "hall_name", "showcase_no", "on_display"]
df = df[order]

# ---------------------------------------------------------------- validation
text_cols = [c for c in df.columns if pd.api.types.is_string_dtype(df[c])]
assert df.drop(columns=["year_start", "year_end"]).notna().all().all(), "unexpected nulls"
assert df["artifact_id"].is_unique
assert all((df[c] == df[c].str.strip()).all() for c in text_cols), "untrimmed whitespace"
print(f"raw rows: {len(raw)} -> clean rows: {len(df)} (sum of quantity = {df['quantity'].sum()})")

df.to_csv(OUT, index=False, encoding="utf-8")
print("saved:", OUT)