import hashlib
import re
import unicodedata
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .translator import ColumnTranslator


class DataCleaner:
    """Deterministic clinical-data cleaning before model-based imputation."""

    DIRTY_MARKERS = {
        "", " ", "na", "n/a", "nan", "none", "null", "missing",
        "unknown", "unk", "unknwon", "unknownn", "not available", "not measured", "not date",
        "not done", "not applicable", "not asked", "error", "lost", "maybe",
        "noo", "yess", "denied",
        "--", "-", ".", "#", "*", "?", "??", "???",
        ">999", ">9999", "<5", "<1", "999", "-999",
        "\u672a\u77e5", "\u672a\u6d4b", "\u672a\u8bb0\u5f55",
        "\u672a\u968f\u8bbf", "\u4e0d\u8be6", "\u65e0\u8bb0\u5f55",
        "\u7f3a\u5931", "\u65e0\u6cd5\u5224\u65ad",
        "\u62d2\u7b54", "\u5426\u8ba4",
    }

    NUMERIC_COLUMNS = {
        "age", "height", "weight", "bmi",
        "sbp_base", "dbp_base", "sbp_3m", "dbp_3m",
        "hr", "temp", "spo2", "hb", "wbc", "plt", "alt", "ast",
        "cr", "egfr", "glucose", "hba1c", "tc", "ldl_c", "crp",
        "bnp_nt_probnp", "event_time_day",
    }

    DATE_COLUMNS = {
        "birth_date", "admit_date", "discharge_date", "followup_date",
        "readmission_date", "death_date",
    }

    CATEGORICAL_NUMERIC_COLUMNS = {
        "sex", "gender_code", "group", "treatment_group", "smoke",
        "smoking_status", "alcohol_use", "diabetes", "hypertension",
        "outcome90", "death", "ae", "nyha",
    }

    HARD_BOUNDS = {
        "age": (0, 120),
        "height": (1.0, 2.5),
        "weight": (20, 300),
        "bmi": (10, 80),
        "sbp_base": (50, 300),
        "dbp_base": (30, 200),
        "sbp_3m": (50, 300),
        "dbp_3m": (50, 300),
        "hr": (20, 250),
        "temp": (30, 45),
        "spo2": (50, 100),
        "hb": (20, 250),
        "wbc": (0.1, 100),
        "plt": (10, 1000),
        "alt": (0, 1000),
        "ast": (0, 1000),
        "cr": (10, 1500),
        "egfr": (0, 200),
        "glucose": (1.0, 60),
        "hba1c": (3.0, 20),
        "tc": (1.0, 30),
        "ldl_c": (0.1, 20),
        "crp": (0, 500),
        "bnp_nt_probnp": (0, 50000),
        "event_time_day": (0, 9999),
    }

    NUMERIC_RE = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
    UNIT_RE = re.compile(
        r"(cm|kg|mg/dl|mmol/l|umol/l|μmol/l|u/l|g/l|mmhg|/min|%|pg/ml|ng/l|ml|dl|l)",
        re.IGNORECASE,
    )

    ID_NAME_RE = re.compile(r"(^|_)(id|no|number)$|(^|_)(patient|record|visit|randomization).*(_id|_no|_number)?$")
    DATE_NAME_RE = re.compile(r"(^|_)(date|dt|time)$|(^|_).*(date|dt|time)$")
    BINARY_NAME_RE = re.compile(
        r"^(comorb_|med_|proc_)|(^|_)(death|readmission|complication|infection|bleeding|aki|mace|pregnancy)(_.*)?$"
    )
    NUMERIC_NAME_RE = re.compile(
        r"(age|year|height|weight|bmi|waist|pack_year|dose|score|index|days|los|apache|sofa|"
        r"vas|eq5d|phq|gad|mmse|adl|nutrition|sbp|dbp|heart_rate|hr|resp_rate|temp|spo2|"
        r"glasgow|urine|oxygen_flow|wbc|rbc|hgb|hb|hct|plt|neut|lymph|mono|eos|baso|rdw|"
        r"mcv|mch|mchc|alt|ast|alp|ggt|albumin|tbil|dbil|bun|creatinine|egfr|sodium|"
        r"potassium|chloride|calcium|glucose|hba1c|uric_acid|ck|ldh|troponin|bnp|crp|pct|"
        r"il6|esr|d_dimer|pt|aptt|inr|fibrinogen|protein)"
    )

    ENGLISH_NUMBERS = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
        "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
        "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
        "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
        "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
        "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
        "eighty": 80, "ninety": 90, "hundred": 100,
    }

    MOJIBAKE_HINTS = ("鏈", "鐢", "濂", "骞", "瀵", "浣", "鍖", "绯", "鏃", "鎮")

    TOKEN_LABELS = {
        "\u5973": "female",
        "\u7537": "male",
        "\u5bf9\u7167": "control",
        "\u5e38\u89c4\u7ec4": "standard_care",
        "\u5e72\u9884": "intervention",
        "\u6cbb\u7597\u7ec4": "intervention",
        "\u662f": "yes",
        "\u6709": "yes",
        "\u5426": "no",
        "\u65e0": "no",
        "\u5426\u8ba4": "denied",
        "\u6c49\u65cf": "han",
        "\u56de\u65cf": "hui",
        "\u6ee1\u65cf": "manchu",
        "\u676d\u5dde\u4e2d\u5fc3": "hangzhou_center",
        "\u5357\u4eac": "nanjing",
        "\u9752\u5c9b": "qingdao",
        "\u82cf\u5dde": "suzhou",
        "\u5185\u79d1": "internal_medicine",
        "\u6025\u8bca\u7559\u89c2": "emergency_observation",
        "\u533b\u4fdd": "medical_insurance",
        "\u4e2a\u4f53": "self_employed",
        "\u672a\u5a5a": "single",
        "\u5df2\u5a5a": "married",
        "\u6076\u5fc3\u5455\u5410": "nausea_vomiting",
        "\u4e4f\u529b": "fatigue",
        "\u5934\u75db": "headache",
        "\u9752\u9709\u7d20": "penicillin",
        "\u7236\u4eb2\u51a0\u5fc3\u75c5": "father_chd",
        "\u590d\u67e5": "recheck",
        "\u64a4\u56de": "withdrawn",
        "\u5df2\u51fa\u9662": "discharged",
        "\u7591\u4f3c\u5f55\u5165\u9519\u8bef": "suspected_entry_error",
        "\u8f6c\u9662": "transferred",
        "\u5f85\u8865\u5f55": "pending_supplement",
        "\u7535\u8bdd\u968f\u8bbf\u672a\u63a5\u901a": "phone_followup_unreachable",
    }

    def __init__(self):
        self.translator = ColumnTranslator()
        self.column_mapping = {}
        self.categorical_codebooks = {}

    def clean(self, df: pd.DataFrame, config: dict) -> Tuple[pd.DataFrame, dict]:
        df = df.copy()
        self.categorical_codebooks = {}

        report = {
            "original_shape": df.shape,
            "steps": [],
            "column_mapping": {},
            "dropped_columns": [],
            "outliers_detected": {},
            "hard_boundary_violations": {},
            "missing_summary": {},
            "dirty_replacements": 0,
            "unit_extraction": {},
            "categorical_standardization": {},
            "categorical_codebooks": {},
            "text_standardization": {},
            "date_parsing_errors": [],
            "date_logic_errors": [],
            "duplicates_removed": 0,
            "bmi_consistency_flags": [],
        }

        df, repaired = self._repair_mojibake_dataframe(df)
        if repaired:
            report["steps"].append(f"Repaired likely mojibake text cells: {repaired}")

        if config.get("normalize_columns", True):
            df, mapping = self._normalize_columns(df)
            report["column_mapping"] = mapping
            report["steps"].append(f"Normalized column names: {len(mapping)}")

        if config.get("trim_strings", True):
            df = self._trim_strings(df)
            report["steps"].append("Trimmed whitespace and removed invisible characters")

        df, dirty_count = self._standardize_dirty_markers(df)
        report["dirty_replacements"] = dirty_count
        report["steps"].append(f"Standardized dirty markers to missing values: {dirty_count}")

        if config.get("standardize_dates", True):
            df, date_errors, logic_errors = self._parse_and_validate_dates(df)
            report["date_parsing_errors"] = date_errors
            report["date_logic_errors"] = logic_errors
            report["steps"].append(
                f"Parsed dates with {len(date_errors)} parsing errors and {len(logic_errors)} logic flags"
            )

        df, cat_log, codebooks = self._standardize_categoricals(df)
        report["categorical_standardization"] = cat_log
        report["categorical_codebooks"] = codebooks
        if cat_log:
            report["steps"].append(f"Encoded categorical columns with codebook labels: {len(cat_log)} columns")

        df, unit_log = self._extract_numeric_and_strip_units(df)
        report["unit_extraction"] = unit_log
        if unit_log:
            report["steps"].append(f"Extracted numeric values and stripped units: {len(unit_log)} columns")

        df, bmi_flags = self._repair_bmi_from_height_weight(df)
        report["bmi_consistency_flags"] = bmi_flags
        if bmi_flags:
            report["steps"].append(f"Repaired BMI from height/weight: {len(bmi_flags)} rows")

        threshold = float(config.get("missing_threshold", 0.5))
        df, dropped = self._drop_high_missing(df, threshold)
        report["dropped_columns"] = dropped
        report["steps"].append(f"Dropped columns with missing ratio > {threshold:.0%}: {len(dropped)}")

        method = config.get("outlier_method", "IQR")
        action = config.get("outlier_action", "to_nan")
        df, outlier_stats, hard_stats = self._handle_outliers(df, method, action)
        report["outliers_detected"] = outlier_stats
        report["hard_boundary_violations"] = hard_stats
        report["steps"].append(
            f"Handled physiologic and {method} outliers: "
            f"{sum(hard_stats.values()) + sum(outlier_stats.values())}"
        )

        df, dup_count = self._remove_duplicates(df)
        report["duplicates_removed"] = dup_count
        if dup_count:
            report["steps"].append(f"Removed duplicate records: {dup_count}")

        df = df.reset_index(drop=True)
        report["missing_summary"] = df.isnull().sum().to_dict()
        report["cleaned_shape"] = df.shape
        return df, report

    def _repair_mojibake_dataframe(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
        repaired = 0
        for col in df.columns:
            if not (df[col].dtype == object or str(df[col].dtype).startswith("string")):
                continue

            def fix(value):
                nonlocal repaired
                if pd.isna(value):
                    return value
                fixed = self._repair_mojibake_value(str(value))
                if fixed != value:
                    repaired += 1
                return fixed

            df[col] = df[col].map(fix)
        return df, repaired

    def _repair_mojibake_value(self, value: str) -> str:
        if not any(hint in value for hint in self.MOJIBAKE_HINTS):
            return value
        best = value
        best_score = self._text_quality_score(value)
        for enc in ("gb18030", "cp936", "latin1", "cp1252"):
            try:
                candidate = value.encode(enc, errors="strict").decode("utf-8", errors="strict")
            except Exception:
                continue
            score = self._text_quality_score(candidate)
            if score > best_score + 2:
                best, best_score = candidate, score
        return best

    @staticmethod
    def _text_quality_score(value: str) -> int:
        common = "\u672a\u77e5\u672a\u6d4b\u60a3\u8005\u533b\u751f\u4f4f\u9662\u611f\u67d3\u7535\u8bdd\u6570\u636e\u51fa\u9662\u65e5\u671f\u5357\u4eac\u9752\u5c9b\u4e2d\u5fc3\u5bf9\u7167\u5e72\u9884\u7537\u5973"
        mojibake_penalty = sum(value.count(ch) for ch in "鏈鐢濂骞瀵浣鍖绯鏃鎮")
        return sum(value.count(ch) for ch in common) - (2 * mojibake_penalty)

    def _normalize_columns(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, str]]:
        mapping = {}
        new_cols = []
        seen = {}
        for col in df.columns:
            new_name = self.translator.translate(col)
            if new_name in seen:
                seen[new_name] += 1
                new_name = f"{new_name}_{seen[new_name]}"
            else:
                seen[new_name] = 0
            mapping[str(col)] = new_name
            new_cols.append(new_name)
        df.columns = new_cols
        self.column_mapping = mapping
        return df, mapping

    def _trim_strings(self, df: pd.DataFrame) -> pd.DataFrame:
        for col in df.select_dtypes(include=["object", "string"]).columns:
            df[col] = df[col].map(self._clean_cell_text)
        return df

    @staticmethod
    def _clean_cell_text(value):
        if pd.isna(value):
            return np.nan
        text = unicodedata.normalize("NFKC", str(value))
        text = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", text).strip()
        return text if text else np.nan

    @staticmethod
    def _normalize_text_token(value: str) -> str:
        text = unicodedata.normalize("NFKC", str(value))
        text = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", text).strip()
        return text

    def _standardize_dirty_markers(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
        count = 0
        markers = {m.lower() for m in self.DIRTY_MARKERS}
        for col in df.columns:
            original_missing = df[col].isna()
            as_text = df[col].astype(str).map(self._normalize_text_token)
            mask = original_missing | as_text.str.lower().isin(markers)
            count += int((mask & ~original_missing).sum())
            df.loc[mask, col] = np.nan
        return df, count

    @classmethod
    def is_date_column(cls, col: str) -> bool:
        base = cls.base_column_name(col)
        return bool(cls.DATE_NAME_RE.search(base)) or base in cls.DATE_COLUMNS

    @staticmethod
    def base_column_name(col: str) -> str:
        return col.split("__", 1)[0]

    @classmethod
    def is_encoded_categorical_column(cls, col: str) -> bool:
        return "__" in col and bool(re.search(r"__\d+_", col))

    @classmethod
    def categorical_bounds_from_name(cls, col: str) -> Optional[Tuple[int, int]]:
        if not cls.is_encoded_categorical_column(col):
            return None
        codes = [int(x) for x in re.findall(r"__(\d+)_", col)]
        return (min(codes), max(codes)) if codes else None

    @classmethod
    def is_identifier_column(cls, col: str) -> bool:
        base = cls.base_column_name(col)
        return bool(cls.ID_NAME_RE.search(base)) or base in {"patient_id", "record_id", "visit_id", "subj_id"}

    @classmethod
    def is_likely_numeric_column(cls, col: str, series: Optional[pd.Series] = None) -> bool:
        base = cls.base_column_name(col)
        if cls.is_date_column(base) or cls.is_identifier_column(base) or cls.is_encoded_categorical_column(base):
            return False
        if base in cls.NUMERIC_COLUMNS or cls.bounds_for_column(base) is not None:
            return True
        if bool(cls.NUMERIC_NAME_RE.search(base)):
            return True
        if series is not None:
            non_missing = series.dropna()
            if len(non_missing) == 0:
                return False
            converted = pd.to_numeric(non_missing.astype(str).str.replace(",", "", regex=False), errors="coerce")
            ratio = converted.notna().sum() / len(non_missing)
            return ratio >= 0.85 and non_missing.nunique() > 12
        return False

    @classmethod
    def bounds_for_column(cls, col: str) -> Optional[Tuple[float, float]]:
        base = cls.base_column_name(col)
        if base in cls.HARD_BOUNDS:
            return cls.HARD_BOUNDS[base]
        if base.endswith("_cm") and "height" in base:
            return (50, 250)
        if base.endswith("_kg") and "weight" in base:
            return (20, 300)
        if "waist" in base:
            return (40, 250)
        if base.startswith("sbp") or "sbp_" in base:
            return (50, 300)
        if base.startswith("dbp") or "dbp_" in base:
            return (30, 200)
        if "heart_rate" in base or base.startswith("hr"):
            return (20, 250)
        if "resp_rate" in base:
            return (5, 80)
        if "temp" in base:
            return (30, 45)
        if "spo2" in base:
            return (50, 100)
        if "pain_score" in base or base == "vas_pain":
            return (0, 10)
        if "glasgow" in base:
            return (3, 15)
        if "urine_ml" in base:
            return (0, 10000)
        if "oxygen_flow" in base:
            return (0, 80)
        if base.startswith("wbc"):
            return (0.1, 100)
        if base.startswith("rbc"):
            return (0.5, 10)
        if base.startswith(("hgb", "hb")):
            return (20, 250)
        if base.startswith("hct"):
            return (5, 80)
        if base.startswith("plt"):
            return (10, 1000)
        if any(base.startswith(x) for x in ("neut_pct", "lymph_pct", "mono_pct", "eos_pct", "baso_pct")):
            return (0, 100)
        if base.startswith(("alt", "ast", "alp", "ggt")):
            return (0, 5000)
        if base.startswith("albumin"):
            return (5, 80)
        if base.startswith(("tbil", "dbil")):
            return (0, 1000)
        if base.startswith("bun"):
            return (0, 100)
        if base.startswith(("creatinine", "cr_")):
            return (10, 2000)
        if base.startswith("egfr"):
            return (0, 200)
        if base.startswith("sodium"):
            return (80, 180)
        if base.startswith("potassium"):
            return (1, 10)
        if base.startswith("chloride"):
            return (50, 150)
        if base.startswith("calcium"):
            return (0.5, 5)
        if base.startswith("glucose"):
            return (1, 60)
        if base.startswith("hba1c"):
            return (3, 20)
        if base.startswith("uric_acid"):
            return (50, 1500)
        if base.startswith(("bnp", "ck", "ldh", "troponin", "crp", "pct", "il6", "esr", "d_dimer")):
            return (0, 100000)
        if base in {"pt", "aptt", "inr", "fibrinogen"}:
            return (0, 1000)
        if base.startswith("dose_"):
            return (0, 100000)
        if base in {"apache2"}:
            return (0, 71)
        if base == "sofa":
            return (0, 24)
        if base == "charlson_index":
            return (0, 40)
        if base == "eq5d":
            return (-1, 1)
        if base == "phq9":
            return (0, 27)
        if base == "gad7":
            return (0, 21)
        if base == "mmse":
            return (0, 30)
        if base == "adl":
            return (0, 100)
        if base == "nutrition_risk":
            return (0, 10)
        if "los_days" in base or base.endswith("_days"):
            return (0, 3650)
        if "education_years" in base:
            return (0, 40)
        if "pack_years" in base:
            return (0, 200)
        return None

    def _parse_and_validate_dates(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List, List]:
        date_cols = [c for c in df.columns if self.is_date_column(c)]
        parsing_errors = []
        logic_errors = []

        for col in date_cols:
            parsed = []
            for idx, value in df[col].items():
                ts = self._smart_parse_date(value)
                if ts is None and not pd.isna(value):
                    parsing_errors.append({"row": int(idx), "column": col, "value": str(value)})
                parsed.append(pd.NaT if ts is None else ts)
            df[col] = pd.to_datetime(parsed, errors="coerce")

        for idx, row in df.iterrows():
            admit = self._get_timestamp(row, "admit_date")
            discharge = self._get_timestamp(row, "discharge_date")
            if admit is not None and discharge is not None and discharge < admit:
                logic_errors.append({"row": int(idx), "description": "discharge before admission"})
                df.at[idx, "discharge_date"] = pd.NaT
                discharge = None

            for col in [c for c in date_cols if c.startswith("followup")]:
                followup = self._get_timestamp(row, col)
                if discharge is not None and followup is not None and followup < discharge:
                    logic_errors.append({"row": int(idx), "description": f"{col} before discharge"})
                    df.at[idx, col] = pd.NaT

            death_date = self._get_timestamp(row, "death_date")
            if admit is not None and death_date is not None and death_date < admit:
                logic_errors.append({"row": int(idx), "description": "death before admission"})
                df.at[idx, "death_date"] = pd.NaT

            birth = self._get_timestamp(row, "birth_date")
            age = row.get("age")
            if birth is not None and pd.notna(age):
                ref_date = admit or discharge
                if ref_date is not None:
                    try:
                        inferred_age = (ref_date - birth).days / 365.25
                        if birth > ref_date or abs(float(age) - inferred_age) > 5:
                            logic_errors.append({"row": int(idx), "description": "birth date inconsistent with age"})
                            df.at[idx, "birth_date"] = pd.NaT
                    except Exception:
                        pass

        return df, parsing_errors, logic_errors

    @staticmethod
    def _get_timestamp(row: pd.Series, col: str):
        if col not in row or pd.isna(row[col]):
            return None
        try:
            return pd.to_datetime(row[col])
        except Exception:
            return None

    def _smart_parse_date(self, value):
        if pd.isna(value):
            return None
        text = self._normalize_text_token(value)
        if text.lower() in {m.lower() for m in self.DIRTY_MARKERS}:
            return None
        normalized = (
            text.replace("\u5e74", "-")
            .replace("\u6708", "-")
            .replace("\u65e5", "")
            .replace(".", "-")
            .strip()
        )
        normalized = re.sub(r"\s+", "", normalized)

        if re.fullmatch(r"\d{8}", normalized):
            return self._make_timestamp(int(normalized[:4]), int(normalized[4:6]), int(normalized[6:8]))

        match = re.fullmatch(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[tT ].*)?", normalized)
        if match:
            y, m, d = map(int, match.groups())
            return self._make_timestamp(y, m, d)

        match = re.fullmatch(r"(\d{1,2})([-/])(\d{1,2})\2(\d{2,4})(?:[tT ].*)?", normalized)
        if match:
            first, sep, second, year = match.groups()
            a, b, y = int(first), int(second), int(year)
            if y < 100:
                y += 2000
            if a > 12 and b <= 12:
                d, m = a, b
            elif b > 12 and a <= 12:
                m, d = a, b
            elif sep == "/":
                m, d = a, b
            else:
                d, m = a, b
            return self._make_timestamp(y, m, d)

        try:
            return pd.to_datetime(normalized, errors="raise")
        except Exception:
            return None

    @staticmethod
    def _make_timestamp(year: int, month: int, day: int):
        try:
            return pd.Timestamp(year=year, month=month, day=day)
        except ValueError:
            return None

    def _standardize_categoricals(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict, Dict]:
        log = {}
        codebooks = {}
        rename_map = {}

        for col in list(df.columns):
            if self.is_date_column(col) or self.is_identifier_column(col):
                continue
            mapper = self._semantic_mapper_for_column(col)
            codebook = None
            if mapper is not None:
                df[col], codebook, info = self._map_with_semantic_mapper(df[col], mapper)
            elif self._looks_binary(col, df[col]):
                df[col], codebook, info = self._map_with_semantic_mapper(df[col], self._map_binary)
            elif self._looks_nominal_categorical(col, df[col]):
                df[col], codebook, info = self._encode_nominal_series(df[col], col)
            else:
                continue

            if not codebook:
                continue
            new_col = self._column_name_with_codebook(col, codebook)
            rename_map[col] = new_col
            codebooks[new_col] = {str(k): v for k, v in codebook.items()}
            log[new_col] = info

        if rename_map:
            df = df.rename(columns=rename_map)
            self.categorical_codebooks.update(codebooks)
        return df, log, codebooks

    def _semantic_mapper_for_column(self, col: str) -> Optional[Callable]:
        base = self.base_column_name(col)
        if base in {"sex", "gender", "gender_code"}:
            return self._map_sex
        if base in {"group", "treatment_group"}:
            return self._map_group
        if base in {"smoke", "smoking_status"}:
            return self._map_smoke
        if base == "alcohol_use":
            return self._map_alcohol
        if base == "nyha":
            return self._map_nyha
        if self.BINARY_NAME_RE.search(base) or base in {"diabetes", "hypertension", "outcome90", "ae"}:
            return self._map_binary
        return None

    def _map_with_semantic_mapper(self, series: pd.Series, mapper: Callable) -> Tuple[pd.Series, Dict[int, str], Dict]:
        values = []
        labels = {}
        changed = 0
        invalid = 0
        for value in series:
            mapped = mapper(value)
            if mapped is None:
                values.append(np.nan)
                if not pd.isna(value):
                    invalid += 1
                continue
            code, label = mapped
            values.append(code)
            labels[int(code)] = label
            if not (pd.isna(value) and pd.isna(code)) and str(value) != str(code):
                changed += 1
        return (
            pd.to_numeric(pd.Series(values, index=series.index), errors="coerce"),
            dict(sorted(labels.items())),
            {"changed": int(changed), "invalid_to_missing": int(invalid), "codebook": dict(sorted(labels.items()))},
        )

    def _encode_nominal_series(self, series: pd.Series, col: str) -> Tuple[pd.Series, Dict[int, str], Dict]:
        tokens = [self._category_token(v) for v in series]
        tokens = [None if (t is not None and self._is_spurious_nominal_token(t)) else t for t in tokens]
        clean_tokens = [t for t in tokens if t is not None]
        labels = sorted({self._label_for_token(t) for t in clean_tokens})
        codebook = {i: label for i, label in enumerate(labels)}
        reverse = {label: code for code, label in codebook.items()}
        encoded = [np.nan if t is None else reverse[self._label_for_token(t)] for t in tokens]
        return (
            pd.to_numeric(pd.Series(encoded, index=series.index), errors="coerce"),
            codebook,
            {"changed": int(pd.Series(encoded).notna().sum()), "invalid_to_missing": int(series.notna().sum() - len(clean_tokens)), "codebook": codebook},
        )

    def _looks_binary(self, col: str, series: pd.Series) -> bool:
        if self.is_likely_numeric_column(col, series):
            return False
        tokens = [self._category_token(v) for v in series.dropna()]
        tokens = [t for t in tokens if t is not None]
        if not tokens:
            return False
        mapped = [self._map_binary(t) for t in tokens]
        valid = sum(m is not None for m in mapped)
        return valid / len(tokens) >= 0.8 and len({m[0] for m in mapped if m is not None}) <= 2

    def _looks_nominal_categorical(self, col: str, series: pd.Series) -> bool:
        if self.is_likely_numeric_column(col, series):
            return False
        base = self.base_column_name(col)
        if base.endswith("_free_text") and series.dropna().nunique() > 20:
            return False
        tokens = [self._category_token(v) for v in series.dropna()]
        tokens = [t for t in tokens if t is not None]
        if not tokens:
            return False
        nunique = len(set(tokens))
        ratio = nunique / len(tokens)
        return nunique <= 30 and ratio <= 0.05

    def _is_spurious_nominal_token(self, token: str) -> bool:
        label = self._label_for_token(token)
        return bool(re.fullmatch(r"\d+", token) or re.fullmatch(r"\d+", label) or label in {"denied", "noo", "yess", "unknwon"})

    def _map_sex(self, value):
        token = self._category_token(value)
        if token is None:
            return None
        mapping = {
            "0": (0, "female"), "2": (0, "female"), "f": (0, "female"),
            "female": (0, "female"), "\u5973": (0, "female"), "\u5973/0": (0, "female"),
            "1": (1, "male"), "m": (1, "male"),
            "male": (1, "male"), "\u7537": (1, "male"), "\u7537/1": (1, "male"),
        }
        return mapping.get(token)

    def _map_group(self, value):
        token = self._category_token(value)
        if token is None:
            return None
        mapping = {
            "0": (0, "control"), "a": (0, "control"), "a\u7ec4": (0, "control"),
            "control": (0, "control"), "placebo": (0, "control"), "standard care": (0, "control"),
            "\u5bf9\u7167": (0, "control"), "\u5e38\u89c4\u7ec4": (0, "control"),
            "1": (1, "intervention"), "b": (1, "intervention"), "b\u7ec4": (1, "intervention"),
            "intervention": (1, "intervention"), "\u5e72\u9884": (1, "intervention"),
            "\u6cbb\u7597\u7ec4": (1, "intervention"),
        }
        return mapping.get(token)

    def _map_smoke(self, value):
        token = self._category_token(value)
        if token is None:
            return None
        mapping = {
            "0": (0, "never"), "n": (0, "never"), "no": (0, "never"),
            "\u5426": (0, "never"), "never": (0, "never"),
            "former": (1, "former"), "smoked before": (1, "former"), "\u5076\u5c14": (1, "former"),
            "1": (2, "current"), "2": (2, "current"), "y": (2, "current"),
            "yes": (2, "current"), "\u662f": (2, "current"), "current": (2, "current"),
        }
        return mapping.get(token)

    def _map_alcohol(self, value):
        token = self._category_token(value)
        if token is None:
            return None
        mapping = {
            "0": (0, "never"), "n": (0, "never"), "no": (0, "never"),
            "\u5426": (0, "never"), "never": (0, "never"),
            "1": (1, "occasional"), "y": (1, "occasional"), "yes": (1, "occasional"),
            "\u662f": (1, "occasional"), "occasional": (1, "occasional"),
            "regular": (2, "regular"), "heavy": (3, "heavy"),
        }
        return mapping.get(token)

    def _map_binary(self, value):
        token = self._category_token(value)
        if token is None:
            return None
        mapping = {
            "0": (0, "no"), "n": (0, "no"), "no": (0, "no"),
            "\u5426": (0, "no"), "\u65e0": (0, "no"), "none": (0, "no"),
            "alive": (0, "no"),
            "1": (1, "yes"), "y": (1, "yes"), "yes": (1, "yes"),
            "\u662f": (1, "yes"), "\u6709": (1, "yes"), "mild": (1, "yes"),
            "severe": (1, "yes"), "possible": (1, "yes"), "dead": (1, "yes"),
            "\u6b7b\u4ea1": (1, "yes"),
        }
        return mapping.get(token)

    def _map_nyha(self, value):
        token = self._category_token(value)
        if token is None:
            return None
        mapping = {
            "i": (1, "class_i"), "\u2160": (1, "class_i"), "1": (1, "class_i"), "1\u7ea7": (1, "class_i"),
            "ii": (2, "class_ii"), "\u2161": (2, "class_ii"), "2": (2, "class_ii"), "2\u7ea7": (2, "class_ii"),
            "iii": (3, "class_iii"), "\u2162": (3, "class_iii"), "3": (3, "class_iii"), "3\u7ea7": (3, "class_iii"),
            "iv": (4, "class_iv"), "\u2163": (4, "class_iv"), "4": (4, "class_iv"), "4\u7ea7": (4, "class_iv"),
            "iii-iv": (4, "class_iv"),
        }
        return mapping.get(token)

    def _category_token(self, value) -> Optional[str]:
        if pd.isna(value):
            return None
        token = self._normalize_text_token(value)
        if token.lower() in {m.lower() for m in self.DIRTY_MARKERS}:
            return None
        return token.lower()

    def _label_for_token(self, token: str) -> str:
        if token in self.TOKEN_LABELS:
            return self.TOKEN_LABELS[token]
        if token.lower() in self.TOKEN_LABELS:
            return self.TOKEN_LABELS[token.lower()]
        return self._slugify_text(token)

    @staticmethod
    def _slugify_text(value: str) -> str:
        if re.fullmatch(r"[A-Za-z0-9_;+\-./? ]+", value):
            text = value.lower().replace("?", "")
        else:
            digest = hashlib.sha1(value.encode("utf-8", errors="ignore")).hexdigest()[:10]
            text = f"label_{digest}"
        text = re.sub(r"[^a-z0-9]+", "_", text)
        text = re.sub(r"_+", "_", text).strip("_")
        return (text or "unknown_label")[:32]

    @staticmethod
    def _column_name_with_codebook(col: str, codebook: Dict[int, str]) -> str:
        parts = [col]
        for code, label in sorted(codebook.items()):
            parts.append(f"{int(code)}_{label[:24]}")
        name = "__".join(parts)
        if len(name) <= 220:
            return name
        digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
        compact = "__".join(parts[:11])
        return f"{compact}__codebook_{digest}"

    def _extract_numeric_and_strip_units(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
        log = {}
        for col in [c for c in df.columns if self.is_likely_numeric_column(c, df[c])]:
            values = []
            units = {}
            changed = 0
            for value in df[col]:
                parsed, unit = self._parse_numeric_value(value)
                if unit:
                    units[unit] = units.get(unit, 0) + 1
                if not (pd.isna(value) and pd.isna(parsed)) and str(value) != str(parsed):
                    changed += 1
                values.append(parsed)

            numeric = pd.to_numeric(pd.Series(values, index=df.index), errors="coerce")
            base = self.base_column_name(col)
            if base == "height":
                valid = numeric.dropna()
                if len(valid) and valid.median() > 3:
                    numeric = numeric / 100.0
                    units["cm_converted_to_m"] = len(valid)
            elif "spo2" in base:
                valid = numeric.dropna()
                if len(valid) and valid.max() <= 1:
                    numeric = numeric * 100.0
                    units["fraction_converted_to_percent"] = len(valid)
            df[col] = numeric.astype(float)
            if changed or units:
                log[col] = {"changed": int(changed), "units": units}
        return df, log

    def _parse_numeric_value(self, value) -> Tuple[float, Optional[str]]:
        if pd.isna(value):
            return np.nan, None
        text = self._normalize_text_token(value)
        lower = text.lower().replace(",", "")
        if lower in {m.lower() for m in self.DIRTY_MARKERS}:
            return np.nan, None
        if lower.startswith(">") or lower.startswith("<"):
            return np.nan, None

        unit_match = self.UNIT_RE.search(lower)
        unit = unit_match.group(1).lower() if unit_match else None

        if "*" in lower and "10" in lower:
            sci = re.search(r"([-+]?\d+(?:\.\d+)?)\s*\*\s*10\^?([-+]?\d+)", lower)
            if sci:
                return float(sci.group(1)) * (10 ** int(sci.group(2))), unit

        english_value = self._english_number_to_float(lower)
        if english_value is not None:
            return english_value, unit

        match = self.NUMERIC_RE.search(lower)
        if not match:
            return np.nan, unit
        try:
            return float(match.group(0)), unit
        except ValueError:
            return np.nan, unit

    def _english_number_to_float(self, value: str) -> Optional[float]:
        if value in self.ENGLISH_NUMBERS:
            return float(self.ENGLISH_NUMBERS[value])
        parts = re.split(r"[\s-]+", value)
        if not parts or any(part not in self.ENGLISH_NUMBERS for part in parts):
            return None
        total = sum(self.ENGLISH_NUMBERS[p] for p in parts)
        return float(total) if total else None

    def _repair_bmi_from_height_weight(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List]:
        flags = []
        height_col = "height" if "height" in df.columns else ("height_cm" if "height_cm" in df.columns else None)
        weight_col = "weight" if "weight" in df.columns else ("weight_kg" if "weight_kg" in df.columns else None)
        bmi_col = "bmi" if "bmi" in df.columns else None
        if not all([height_col, weight_col, bmi_col]):
            return df, flags
        for idx, row in df.iterrows():
            h, w, b = row.get(height_col), row.get(weight_col), row.get(bmi_col)
            if pd.isna(h) or pd.isna(w):
                continue
            h_m = float(h) / 100 if "cm" in height_col and float(h) > 3 else float(h)
            if not (1.0 <= h_m <= 2.5 and 20 <= float(w) <= 300):
                continue
            calculated = float(w) / (h_m ** 2)
            if pd.isna(b) or not (10 <= float(b) <= 80) or abs(float(b) - calculated) > 5:
                df.at[idx, bmi_col] = calculated
                flags.append({
                    "row": int(idx),
                    "height": round(float(h), 3),
                    "weight": round(float(w), 3),
                    "bmi_recorded": None if pd.isna(b) else round(float(b), 3),
                    "bmi_calculated": round(calculated, 3),
                })
        return df, flags

    def _drop_high_missing(self, df: pd.DataFrame, threshold: float) -> Tuple[pd.DataFrame, List]:
        if len(df) == 0:
            return df, []
        missing_ratio = df.isnull().sum() / len(df)
        to_drop = missing_ratio[missing_ratio > threshold].index.tolist()
        return df.drop(columns=to_drop), to_drop

    def _handle_outliers(self, df: pd.DataFrame, method: str, action: str) -> Tuple[pd.DataFrame, Dict, Dict]:
        outlier_stats = {}
        hard_stats = {}
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        rows_to_drop = set()

        for col in numeric_cols:
            if self.is_encoded_categorical_column(col):
                continue

            bounds = self.bounds_for_column(col)
            if bounds:
                low, high = bounds
                hard_mask = df[col].notna() & ((df[col] < low) | (df[col] > high))
                hard_count = int(hard_mask.sum())
                if hard_count:
                    hard_stats[col] = hard_count
                    if action == "drop_row":
                        rows_to_drop.update(df.index[hard_mask].tolist())
                    else:
                        df.loc[hard_mask, col] = np.nan

            valid = df[col].dropna()
            if len(valid) < 20:
                continue

            method_upper = str(method).upper()
            if method_upper == "IQR":
                q1 = valid.quantile(0.25)
                q3 = valid.quantile(0.75)
                iqr = q3 - q1
                if pd.isna(iqr) or iqr == 0:
                    continue
                lower = q1 - 1.5 * iqr
                upper = q3 + 1.5 * iqr
                mask = df[col].notna() & ((df[col] < lower) | (df[col] > upper))
            else:
                std = valid.std()
                if pd.isna(std) or std == 0:
                    continue
                z_scores = np.abs((df[col] - valid.mean()) / std)
                mask = df[col].notna() & (z_scores > 3)

            count = int(mask.sum())
            if count:
                outlier_stats[col] = count
                if action == "drop_row":
                    rows_to_drop.update(df.index[mask].tolist())
                else:
                    df.loc[mask, col] = np.nan

        if action == "drop_row" and rows_to_drop:
            df = df.drop(index=sorted(rows_to_drop))
        return df, outlier_stats, hard_stats

    @staticmethod
    def _remove_duplicates(df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
        if {"patient_id", "visit_id"}.issubset(df.columns):
            subset = ["patient_id", "visit_id"]
        elif "subj_id" in df.columns:
            subset = ["subj_id"]
        elif "patient_id" in df.columns:
            subset = ["patient_id"]
        else:
            before = len(df)
            return df.drop_duplicates(), before - len(df.drop_duplicates())
        before = len(df)
        df = df.drop_duplicates(subset=subset, keep="first")
        return df, before - len(df)
