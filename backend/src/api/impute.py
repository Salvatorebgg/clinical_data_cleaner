import json
import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.core.imputer import MultipleImputer
from src.core.reporter import ReportGenerator
from src.utils.file_handler import read_tabular_file

router = APIRouter()


class ImputeConfig(BaseModel):
    session_id: str
    method: str = "mice"
    n_imputations: int = 5
    random_state: int = 42
    max_iter: int = 10


@router.post("/impute")
async def impute_data(config: ImputeConfig):
    cleaned_path = f"output/{config.session_id}_cleaned.csv"
    if not os.path.exists(cleaned_path):
        raise HTTPException(status_code=404, detail="Please complete data cleaning first")

    df = read_tabular_file(cleaned_path, preserve_empty=False)
    imputer = MultipleImputer()
    imputed_df, report = imputer.impute(df, config.model_dump())

    output_csv = f"output/{config.session_id}_cleaned_imputed.csv"
    output_xlsx = f"output/{config.session_id}_cleaned_imputed.xlsx"
    imputed_df.to_csv(output_csv, index=False, encoding="utf-8-sig")
    imputed_df.to_excel(output_xlsx, index=False)

    with open(f"output/{config.session_id}_impute_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, default=str, indent=2)

    clean_report_path = f"output/{config.session_id}_clean_report.json"
    clean_report = {}
    if os.path.exists(clean_report_path):
        with open(clean_report_path, "r", encoding="utf-8") as f:
            clean_report = json.load(f)

    report_pdf_path = f"output/{config.session_id}_report.pdf"
    try:
        ReportGenerator().generate_pdf(clean_report, report, report_pdf_path)
    except Exception:
        pass

    return {
        "report": report,
        "preview_data": imputed_df.head(20).to_dict(orient="records"),
    }
