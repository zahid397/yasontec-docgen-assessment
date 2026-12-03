from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from app import db
from app.models import ApplicationRequest
from app.services import BASE_DIR, build_context, convert_to_pdf, render_document

app = FastAPI(title="Application Document Generator")

db.init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/generate")
def generate(
    request: ApplicationRequest,
    include_pdf: bool = Query(default=False, description="Also convert generated DOCX to PDF"),
):
    data = request.model_dump() if hasattr(request, "model_dump") else request.dict()
    context = build_context(data)
    file_path = render_document(context)
    doc_id = db.save_document(
        context["applicant_name"],
        str(file_path),
        context["total"],
        application_date=data["application_date"],
    )
    response = {
        "id": doc_id,
        "file_path": str(file_path),
        "total": context["total_display"],
        "currency": context["currency"],
    }
    if include_pdf:
        pdf_path = convert_to_pdf(file_path)
        response["pdf_path"] = str(pdf_path) if pdf_path else None
    return response


@app.get("/documents")
def documents(name: Optional[str] = None):
    if name:
        return db.search_documents(name)
    return db.list_documents()


@app.get("/documents/{doc_id}/download")
def download_document(doc_id: int):
    record = db.get_document(doc_id)
    if not record:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = Path(record["file_path"])
    if not file_path.is_absolute():
        candidate = BASE_DIR / file_path
        if candidate.exists():
            file_path = candidate

    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Document file not found on disk")

    return FileResponse(
        path=str(file_path),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=file_path.name,
    )


@app.get("/reports/monthly")
def monthly_report(year: int = Query(..., ge=1900, le=2100)):
    months = db.get_monthly_report(year)
    return {
        "year": year,
        "months": months,
    }
