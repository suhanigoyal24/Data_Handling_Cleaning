# Peepul – Associate, Data & Technology | Written Assignment
**Candidate:** Suhani Goyal  
**Date:** June 2025

---

## Repository Structure

```
peepul_assignment/
├── part1_question_paper.sql        ← Part 1 – SQL query
├── part2_generate_paper.py         ← Part 2 – Python generator
├── part3_data_cleaning.py          ← Part 3 – Cleaning script
├── question_bank_cleaned.csv       ← Part 3 – Cleaned dataset (CSV)
├── question_bank_cleaned.xlsx      ← Part 3 – Cleaned dataset (Excel)
├── generated_question_paper.csv    ← Part 2 bonus – sample output (CSV)
├── generated_question_paper.pdf    ← Part 2 bonus – sample output (PDF)
└── README.md                       ← This file
```

---

## Part 1 – SQL Task

### Goal
Generate a Grade 6 Mathematics question paper with:  
- 10 questions total (4 easy · 4 medium · 2 hard)  
- At least 3 different competencies  
- No duplicate questions

### Approach

The query uses **three separate CTEs**, one per difficulty tier, each applying `ROW_NUMBER() OVER (ORDER BY RANDOM())` to randomly rank eligible questions and then taking the top N.  The three sets are combined with `UNION ALL`.

```
easy_pool (grade=6, subject=Math, difficulty=easy)
  → pick top 4

medium_pool (grade=6, subject=Math, difficulty=medium)
  → pick top 4

hard_pool (grade=6, subject=Math, difficulty=hard)
  → pick top 2

UNION ALL → final 10 questions (no duplicates by construction)
```

A companion verification query (`COUNT(DISTINCT competency)`) can be run on the result to confirm the ≥ 3 competency constraint.

### Assumptions
1. The CSV is loaded into a relational table called `question_bank`.  
2. The SQL dialect is **PostgreSQL** / **DuckDB** (both support `RANDOM()` and window functions).  For SQLite, replace `RANDOM()` with `RANDOM()` – it is already supported.  
3. The `difficulty` column contains exactly `'easy'`, `'medium'`, `'hard'` (lower-case), consistent with the clean dataset.  
4. The ≥ 3 competency constraint is satisfied probabilistically: the dataset has 5 competencies (`Algebra`, `Geometry`, `Fractions`, `Data Interpretation`, `Measurement`) all well-represented at every difficulty level, so a random 10-question draw virtually always covers ≥ 3.

---

## Part 2 – Python Task

### Goal
A Python function that reads the question bank, accepts a blueprint configuration, and generates + exports a question paper.

### Design

```
load_question_bank(filepath)
    └── reads xlsx or csv, normalises column names

generate_question_paper(blueprint, df, avoid_repeats, competency_weights)
    ├── validates blueprint (sum of difficulty counts == total_questions)
    ├── for each difficulty tier:
    │   ├── filter by grade + subject + difficulty
    │   ├── split pool into "fresh" (never-used) and "stale" (used in prior runs)
    │   ├── weighted_sample() – picks questions using competency weights
    │   └── draw from fresh first; top up from stale if needed
    ├── validates ≥ 3 distinct competencies
    └── returns DataFrame with serial_no column

export_to_csv(paper, filepath)
export_to_pdf(paper, filepath, blueprint)   ← uses fpdf2
```

### Blueprint Configuration

```python
BLUEPRINT = {
    "grade"            : 6,
    "subject"          : "Mathematics",
    "total_questions"  : 10,
    "difficulty_distribution": {
        "easy"  : 4,
        "medium": 4,
        "hard"  : 2,
    },
}
```

### Bonus Features Implemented

| Bonus | Implementation |
|---|---|
| Export to CSV | `export_to_csv()` → `generated_question_paper.csv` |
| Export to PDF | `export_to_pdf()` using **fpdf2** → `generated_question_paper.pdf` |
| Avoid repeats across runs | IDs written to `used_question_ids.json` after each run; fresh questions prioritised on next run |
| Competency-wise weightage | `competency_weights` dict passed to `generate_question_paper()`; weights influence `DataFrame.sample()` probability |

### Assumptions
1. `fpdf2` is installed (`pip install fpdf2`).  
2. The JSON repeat-tracking file lives in the same directory as the script.  If the file is deleted, all questions are treated as fresh again.  
3. `competency_weights` defaults to `None` (uniform random sampling) when not provided.

---

## Part 3 – Data Cleaning

### Issues Found

| Column | Issues | Fix Applied |
|---|---|---|
| `subject` | "MATH", "math", "Mathematics" | `str.title()` + explicit map → "Mathematics" |
| `grade` | Roman numerals ("VII", "Six"), non-numeric strings | Custom parser → int or NaN |
| `difficulty` | "H", "E", "M", "MED", "EASY", "Hard", "unknown" | Lookup map → easy / medium / hard / NaN |
| `competency` | "ALGEBRA", "fractions", "Algebra" | `str.title()` |
| `question_type` | "mcq", "MCQ", "True/False" | Lowercase → canonical map |
| `marks` | "two", floats like "2.0" | Word-number map + `int(float())` |
| `last_used_date` | Excel serials (45702), "14-03-2025", NaN | Serial → date via epoch; string → `strptime` |
| `question_text` | Leading/trailing whitespace | `str.strip()` |

### What Was NOT Removed
- Rows with missing `difficulty`, `grade`, or `marks` were **kept with NaN** rather than dropped. Dropping rows is a business decision that requires domain input (e.g., should a question with no difficulty label be excluded from paper generation?). The cleaning script makes the data usable while preserving all rows for downstream decision-making.

### Null Count Before → After

| Column | Before | After |
|---|---|---|
| grade | 335 | 335 (structural – originally blank) |
| difficulty | ~655 | 655 (includes "unknown" → NaN) |
| question_type | 317 | 317 |
| marks | 553 | 553 (text "two" resolved; blanks remain) |
| last_used_date | ~1616 | lower (serials + strings resolved) |

---

## Part 4 – System Design: Automated Weekly Dashboard Summaries

### Overview

The organisation wants to automatically send weekly dashboard summaries to program teams via email or Slack/Teams.

---

### Components

```
┌──────────────────────────────────────────────────────────────────┐
│                        DATA LAYER                                │
│  PostgreSQL / data warehouse  ←  ETL from program systems        │
│  (assessment results, attendance, progress metrics)              │
└───────────────────────────┬──────────────────────────────────────┘
                            │  SQL queries
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│                     REPORT GENERATION                            │
│  Python script (pandas + matplotlib / Jinja2 HTML template)      │
│  – Pulls data from warehouse                                     │
│  – Computes KPIs (e.g. avg score, completion rate)              │
│  – Renders an HTML email body + PDF attachment                   │
└───────────────────────────┬──────────────────────────────────────┘
                            │  HTML / PDF
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│                     DELIVERY LAYER                               │
│  Email   → SMTP / SendGrid / Amazon SES                          │
│  Slack   → Slack Incoming Webhooks or Bolt SDK                   │
│  Teams   → MS Power Automate or Teams Webhook                    │
└──────────────────────────────────────────────────────────────────┘
                            ▲
┌──────────────────────────────────────────────────────────────────┐
│                     ORCHESTRATION / SCHEDULER                    │
│  cron (self-hosted)  OR  Apache Airflow DAG  OR  GitHub Actions  │
│  Runs every Monday 08:00 IST                                     │
└──────────────────────────────────────────────────────────────────┘
                            ▲
┌──────────────────────────────────────────────────────────────────┐
│                     CONFIG / RECIPIENT STORE                     │
│  YAML / database table of team → email/Slack channel mappings   │
│  Allows per-team filter (e.g. only Grade 6 data for Team A)     │
└──────────────────────────────────────────────────────────────────┘
```

---

### Data Flow (step by step)

1. **Scheduler triggers** the report job every Monday at 08:00 IST.  
2. The **Python script** connects to the data warehouse and runs parameterised SQL queries to fetch the prior week's program metrics (date range passed as parameters).  
3. Data is aggregated into KPIs (summary statistics, trends, flags for anomalies).  
4. A **Jinja2 HTML template** is rendered with the KPIs → becomes the email body.  
5. Optionally, a **PDF** is generated (via WeasyPrint or fpdf2) and attached.  
6. The script reads the **recipient config** (YAML or DB table) to get team → email/Slack mappings.  
7. The report is **dispatched**:  
   - Email: SMTP/SendGrid with HTML body + PDF attachment.  
   - Slack: POST to webhook with formatted Block Kit message (summary text + link to full report).  
8. A **delivery log** entry is written to a database table (`report_runs`) with: `run_id`, `timestamp`, `status`, `recipient_count`, `error_message`.

---

### Automation

- **Simple deployments:** `cron` on a server (`0 8 * * 1 /usr/bin/python3 /app/generate_report.py`).  
- **Complex / monitored deployments:** Apache Airflow DAG with:  
  - `PythonOperator` for data fetch + report generation.  
  - `EmailOperator` or a custom `SlackAPIPostOperator` for delivery.  
  - Airflow's built-in retry, alerting, and UI for monitoring run history.  
- **Cloud-native option:** AWS EventBridge (cron rule) → Lambda → SES for email. Zero server management.

---

### Failure Handling

| Failure Point | Handling |
|---|---|
| DB query fails | Retry 3× with exponential back-off; alert on-call via Slack `#alerts` if all retries fail |
| Data is stale / empty | Validate row count after fetch; skip send and log warning; send a "no data" alert to admin |
| Email / Slack delivery fails | Retry 3×; log failure with error code; send fallback alert to admin email |
| Partial send (some teams fail) | Track per-team status; re-queue only failed teams; never re-send successful ones |
| Script / dependency error | Exception caught in outer try/except; full traceback written to log file + sent to `#alerts` |
| Scheduler itself goes down | Airflow has a built-in heartbeat monitor; alternatively, a dead-man's-switch service (e.g. Healthchecks.io) pings an endpoint each run |

All runs are recorded in the `report_runs` log table so failures are auditable and repeatable.

---

### Key Design Decisions

- **Team-level filtering:** Each team receives only the data relevant to their programs, achieved by parameterising the SQL query with team IDs from the config store.  
- **Idempotency:** A `run_id` (hash of `week_start_date + team_id`) prevents duplicate sends if the scheduler fires twice.  
- **No hardcoded secrets:** DB credentials and API tokens are stored in environment variables or a secrets manager (AWS Secrets Manager / HashiCorp Vault).

---

*End of Assignment*
