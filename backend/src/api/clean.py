import glob
import json
import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.core.cleaner import DataCleaner
from src.utils.file_handler import read_tabular_file

router = APIRouter()


class CleanConfig(BaseModel):
    session_id: str
    missing_threshold: float = 0.5
    outlier_method: str = "IQR"
    outlier_action: str = "to_nan"
    normalize_columns: bool = True
    trim_strings: bool = True
    standardize_dates: bool = True


@router.post("/clean")
async def clean_data(config: CleanConfig):
    files = glob.glob(f"data/{config.session_id}_*")
    if not files:
        raise HTTPException(status_code=404, detail="Session not found")

    df = read_tabular_file(files[0], preserve_empty=True)

    cleaner = DataCleaner()
    cleaned_df, report = cleaner.clean(df, config.model_dump())

    os.makedirs("output", exist_ok=True)
    output_path = f"output/{config.session_id}_cleaned.csv"
    cleaned_df.to_csv(output_path, index=False, encoding="utf-8-sig")

    with open(f"output/{config.session_id}_clean_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, default=str, indent=2)

    return {
        "report": report,
        "preview_data": cleaned_df.head(20).fillna("").to_dict(orient="records"),
        "columns": cleaned_df.columns.tolist(),
    }
