<div align="center">

# 📄 Application Document Generator

**YASONTEC Technical Assessment · Youth Advancement Sontek Society**

A production-hardened FastAPI service that validates applicant fee requests, renders formatted `.docx` / `.pdf` documents via `docxtpl`, auto-migrates legacy SQLite databases without data loss, and exposes SQL-aggregated monthly reporting.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2%20%2F%20v1-e92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-Auto--Migrated-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
[![Tests](https://img.shields.io/badge/Tests-19%20Passing-brightgreen?logo=pytest&logoColor=white)](#-quick-start--testing)
[![License](https://img.shields.io/badge/License-Assessment-blue)](#-submission--ai-usage-statement)

</div>

---

## 📑 Table of Contents

- [At a Glance](#-at-a-glance)
- [System Architecture & Request Flow](#-system-architecture--request-flow)
- [Project Layout](#-project-layout)
- [Summary of Fixes — 11 Bugs Resolved](#-summary-of-fixes--11-bugs-resolved)
- [Implemented Features & Bonuses](#-implemented-features--bonuses)
- [API Reference](#-api-reference)
- [Quick Start & Testing](#-quick-start--testing)
- [Verify Legacy DB Migration & Monthly Report](#-verify-legacy-db-migration--monthly-report)
- [Submission & AI Usage Statement](#-submission--ai-usage-statement)

---

## 🎯 At a Glance

| | |
| --- | --- |
| **Language / Runtime** | Python 3.10+ · FastAPI · Pydantic v2 (v1 compatible) |
| **Document Engine** | `docxtpl` → `.docx`, LibreOffice headless → `.pdf` |
| **Persistence** | SQLite (auto-migrated, zero data loss) |
| **Test Coverage** | 19 tests passing (12 original + 7 feature/regression) |
| **Bugs Fixed** | 11 (each in an isolated, reviewable commit) |
| **Highlights** | Decimal money math · Unicode-safe filenames · SQL-aggregated monthly reports · Legacy DB repair script |

---

## 🏗 System Architecture & Request Flow

```text
  Client JSON (POST /generate?include_pdf=false)
        │
        ▼
  [app/models.py] ──▶ Pydantic Validation
        │             (HTTP 422 on: invalid dates, amounts ≤ 0, empty items)
        ▼
  [app/services.py] ──▶ build_context()
        │                 └──▶ [app/utils.py]
        │                        • Decimal totals
        │                        • %d/%m/%Y formatting
        │                        • currency rendering
        │                        • UUID-suffixed filenames
        ▼
  ┌───────────────────────────────────────────────────────┐
  │  DocxTemplate(templates/application_template.docx)    │
  │     └──▶ output/<name>_<hex>.docx                     │
  │          └──▶ (optional ?include_pdf=true)            │
  │              LibreOffice headless ──▶ .pdf            │
  └───────────────────────────────────────────────────────┘
        │
        ▼
  [app/db.py] ──▶ SQLite documents.db
                  (auto-migrated with application_date column)
        │
        ▼
  JSON Response { id, file_path, total, currency, (pdf_path) }
```

---

## 📁 Project Layout

```text
docgen-assessment/
├── app/
│   ├── main.py                   # FastAPI routes
│   ├── models.py                 # Pydantic models & strict validation
│   ├── services.py               # Context builder · DOCX render · PDF convert
│   ├── utils.py                  # Decimal math · formatting · Unicode filenames
│   └── db.py                     # SQLite · auto-migration · SQL monthly aggregation
├── scripts/
│   └── repair_legacy_db.py       # Idempotent repair tool for legacy_documents.db
├── templates/
│   └── application_template.docx # Word template (reference_number, currency, item tags)
├── sample_data/                  # Sample payloads & legacy_documents.db
├── tests/                        # 12 original + 7 new feature/regression tests
├── NOTES.md                      # Architecture, risks, setup, limitations
├── CHANGES.md                    # Root-cause analysis & commit-level changelog
└── requirements.txt
```

---

## 🐛 Summary of Fixes — 11 Bugs Resolved

> Every fix lands in its **own isolated commit** for clean review.

| # | 🐞 Bug | 🔍 Root Cause | ✅ Fix · Commit |
| :-: | --- | --- | --- |
| 1 | Server fails to start | `from docx_tpl import DocxTemplate` — import typo | `docxtpl` · `7b64405` |
| 2 | Document total too small | Off-by-one `range(len(items) - 1)` skipped last item | Iterate all items · `81e7362` |
| 3 | Float drift (`0.1 + 0.2`) *(hidden)* | Binary `float` addition in `calculate_total()` | `Decimal` · `ae39a19` |
| 4 | Amounts lose paisa / decimals | `int(amount)` truncated fraction | `Decimal.quantize("0.01")` · `e755b14` |
| 5 | Wrong month on date | `strftime("%d/%M/%Y")` used minutes `%M` | `%d/%m/%Y` · `6765576` |
| 6 | Bangla filenames overwrite | ASCII regex stripped Unicode → `.docx` w/o uniqueness | `"application"` fallback + UUID · `a2cb027` |
| 7 | Crash when `address` is `None` | Unconditional `data["address"].strip()` | Safe `(data.get("address") or "").strip()` · `bbe2f99` |
| 8 | Cross-applicant data leakage *(hidden)* | Mutable default `context={}` | `context=None` per call · `df7c87b` |
| 9 | Name & path swapped in `/documents` | Positional args reversed in `INSERT` | Corrected order · `fbc944b` |
| 10 | SQL injection + `O'Brien` crash *(hidden)* | Unparameterized f-string in `search_documents()` | Parameterized `LIKE ?` · `2aec412` |
| 11 | Empty Amount column in Word | Typo `{{ item.amount_dispaly }}` in template | `{{ item.amount_display }}` · `01a7fd3` |

---

## ✨ Implemented Features & Bonuses

### Core Features

- **Optional `reference_number`** · `eaff443`
  Conditionally renders `Reference No: <value>` beneath Applicant Name via `{%p if reference_number %}` — zero blank lines, no `"None"` when omitted.
- **Currency Support** · `816663e`
  Optional `currency` field (default `"BDT"`) — renders `BDT 1,500.00`, `USD 15.75`, etc. Fully backward-compatible.
- **Strict Input Validation** · `5120916`
  HTTP `422` for empty `items`, non-positive/non-finite amounts, invalid calendar dates (`2026-02-30`), future dates, blank names, or invalid currency codes.
- **Zero-Loss DB Migration + SQL Monthly Report** · `d52f528`
  - `db.init_db()` inspects `PRAGMA table_info(documents)`, adds `application_date TEXT` if missing, backfills from `substr(created_at, 1, 10)`.
  - `GET /reports/monthly?year=2026` aggregates in SQL via `GROUP BY substr(application_date, 1, 7)`.
- **Document Download** · `d52f528`
  `GET /documents/{id}/download` streams `.docx`, or `404` if the ID or file is missing.

### Bonus

- **PDF Export** · `d52f528`
  `POST /generate?include_pdf=true` → LibreOffice headless converts `.docx` → `.pdf`.
- **Legacy DB Repair Script** · `8e118c9`
  `scripts/repair_legacy_db.py` repairs swapped columns, `output/.docx` paths, and float drift in `legacy_documents.db`. Supports `--dry-run` and auto `.bak` backup.

---

## 🔌 API Reference

| Method | Endpoint | Description |
| :---: | --- | --- |
| `GET` | `/health` | Service health check → `{"status": "ok"}` |
| `POST` | `/generate?include_pdf=false` | Validate → render `.docx` (opt. `.pdf`) → persist to SQLite |
| `GET` | `/documents?name=...` | List records (newest first) or filter by applicant name (safe) |
| `GET` | `/documents/{id}/download` | Download `.docx` (`404` if ID or file missing) |
| `GET` | `/reports/monthly?year=2026` | SQL-aggregated monthly count + total amount |

---

## 🚀 Quick Start & Testing

```bash
# 1. Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run automated test suite (19 tests: 12 original + 7 new)
pytest -v

# 4. Start API server
uvicorn app.main:app --reload
# Swagger UI → http://127.0.0.1:8000/docs
```

---

## 🧪 Verify Legacy DB Migration & Monthly Report

```bash
# Seed the local DB with a legacy-format file
cp sample_data/legacy_documents.db documents.db

# Start the server
uvicorn app.main:app --reload
```

In another terminal:

```bash
# Generate a document (new fields)
curl -X POST http://127.0.0.1:8000/generate \
     -H "Content-Type: application/json" \
     -d @sample_data/request_new_fields.json

# Fetch the SQL-aggregated monthly report
curl "http://127.0.0.1:8000/reports/monthly?year=2026"
```

---

## 📝 Submission & AI Usage Statement

- **Documentation**
  - [`NOTES.md`](NOTES.md) → architecture, design notes, risks, limitations
  - [`CHANGES.md`](CHANGES.md) → full bug root-cause analysis & commit-level changelog
- **AI Tools Used:** Gemini — used for code analysis, debugging, implementation assistance, testing, and documentation. **All changes and outputs were reviewed and verified manually.**

---

<div align="center">

**Built for YASONTEC · Youth Advancement Sontek Society**

⭐ _If this helped, consider starring the repo._

</div>
