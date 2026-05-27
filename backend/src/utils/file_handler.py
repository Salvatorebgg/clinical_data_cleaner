import os
import glob
from typing import Optional

import chardet
import pandas as pd

def find_session_file(session_id: str, directory: str = "data") -> str:
    files = glob.glob(os.path.join(directory, f"{session_id}_*"))
    if not files:
        return None
    return files[0]

def cleanup_session_files(session_id: str):
    for directory in ["data", "output"]:
        files = glob.glob(os.path.join(directory, f"{session_id}_*"))
        for f in files:
            try:
                os.remove(f)
            except Exception:
                pass


def detect_encoding(path: str) -> str:
    with open(path, "rb") as f:
        raw = f.read(200000)
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    detected = chardet.detect(raw)
    return detected.get("encoding") or "utf-8-sig"


def read_tabular_file(path: str, preserve_empty: bool = True) -> pd.DataFrame:
    """Read CSV/Excel clinical data without letting pandas silently distort codes."""
    lower = path.lower()
    na_values = [] if preserve_empty else [""]
    keep_default_na = False if preserve_empty else True

    if lower.endswith((".xls", ".xlsx")):
        return pd.read_excel(path, dtype=object, keep_default_na=keep_default_na, na_values=na_values)

    encodings = []
    detected = detect_encoding(path)
    for enc in [detected, "utf-8-sig", "utf-8", "gb18030", "cp936", "latin1"]:
        if enc and enc not in encodings:
            encodings.append(enc)

    last_error: Optional[Exception] = None
    for encoding in encodings:
        try:
            return pd.read_csv(
                path,
                encoding=encoding,
                sep=None,
                engine="python",
                dtype=object,
                keep_default_na=keep_default_na,
                na_values=na_values,
            )
        except Exception as exc:
            last_error = exc
    raise last_error or ValueError(f"Unable to read file: {path}")
