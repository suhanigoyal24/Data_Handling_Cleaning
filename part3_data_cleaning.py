"""
Part 3 – Data Cleaning Script
Author  : Suhani Goyal
Input   : question_bank_messy_large.xlsx
Output  : question_bank_cleaned.csv  /  question_bank_cleaned.xlsx

Issues found and fixed
──────────────────────
1. subject        – Mixed case ("MATH", "math", "Mathematics") → "Mathematics"
2. grade          – Roman numerals ("VII", "Six"), missing values → int or NaN
3. difficulty     – Abbreviations ("H","E","M","MED","EASY","unknown") → easy/medium/hard/NaN
4. competency     – Inconsistent casing ("ALGEBRA", "fractions") → Title Case
5. question_type  – Mixed case ("mcq", "MCQ") → Canonical Title Case / "MCQ"
6. marks          – Numeric words ("two") and floats → int or NaN
7. last_used_date – Excel date serials (e.g. 45702) and "14-03-2025" → YYYY-MM-DD
8. question_text  – Leading/trailing whitespace stripped; NaN left as-is (structural missing)
"""

import pandas as pd
import numpy as np
import os

import glob

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def _find_messy_file(script_dir):
    # Try known exact names first
    for name in [
        "Part_3_Data_Cleaning - question_bank_messy_large.xlsx",
        "Part_3_Data_Cleaning_-_question_bank_messy_large.xlsx",
        "question_bank_messy_large.xlsx",
    ]:
        path = os.path.join(script_dir, name)
        if os.path.exists(path):
            return path
    # Auto-scan for any xlsx with "messy" in the name
    for path in glob.glob(os.path.join(script_dir, "*.xlsx")):
        if "messy" in os.path.basename(path).lower():
            return path
    return None

INPUT_FILE  = _find_messy_file(_SCRIPT_DIR)
OUTPUT_CSV  = os.path.join(_SCRIPT_DIR, "question_bank_cleaned.csv")
OUTPUT_XLSX = os.path.join(_SCRIPT_DIR, "question_bank_cleaned.xlsx")


def clean_question_bank(filepath: str) -> pd.DataFrame:
    # ── Load ──────────────────────────────────────────────────────────────────
    ext = os.path.splitext(filepath)[1].lower()
    df = pd.read_excel(filepath) if ext in (".xlsx", ".xls") else pd.read_csv(filepath)
    print(f"Loaded {len(df)} rows from '{filepath}'")

    # Normalise column names
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    # ── 1. subject ────────────────────────────────────────────────────────────
    df["subject"] = df["subject"].str.strip().str.title()
    df["subject"] = df["subject"].replace({"Math": "Mathematics", "Maths": "Mathematics"})

    # ── 2. grade ─────────────────────────────────────────────────────────────
    roman = {"VII": 7, "VI": 6, "SIX": 6, "SEVEN": 7, "FIVE": 5}

    def clean_grade(v):
        if pd.isna(v):
            return np.nan
        s = str(v).strip()
        if s.upper() in roman:
            return roman[s.upper()]
        try:
            return int(float(s))
        except ValueError:
            return np.nan

    df["grade"] = df["grade"].apply(clean_grade)

    # ── 3. difficulty ─────────────────────────────────────────────────────────
    # Normalise to lowercase+strip BEFORE map lookup so "Hard"/"HARD"/"H" all match
    diff_map = {
        "easy": "easy", "e": "easy",
        "medium": "medium", "med": "medium", "m": "medium",
        "hard": "hard", "h": "hard",
        "unknown": np.nan,
    }

    def clean_difficulty(v):
        if pd.isna(v):
            return np.nan
        return diff_map.get(str(v).strip().lower(), np.nan)

    df["difficulty"] = df["difficulty"].apply(clean_difficulty)

    # ── 4. competency ─────────────────────────────────────────────────────────
    df["competency"] = df["competency"].str.strip().str.title()

    # ── 5. question_type ──────────────────────────────────────────────────────
    qt_map = {
        "mcq": "MCQ",
        "short answer": "Short Answer",
        "word problem": "Word Problem",
        "true/false": "True/False",
    }

    def clean_qtype(v):
        if pd.isna(v):
            return np.nan
        key = str(v).strip().lower()
        return qt_map.get(key, str(v).strip().title())

    df["question_type"] = df["question_type"].apply(clean_qtype)

    # ── 6. marks ──────────────────────────────────────────────────────────────
    word_nums = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}

    def clean_marks(v):
        if pd.isna(v):
            return np.nan
        s = str(v).strip().lower()
        if s in word_nums:
            return word_nums[s]
        try:
            return int(float(s))
        except ValueError:
            return np.nan

    df["marks"] = df["marks"].apply(clean_marks)

    # ── 7. last_used_date ─────────────────────────────────────────────────────
    def clean_date(v):
        if pd.isna(v):
            return np.nan
        # pandas/openpyxl already parses most Excel date serials into datetime objects
        import datetime
        if isinstance(v, (datetime.datetime, pd.Timestamp)):
            return pd.Timestamp(v).strftime("%Y-%m-%d")
        # Remaining values are strings like "14-03-2025"
        s = str(v).strip()
        for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
            try:
                return pd.to_datetime(s, format=fmt).strftime("%Y-%m-%d")
            except ValueError:
                pass
        return np.nan

    df["last_used_date"] = df["last_used_date"].apply(clean_date)

    # ── 8. question_text ──────────────────────────────────────────────────────
    df["question_text"] = df["question_text"].str.strip()

    return df


def print_summary(raw: pd.DataFrame, clean: pd.DataFrame) -> None:
    print("\n" + "=" * 56)
    print("  Cleaning Summary")
    print("=" * 56)
    print(f"  Rows           : {len(raw)}")
    print(f"  Columns        : {raw.shape[1]}")
    print()
    print("  Null counts BEFORE → AFTER:")
    for col in raw.columns:
        before = raw[col].isna().sum()
        after  = clean[col].isna().sum()
        flag   = " ✓" if before > after else ("  " if before == after else " !")
        print(f"    {col:<20} {before:>5} → {after:>5}{flag}")
    print()
    print("  difficulty values after cleaning:")
    print("   ", clean["difficulty"].value_counts(dropna=False).to_dict())
    print("  subject values after cleaning:")
    print("   ", clean["subject"].value_counts(dropna=False).to_dict())
    print("  grade values after cleaning:")
    print("   ", clean["grade"].value_counts(dropna=False).to_dict())
    print("=" * 56)


if __name__ == "__main__":
    if INPUT_FILE is None:
        print("ERROR: Could not find the messy question bank file.")
        print("Folder searched: " + _SCRIPT_DIR)
        print("Please put 'Part_3_Data_Cleaning - question_bank_messy_large.xlsx'")
        print("in the same folder as this script and run again.")
        raise SystemExit(1)

    print("Using input file: " + INPUT_FILE)
    raw_df   = pd.read_excel(INPUT_FILE)
    raw_df.columns = [c.strip().lower().replace(" ", "_") for c in raw_df.columns]

    cleaned_df = clean_question_bank(INPUT_FILE)

    print_summary(raw_df, cleaned_df)

    cleaned_df.to_csv(OUTPUT_CSV, index=False)
    cleaned_df.to_excel(OUTPUT_XLSX, index=False)
    print(f"\n  ✓ Saved: {OUTPUT_CSV}")
    print(f"  ✓ Saved: {OUTPUT_XLSX}")
