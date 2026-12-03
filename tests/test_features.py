"""Additional automated tests for hidden bug fixes and Part 3 features."""

import json
import shutil
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
from docx import Document

from app import db
from app.main import app
from app.services import build_context, render_document
from scripts.repair_legacy_db import repair_database

BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = BASE_DIR / "sample_data"


def test_search_documents_handles_apostrophe_and_sql_injection(tmp_path):
    db_file = tmp_path / "test.db"
    db.init_db(db_file)
    db.save_document("Sean O'Brien", "output/Sean_O_Brien.docx", 1500.0, "2026-12-02", db_path=db_file)
    db.save_document("Rahim Uddin", "output/Rahim_Uddin.docx", 1000.0, "2026-12-02", db_path=db_file)

    # Apostrophe in name must not crash
    matches = db.search_documents("O'Brien", db_path=db_file)
    assert len(matches) == 1
    assert matches[0]["applicant_name"] == "Sean O'Brien"

    # SQL injection payload must not return all rows or drop table
    injected = db.search_documents("' OR '1'='1", db_path=db_file)
    assert injected == []
    assert len(db.list_documents(db_path=db_file)) == 2


def test_reference_number_present_and_absent_in_rendered_docx(tmp_path):
    # With reference_number
    data_with = json.loads((SAMPLE_DIR / "request_new_fields.json").read_text())
    ctx_with = build_context(data_with)
    out_with = render_document(ctx_with)
    doc_with = Document(str(out_with))
    paras_with = [p.text for p in doc_with.paragraphs]
    assert "Reference No: YASS-2026-0142" in paras_with
    assert paras_with.index("Reference No: YASS-2026-0142") == paras_with.index("Applicant Name: Nusrat Jahan") + 1
    out_with.unlink(missing_ok=True)

    # Without reference_number: no 'Reference No', no 'None', no blank line directly under Applicant Name
    data_without = json.loads((SAMPLE_DIR / "request_basic.json").read_text())
    ctx_without = build_context(data_without)
    out_without = render_document(ctx_without)
    doc_without = Document(str(out_without))
    paras_without = [p.text for p in doc_without.paragraphs]
    assert all("Reference No" not in p for p in paras_without)
    assert all("None" not in p for p in paras_without)
    assert paras_without[paras_without.index("Applicant Name: Rahim Uddin") + 1].startswith("Address:")
    out_without.unlink(missing_ok=True)


def test_currency_rendered_for_default_bdt_and_custom_usd():
    # Default BDT
    basic = json.loads((SAMPLE_DIR / "request_basic.json").read_text())
    out_bdt = render_document(build_context(basic))
    doc_bdt = Document(str(out_bdt))
    table_cells_bdt = [c.text for row in doc_bdt.tables[0].rows for c in row.cells]
    assert "BDT 1,500.00" in table_cells_bdt
    assert "BDT 2,500.50" in table_cells_bdt
    assert "BDT 4,300.50" in table_cells_bdt
    out_bdt.unlink(missing_ok=True)

    # Custom USD
    new_fields = json.loads((SAMPLE_DIR / "request_new_fields.json").read_text())
    out_usd = render_document(build_context(new_fields))
    doc_usd = Document(str(out_usd))
    table_cells_usd = [c.text for row in doc_usd.tables[0].rows for c in row.cells]
    assert "USD 15.00" in table_cells_usd
    assert "USD 25.75" in table_cells_usd
    assert "USD 40.75" in table_cells_usd
    out_usd.unlink(missing_ok=True)


def test_input_validation_rejects_invalid_requests():
    client = TestClient(app)

    # Sample invalid request (bad date 2026-02-30 and negative amount -500)
    invalid_payload = json.loads((SAMPLE_DIR / "request_invalid.json").read_text())
    resp = client.post("/generate", json=invalid_payload)
    assert resp.status_code == 422

    # Empty items
    resp_empty = client.post(
        "/generate",
        json={"applicant_name": "Test User", "application_date": "2026-12-01", "items": []},
    )
    assert resp_empty.status_code == 422

    # Future date
    resp_future = client.post(
        "/generate",
        json={
            "applicant_name": "Test User",
            "application_date": "2099-01-01",
            "items": [{"description": "Fee", "amount": 100}],
        },
    )
    assert resp_future.status_code == 422

    # Zero amount
    resp_zero = client.post(
        "/generate",
        json={
            "applicant_name": "Test User",
            "application_date": "2026-12-01",
            "items": [{"description": "Fee", "amount": 0}],
        },
    )
    assert resp_zero.status_code == 422


def test_legacy_db_migration_and_monthly_report_sql(tmp_path):
    legacy_copy = tmp_path / "legacy_copy.db"
    shutil.copy2(SAMPLE_DIR / "legacy_documents.db", legacy_copy)

    # Before migration: no application_date column
    conn = sqlite3.connect(legacy_copy)
    cols_before = {r[1] for r in conn.execute("PRAGMA table_info(documents)").fetchall()}
    conn.close()
    assert "application_date" not in cols_before

    # Run automatic migration
    db.init_db(legacy_copy)
    records = db.list_documents(legacy_copy)
    assert len(records) == 6
    assert all(r["application_date"] == r["created_at"][:10] for r in records)

    # Add one new document in Dec 2026
    db.save_document("Nusrat Jahan", "output/Nusrat_Jahan_test.docx", 40.75, "2026-12-02", db_path=legacy_copy)

    report = db.get_monthly_report(2026, db_path=legacy_copy)
    by_month = {row["month"]: row for row in report}
    assert by_month["2026-10"] == {"month": "2026-10", "document_count": 2, "total_amount": 5800.5}
    assert by_month["2026-11"] == {"month": "2026-11", "document_count": 3, "total_amount": 5100.3}
    assert by_month["2026-12"] == {"month": "2026-12", "document_count": 2, "total_amount": 3240.75}

    # Empty year returns empty list
    assert db.get_monthly_report(2020, db_path=legacy_copy) == []


def test_download_endpoint_returns_file_and_404(tmp_path):
    original_db = db.DB_PATH
    test_db = tmp_path / "download_test.db"
    db.DB_PATH = test_db
    db.init_db()
    client = TestClient(app)
    try:
        # Missing ID -> 404
        assert client.get("/documents/99999/download").status_code == 404

        # Generate a real document and download it
        payload = json.loads((SAMPLE_DIR / "request_new_fields.json").read_text())
        gen = client.post("/generate", json=payload)
        assert gen.status_code == 200
        doc_id = gen.json()["id"]
        gen_path = Path(gen.json()["file_path"])

        dl = client.get(f"/documents/{doc_id}/download")
        assert dl.status_code == 200
        assert "application/vnd.openxmlformats-officedocument.wordprocessingml.document" in dl.headers["content-type"]
        assert len(dl.content) > 1000

        # Remove file on disk -> 404
        gen_path.unlink(missing_ok=True)
        assert client.get(f"/documents/{doc_id}/download").status_code == 404
    finally:
        db.DB_PATH = original_db


def test_repair_legacy_db_script_is_idempotent(tmp_path):
    legacy_copy = tmp_path / "repair_test.db"
    shutil.copy2(SAMPLE_DIR / "legacy_documents.db", legacy_copy)

    first_run = repair_database(legacy_copy, dry_run=False)
    assert first_run["swapped_fixed"] == 6
    assert first_run["empty_filename_fixed"] == 1
    assert first_run["amount_rounded"] == 1

    # Second run must be a no-op (idempotent)
    second_run = repair_database(legacy_copy, dry_run=False)
    assert second_run == {"swapped_fixed": 0, "empty_filename_fixed": 0, "amount_rounded": 0}
