import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.core.cleaner import DataCleaner
from src.core.imputer import MultipleImputer
from src.core.reporter import ReportGenerator
from src.utils.file_handler import read_tabular_file


ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = Path(__file__).resolve().parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def find_teaching_csv() -> Path:
    candidates = [p for p in ROOT.glob("*.csv") if "cleaned" not in p.name.lower()]
    if not candidates:
        raise FileNotFoundError("No raw teaching CSV found in project root.")
    return candidates[0]


def main():
    data_path = find_teaching_csv()
    print("=" * 72)
    print("Clinical data cleaning and imputation end-to-end QA")
    print("=" * 72)
    print(f"[1/5] Reading raw data: {data_path.name}")
    df = read_tabular_file(str(data_path), preserve_empty=True)
    print(f"      Raw shape: {df.shape}")

    print("[2/5] Cleaning data")
    cleaned_df, clean_report = DataCleaner().clean(df, {
        "missing_threshold": 0.5,
        "outlier_method": "IQR",
        "outlier_action": "to_nan",
        "normalize_columns": True,
        "trim_strings": True,
        "standardize_dates": True,
    })
    cleaned_path = OUTPUT_DIR / "test_cleaned.csv"
    cleaned_df.to_csv(cleaned_path, index=False, encoding="utf-8-sig")
    (OUTPUT_DIR / "test_clean_report.json").write_text(
        json.dumps(clean_report, ensure_ascii=False, default=str, indent=2),
        encoding="utf-8",
    )
    print(f"      Cleaned shape: {cleaned_df.shape}")
    print(f"      Dirty markers replaced: {clean_report['dirty_replacements']}")
    print(f"      Dropped columns: {clean_report['dropped_columns']}")
    print(f"      Duplicate subject IDs removed: {clean_report['duplicates_removed']}")

    print("[3/5] Imputing missing values")
    imputed_df, impute_report = MultipleImputer().impute(cleaned_df, {
        "method": "mice",
        "n_imputations": 5,
        "random_state": 42,
        "max_iter": 10,
    })
    imputed_csv = OUTPUT_DIR / "test_cleaned_imputed.csv"
    imputed_xlsx = OUTPUT_DIR / "test_cleaned_imputed.xlsx"
    imputed_df.to_csv(imputed_csv, index=False, encoding="utf-8-sig")
    imputed_df.to_excel(imputed_xlsx, index=False)
    (OUTPUT_DIR / "test_impute_report.json").write_text(
        json.dumps(impute_report, ensure_ascii=False, default=str, indent=2),
        encoding="utf-8",
    )
    print(f"      Missing before: {impute_report['total_missing_before']}")
    print(f"      Missing after: {impute_report['total_missing_after']}")

    print("[4/5] Generating PDF report")
    try:
        ReportGenerator().generate_pdf(
            clean_report,
            impute_report,
            str(OUTPUT_DIR / "test_report.pdf"),
        )
        print("      Report generated")
    except Exception as exc:
        print(f"      Report generation skipped: {exc}")

    print("[5/5] Validating analysis-ready output")
    validate_output(imputed_df)
    print(f"      CSV:  {imputed_csv}")
    print(f"      XLSX: {imputed_xlsx}")
    print("-" * 72)
    print("QA passed")


def validate_output(df: pd.DataFrame):
    assert df.isnull().sum().sum() == 0, "Final dataset still has missing values."
    assert df.columns.is_unique, "Final dataset has duplicate column names."
    assert all(re.fullmatch(r"[a-z][a-z0-9_]*", c) for c in df.columns), "Column names are not snake_case."

    dirty_markers = {
        ">999", "<5", "error", "未测", "未知", "N/A", "null", "#",
        "--", "??", "not date", "lost", "maybe",
    }
    for col in df.columns:
        values = df[col].astype(str).str.strip()
        for marker in dirty_markers:
            assert not values.eq(marker).any(), f"Dirty marker {marker!r} remains in column {col!r}."

    for col in [c for c in df.columns if c.endswith("_date")]:
        values = df[col].astype(str)
        assert values.str.match(r"^\d{4}-\d{2}-\d{2}$").all(), f"Bad date format in {col}."

    numeric_expected = (DataCleaner.NUMERIC_COLUMNS | DataCleaner.CATEGORICAL_NUMERIC_COLUMNS) & set(df.columns)
    for col in numeric_expected:
        converted = pd.to_numeric(df[col], errors="coerce")
        assert converted.notna().all(), f"Non-numeric value remains in {col}."
        if col in DataCleaner.HARD_BOUNDS:
            low, high = DataCleaner.HARD_BOUNDS[col]
            assert ((converted >= low) & (converted <= high)).all(), f"Out-of-range value remains in {col}."

    for col in ["sex", "group", "diabetes", "hypertension", "outcome90", "death", "ae"]:
        if col in df.columns:
            assert set(pd.to_numeric(df[col]).unique()).issubset({0, 1}), f"{col} is not binary."
    if "smoke" in df.columns:
        assert set(pd.to_numeric(df["smoke"]).unique()).issubset({0, 1, 2}), "smoke is not 0/1/2."
    if "nyha" in df.columns:
        assert set(pd.to_numeric(df["nyha"]).unique()).issubset({1, 2, 3, 4}), "nyha is not 1-4."


if __name__ == "__main__":
    main()
