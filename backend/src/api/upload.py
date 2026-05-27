import os
import uuid

import aiofiles
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from src.utils.file_handler import read_tabular_file

router = APIRouter()

UPLOAD_DIR = "data"


@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    if not file.filename.endswith((".csv", ".xls", ".xlsx")):
        raise HTTPException(status_code=400, detail="Only CSV/Excel files are supported")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    session_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{session_id}_{file.filename}")

    async with aiofiles.open(file_path, "wb") as f:
        content = await file.read()
        await f.write(content)

    try:
        df = read_tabular_file(file_path, preserve_empty=True)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"File read failed: {str(e)}")

    stripped = df.astype(str).apply(lambda s: s.str.strip())
    missing_counts = (df.isnull() | (stripped == "")).sum().to_dict()

    preview = {
        "session_id": session_id,
        "filename": file.filename,
        "shape": df.shape,
        "columns": df.columns.tolist(),
        "dtypes": {col: str(df[col].dtype) for col in df.columns},
        "missing_counts": missing_counts,
        "preview_data": df.head(20).fillna("").to_dict(orient="records"),
    }

    return JSONResponse(content=preview)
