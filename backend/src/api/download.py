from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import os
import zipfile
import json
from src.core.reporter import ReportGenerator

router = APIRouter()

@router.get("/download/{session_id}/{file_type}")
async def download(session_id: str, file_type: str):
    """file_type: csv / xlsx / report / all"""
    base = f"output/{session_id}"

    if file_type == "csv":
        path = f"{base}_cleaned_imputed.csv"
    elif file_type == "xlsx":
        path = f"{base}_cleaned_imputed.xlsx"
    elif file_type == "report":
        path = f"{base}_report.pdf"
        if not os.path.exists(path):
            # 重新生成报告
            clean_report = {}
            impute_report = {}
            cr_path = f"{base}_clean_report.json"
            ir_path = f"{base}_impute_report.json"
            if os.path.exists(cr_path):
                with open(cr_path, "r", encoding="utf-8") as f:
                    clean_report = json.load(f)
            if os.path.exists(ir_path):
                with open(ir_path, "r", encoding="utf-8") as f:
                    impute_report = json.load(f)
            ReportGenerator().generate_pdf(clean_report, impute_report, path)
    elif file_type == "all":
        path = f"{base}_bundle.zip"
        with zipfile.ZipFile(path, 'w') as zf:
            for ext in ['_cleaned_imputed.csv', '_cleaned_imputed.xlsx', '_report.pdf']:
                fp = f"{base}{ext}"
                if os.path.exists(fp):
                    zf.write(fp, os.path.basename(fp))
    else:
        raise HTTPException(status_code=400, detail="Invalid file type")

    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(path, filename=os.path.basename(path))
