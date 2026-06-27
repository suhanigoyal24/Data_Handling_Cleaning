"""
Part 2 - Question Paper Generator
Author  : Suhani Goyal
Dataset : Part_1_2_question_bank_-_question_bank_clean_1.xlsx  (the CLEAN file)

Usage:
    1. Place this script in the same folder as the clean question bank file.
    2. Run:  python part2_generate_paper.py
    3. For PDF export first run:  pip install fpdf2

    Or import and call generate_question_paper() with a custom blueprint.

NOTE: Do NOT point this at question_bank_cleaned.csv - that is the Part 3
output of the messy dataset and contains intentional NaN values.
"""

import os
import json
import pandas as pd
import numpy as np
from datetime import datetime

# ------------------------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------------------------
# The script tries each filename below in order and uses the first one found.
# Rename your clean question bank file to match one of these, or add its
# exact name as the first entry in the list.
# Always look in the same folder as this script file itself,
# regardless of which directory the terminal is in when you run it.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def _find_question_bank(script_dir):
    """
    Find the clean question bank file automatically.
    First tries known exact names, then scans for any xlsx/csv
    whose name contains 'question_bank' but NOT 'messy' or 'cleaned'.
    """
    import glob
    # 1. Try exact known names first
    exact = [
        "Part_1_2_question_bank - question_bank_clean_1.xlsx",
        "Part_1_2_question_bank_-_question_bank_clean_1.xlsx",
        "question_bank_clean.xlsx",
        "question_bank_clean.csv",
    ]
    for name in exact:
        path = os.path.join(script_dir, name)
        if os.path.exists(path):
            return path

    # 2. Scan folder for any xlsx/csv with 'question_bank' in the name
    #    that is NOT the messy or cleaned (Part 3) file
    for ext in ("*.xlsx", "*.csv"):
        for path in glob.glob(os.path.join(script_dir, ext)):
            fname = os.path.basename(path).lower()
            if "question_bank" in fname and "messy" not in fname and "cleaned" not in fname:
                return path

    return None

DATA_FILE = _find_question_bank(_SCRIPT_DIR)
USED_IDS_FILE = os.path.join(_SCRIPT_DIR, "used_question_ids.json")


# ------------------------------------------------------------------------------
# LOAD DATA
# ------------------------------------------------------------------------------
def load_question_bank(filepath: str) -> pd.DataFrame:
    """Load the question bank from an xlsx or csv file."""
    ext = os.path.splitext(filepath)[1].lower()
    if ext in (".xlsx", ".xls"):
        df = pd.read_excel(filepath)
    elif ext == ".csv":
        df = pd.read_csv(filepath)
    else:
        raise ValueError("Unsupported file type: " + ext)

    # Normalise column names
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    return df


# ------------------------------------------------------------------------------
# USED-ID TRACKING  (Bonus: avoid repeated questions across runs)
# ------------------------------------------------------------------------------
def load_used_ids() -> set:
    if os.path.exists(USED_IDS_FILE):
        with open(USED_IDS_FILE) as f:
            return set(json.load(f))
    return set()


def save_used_ids(used: set) -> None:
    with open(USED_IDS_FILE, "w") as f:
        json.dump(list(used), f)


# ------------------------------------------------------------------------------
# CORE GENERATOR
# ------------------------------------------------------------------------------
def generate_question_paper(
    blueprint: dict,
    df: pd.DataFrame,
    avoid_repeats: bool = True,
    competency_weights: dict = None,
) -> pd.DataFrame:
    """
    Generate a question paper from a question bank based on a blueprint.

    Parameters
    ----------
    blueprint : dict
        {
            "grade"                   : int,    e.g. 6
            "subject"                 : str,    e.g. "Mathematics"
            "total_questions"         : int,    e.g. 10
            "difficulty_distribution" : dict,   e.g. {"easy": 4, "medium": 4, "hard": 2}
        }
    df : pd.DataFrame
        The full question bank (already loaded).
    avoid_repeats : bool
        If True, questions used in previous runs are deprioritised.
    competency_weights : dict or None
        Maps competency -> weight (float). Higher = more likely to be picked.
        e.g. {"Algebra": 2.0, "Geometry": 1.5}

    Returns
    -------
    pd.DataFrame with a serial_no column prepended.
    """

    grade   = blueprint["grade"]
    subject = blueprint.get("subject", "Mathematics")
    dist    = blueprint["difficulty_distribution"]

    # Validate totals
    stated_total = sum(dist.values())
    if stated_total != blueprint["total_questions"]:
        raise ValueError(
            "difficulty_distribution sums to " + str(stated_total) +
            " but total_questions = " + str(blueprint["total_questions"])
        )

    used_ids = load_used_ids() if avoid_repeats else set()
    selected_frames = []

    for difficulty, count in dist.items():
        # Filter pool
        pool = df[
            (df["grade"]      == grade) &
            (df["subject"].str.lower()    == subject.lower()) &
            (df["difficulty"].str.lower() == difficulty.lower())
        ].copy()

        if pool.empty:
            raise ValueError(
                "No questions found for grade=" + str(grade) +
                ", subject=" + subject +
                ", difficulty=" + difficulty
            )

        # Weighted sampler helper
        def weighted_sample(frame, n):
            if competency_weights and not frame.empty:
                frame = frame.copy()
                frame["_weight"] = frame["competency"].map(
                    lambda c: competency_weights.get(c, 1.0)
                )
                n = min(n, len(frame))
                result = frame.sample(n=n, weights="_weight", replace=False)
                return result.drop(columns=["_weight"])
            n = min(n, len(frame))
            return frame.sample(n=n)

        # Prefer fresh (never-used) questions
        fresh = pool[~pool["question_id"].isin(used_ids)]
        stale = pool[ pool["question_id"].isin(used_ids)]

        if len(fresh) >= count:
            tier_selected = weighted_sample(fresh, count)
        else:
            tier_selected = weighted_sample(fresh, len(fresh))
            shortfall = count - len(fresh)
            if shortfall > 0 and not stale.empty:
                print("  Warning: only " + str(len(fresh)) +
                      " fresh '" + difficulty + "' questions available; " +
                      "reusing " + str(shortfall) + " from previous runs.")
                tier_selected = pd.concat(
                    [tier_selected, weighted_sample(stale, shortfall)],
                    ignore_index=True,
                )

        if len(tier_selected) < count:
            raise ValueError(
                "Not enough '" + difficulty + "' questions. " +
                "Need " + str(count) + ", found " + str(len(tier_selected)) + "."
            )

        selected_frames.append(tier_selected)

    paper = pd.concat(selected_frames, ignore_index=True)

    # Warn if competency diversity is low
    n_comp = paper["competency"].nunique()
    if n_comp < 3:
        print("  Warning: only " + str(n_comp) +
              " competency/ies in the generated paper.")

    # Add serial number
    paper = paper.reset_index(drop=True)
    paper.insert(0, "serial_no", paper.index + 1)

    # Persist used IDs
    if avoid_repeats:
        used_ids.update(paper["question_id"].tolist())
        save_used_ids(used_ids)

    return paper


# ------------------------------------------------------------------------------
# EXPORT HELPERS
# ------------------------------------------------------------------------------
def export_to_csv(paper: pd.DataFrame, filepath: str) -> None:
    paper.to_csv(filepath, index=False)
    print("  Saved CSV  ->  " + filepath)


def export_to_pdf(paper: pd.DataFrame, filepath: str, blueprint: dict) -> None:
    """Export the question paper as a formatted PDF. Requires fpdf2."""
    try:
        from fpdf import FPDF
    except ImportError:
        print("  PDF export skipped: fpdf2 is not installed.")
        print("  To enable PDF output, run:  pip install fpdf2")
        print("  Then re-run this script.")
        return

    total_marks = paper["marks"].sum()

    pdf = FPDF()
    pdf.add_page()

    # Header
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Question Paper",
             new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(
        0, 7,
        "Grade: " + str(blueprint["grade"]) +
        "   |   Subject: " + blueprint.get("subject", "Mathematics") +
        "   |   Total Marks: " + str(int(total_marks)),
        new_x="LMARGIN", new_y="NEXT", align="C",
    )
    pdf.cell(
        0, 7,
        "Generated: " + datetime.now().strftime("%d %b %Y, %H:%M"),
        new_x="LMARGIN", new_y="NEXT", align="C",
    )
    pdf.ln(5)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)

    # Questions
    pdf.set_font("Helvetica", "", 11)
    for _, row in paper.iterrows():
        marks_str = str(int(row["marks"])) if pd.notna(row["marks"]) else "?"
        q_text = (
            "Q" + str(int(row["serial_no"])) + ".  " +
            "[" + str(row["competency"]) +
            " | " + str(row["difficulty"]).capitalize() +
            " | " + str(row["question_type"]) +
            " | " + marks_str + " mark(s)]\n" +
            "  " + str(row["question_text"])
        )
        pdf.multi_cell(0, 8, q_text)
        pdf.ln(3)

    pdf.output(filepath)
    print("  Saved PDF  ->  " + filepath)


# ------------------------------------------------------------------------------
# MAIN - Demo run
# ------------------------------------------------------------------------------
if __name__ == "__main__":

    # Blueprint as per assignment
    BLUEPRINT = {
        "grade"           : 6,
        "subject"         : "Mathematics",
        "total_questions" : 10,
        "difficulty_distribution": {
            "easy"  : 4,
            "medium": 4,
            "hard"  : 2,
        },
    }

    # Optional: competency-wise weightage (Bonus feature)
    COMPETENCY_WEIGHTS = {
        "Algebra"            : 2.0,
        "Geometry"           : 1.5,
        "Fractions"          : 1.5,
        "Data Interpretation": 1.0,
        "Measurement"        : 1.0,
    }

    print("=" * 60)
    print("  Question Paper Generator")
    print("=" * 60)

    # Guard: make sure the correct source file is present
    if DATA_FILE is None:
        import glob
        print()
        print("  ERROR: Could not find the clean question bank file.")
        print("  Script folder: " + _SCRIPT_DIR)
        print()
        all_xlsx = glob.glob(os.path.join(_SCRIPT_DIR, "*.xlsx"))
        all_csv  = glob.glob(os.path.join(_SCRIPT_DIR, "*.csv"))
        found = all_xlsx + all_csv
        if found:
            print("  xlsx/csv files found in that folder:")
            for f in found:
                print("    " + os.path.basename(f))
        else:
            print("  No xlsx or csv files found in that folder at all.")
        print()
        print("  Please put the clean question bank xlsx (Part 1 & 2 file)")
        print("  in the same folder as this script, then run again.")
        raise SystemExit(1)

    df = load_question_bank(DATA_FILE)
    print("  Loaded " + str(len(df)) + " questions from '" + DATA_FILE + "'")

    paper = generate_question_paper(
        blueprint          = BLUEPRINT,
        df                 = df,
        avoid_repeats      = True,
        competency_weights = COMPETENCY_WEIGHTS,
    )

    print()
    print("  Generated " + str(len(paper)) + " questions")
    print("  Difficulty breakdown : " + str(paper["difficulty"].value_counts().to_dict()))
    print("  Competencies covered : " + str(sorted(paper["competency"].unique())))
    print()

    # Console preview
    display_cols = ["serial_no", "competency", "difficulty",
                    "question_type", "marks", "question_text"]
    print(paper[display_cols].to_string(index=False))

    # Exports (Bonus)
    print()
    export_to_csv(paper, "generated_question_paper.csv")
    export_to_pdf(paper, "generated_question_paper.pdf", BLUEPRINT)

    print()
    print("  Done.")
