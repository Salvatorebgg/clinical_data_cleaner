import warnings
from typing import Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.ensemble import RandomForestRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import IterativeImputer, KNNImputer
from sklearn.preprocessing import StandardScaler

from .cleaner import DataCleaner


class MultipleImputer:
    """Impute cleaned clinical data and return a zero-missing analysis table."""

    def impute(self, df: pd.DataFrame, config: dict) -> Tuple[pd.DataFrame, Dict]:
        method = config.get("method", "mice")
        n_imp = max(1, int(config.get("n_imputations", 5)))
        seed = int(config.get("random_state", 42))
        max_iter = int(config.get("max_iter", 10))

        df_work = df.copy()
        df_work = df_work.replace(r"^\s*$", np.nan, regex=True)

        report = {
            "method": method,
            "n_imputations": n_imp,
            "max_iter": max_iter,
            "random_state": seed,
            "missing_before": df_work.isnull().sum().to_dict(),
            "total_missing_before": int(df_work.isnull().sum().sum()),
            "categorical_imputation": {},
            "numeric_imputation": {},
            "datetime_imputation": {},
            "convergence_notes": [],
        }

        date_cols = [c for c in df_work.columns if DataCleaner.is_date_column(c)]
        for col in date_cols:
            df_work[col] = pd.to_datetime(df_work[col], errors="coerce")

        numeric_cols = self._coerce_numeric_columns(df_work, date_cols)
        text_cols = [
            c for c in df_work.columns
            if c not in numeric_cols and c not in date_cols
        ]

        df_work, text_report = self._impute_text_columns(df_work, text_cols)
        report["categorical_imputation"] = text_report

        numeric_cols = [c for c in numeric_cols if c in df_work.columns]
        if numeric_cols:
            df_work, numeric_report = self._impute_numeric_columns(
                df_work, numeric_cols, method, n_imp, seed, max_iter
            )
            report["numeric_imputation"] = numeric_report
            report["stats_before"] = numeric_report.get("stats_before", {})
            report["stats_after"] = numeric_report.get("stats_after", {})
            if numeric_report.get("cap_note"):
                report["convergence_notes"].append(numeric_report["cap_note"])
        else:
            report["numeric_imputation"] = {"columns": [], "method": method}
            report["stats_before"] = {}
            report["stats_after"] = {}

        if date_cols:
            df_work, date_report = self._impute_and_validate_dates(df_work, date_cols)
            report["datetime_imputation"] = date_report

        df_work = self._finalize_types_and_ranges(df_work)
        df_work = self._final_fallback(df_work, report)

        report["missing_after"] = df_work.isnull().sum().to_dict()
        report["total_missing_after"] = int(df_work.isnull().sum().sum())
        report["steps"] = [
            f"Text/category columns imputed: {len(report['categorical_imputation'])}",
            f"Numeric columns imputed: {len(report['numeric_imputation'].get('columns', []))}",
            f"Date columns imputed/validated: {len(report['datetime_imputation'])}",
            f"Total missing before: {report['total_missing_before']}",
            f"Total missing after: {report['total_missing_after']}",
        ]
        return df_work, report

    @staticmethod
    def _coerce_numeric_columns(df: pd.DataFrame, date_cols) -> list:
        numeric_cols = []
        expected_numeric = DataCleaner.NUMERIC_COLUMNS | DataCleaner.CATEGORICAL_NUMERIC_COLUMNS
        for col in df.columns:
            if col in date_cols:
                continue
            if DataCleaner.is_encoded_categorical_column(col):
                df[col] = pd.to_numeric(df[col], errors="coerce")
                numeric_cols.append(col)
                continue
            if col in expected_numeric or DataCleaner.is_likely_numeric_column(col, df[col]):
                df[col] = pd.to_numeric(df[col], errors="coerce")
                numeric_cols.append(col)
                continue
            if pd.api.types.is_numeric_dtype(df[col]):
                numeric_cols.append(col)
                continue
            converted = pd.to_numeric(df[col], errors="coerce")
            non_missing = df[col].notna().sum()
            if non_missing and converted.notna().sum() / non_missing >= 0.9:
                df[col] = converted
                numeric_cols.append(col)
        return numeric_cols

    @staticmethod
    def _impute_text_columns(df: pd.DataFrame, text_cols: list) -> Tuple[pd.DataFrame, Dict]:
        report = {}
        for col in text_cols:
            missing_count = int(df[col].isnull().sum())
            if missing_count == 0:
                continue
            mode = df[col].dropna().mode()
            fill_val = mode.iloc[0] if len(mode) else "unknown"
            df[col] = df[col].fillna(fill_val)
            report[col] = {
                "strategy": "mode" if len(mode) else "placeholder",
                "filled_count": missing_count,
                "fill_value": str(fill_val),
            }
        return df, report

    def _impute_numeric_columns(
        self,
        df: pd.DataFrame,
        numeric_cols: list,
        method: str,
        n_imp: int,
        seed: int,
        max_iter: int,
    ) -> Tuple[pd.DataFrame, Dict]:
        report = {
            "columns": numeric_cols,
            "method": method,
            "n_imputations": n_imp,
            "n_imputations_requested": n_imp,
            "max_iter_requested": max_iter,
            "standardized": True,
            "all_missing_columns": [],
            "filled_counts": df[numeric_cols].isnull().sum().astype(int).to_dict(),
            "stats_before": df[numeric_cols].describe().to_dict(),
            "wide_table_rf_cap_applied": False,
        }

        cols_to_impute = []
        for col in numeric_cols:
            if df[col].isnull().all():
                df[col] = self._default_numeric_value(col)
                report["all_missing_columns"].append(col)
            else:
                cols_to_impute.append(col)

        if cols_to_impute and df[cols_to_impute].isnull().any().any():
            scaler = StandardScaler()
            scaled_data = scaler.fit_transform(df[cols_to_impute])
            method_lower = str(method).lower()
            convergence_warnings = []
            policy = self._adaptive_numeric_policy(
                method_lower,
                n_imp,
                max_iter,
                seed,
                scaled_data,
            )
            report["adaptive_policy"] = policy
            report["size_profile"] = policy["size_profile"]
            report["n_imputations_effective"] = policy["n_imputations_effective"]
            report["max_iter_effective"] = policy["max_iter_effective"]
            report["adaptive_cap_applied"] = bool(policy.get("notes"))
            report["wide_table_rf_cap_applied"] = bool(policy.get("wide_table_cap_applied"))
            if policy.get("notes"):
                report["cap_note"] = " ".join(policy["notes"])

            if method_lower == "knn":
                final_scaled = self._impute_with_knn_policy(scaled_data, policy)
                report["method_effective"] = "knn"
            else:
                imputed_arrays = []
                for i in range(policy["n_imputations_effective"]):
                    imputer = self._build_numeric_imputer(
                        method_lower,
                        seed + i,
                        policy,
                    )
                    imputed_arrays.append(
                        self._fit_transform_imputer(imputer, scaled_data, convergence_warnings)
                    )
                final_scaled = np.mean(imputed_arrays, axis=0)
                report["method_effective"] = "random_forest_mice" if method_lower == "rf" else "mice"

            df[cols_to_impute] = scaler.inverse_transform(final_scaled)
            if convergence_warnings:
                report["convergence_warnings"] = list(dict.fromkeys(convergence_warnings))
        else:
            report["n_imputations_effective"] = 0
            report["max_iter_effective"] = 0
            report["method_effective"] = str(method).lower()

        report["stats_after"] = df[numeric_cols].describe().to_dict()
        return df, report

    @staticmethod
    def _fit_transform_imputer(imputer, data, convergence_warnings: list):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ConvergenceWarning)
            result = imputer.fit_transform(data)
        for item in caught:
            if issubclass(item.category, ConvergenceWarning):
                convergence_warnings.append(str(item.message))
        return result

    @staticmethod
    def _adaptive_numeric_policy(
        method: str,
        n_imp: int,
        max_iter: int,
        seed: int,
        data: np.ndarray,
    ) -> Dict:
        n_rows, n_features = data.shape
        n_cells = n_rows * n_features
        missing_total = int(np.isnan(data).sum())
        missing_fraction = missing_total / n_cells if n_cells else 0

        if n_cells < 200_000 and n_features < 80:
            size_class = "small"
        elif n_cells < 800_000 and n_features < 160:
            size_class = "medium"
        elif n_cells < 2_000_000 and n_features < 400:
            size_class = "large"
        else:
            size_class = "xlarge"

        requested_n_imp = max(1, int(n_imp))
        requested_max_iter = max(1, int(max_iter))
        policy = {
            "method": method,
            "requested_n_imputations": requested_n_imp,
            "requested_max_iter": requested_max_iter,
            "n_imputations_effective": requested_n_imp,
            "max_iter_effective": requested_max_iter,
            "n_nearest_features": None,
            "knn_neighbors": 5,
            "knn_reference_rows": None,
            "rf_params": None,
            "random_state": seed,
            "wide_table_cap_applied": False,
            "notes": [],
            "size_profile": {
                "rows": n_rows,
                "features": n_features,
                "cells": n_cells,
                "missing_total": missing_total,
                "missing_fraction": round(float(missing_fraction), 6),
                "size_class": size_class,
            },
        }

        if method == "knn":
            neighbor_by_size = {"small": 7, "medium": 5, "large": 5, "xlarge": 3}
            policy["n_imputations_effective"] = 1
            policy["max_iter_effective"] = 1
            policy["knn_neighbors"] = max(1, min(neighbor_by_size[size_class], n_rows))

            exact_distance_work = n_rows * n_rows * max(1, min(n_features, 80))
            if n_rows > 8_000 or exact_distance_work > 3_500_000_000:
                reference_rows = min(n_rows, 6_000 if size_class == "large" else 4_000)
                policy["knn_reference_rows"] = reference_rows
                policy["notes"].append(
                    "KNN imputation used a deterministic low-missingness reference set "
                    f"({reference_rows} rows) because exact pairwise KNN for "
                    f"{n_rows} rows x {n_features} features would be too slow."
                )
            return policy

        if method == "rf":
            limits = {
                "small": {"n_imp": 5, "max_iter": 10, "features": 40, "trees": 80, "depth": 16, "leaf": 3, "sample": None},
                "medium": {"n_imp": 3, "max_iter": 5, "features": 28, "trees": 48, "depth": 12, "leaf": 5, "sample": 0.8},
                "large": {"n_imp": 1, "max_iter": 2, "features": 16, "trees": 24, "depth": 10, "leaf": 8, "sample": 0.7},
                "xlarge": {"n_imp": 1, "max_iter": 1, "features": 12, "trees": 16, "depth": 8, "leaf": 10, "sample": 0.6},
            }[size_class]
            policy["n_imputations_effective"] = min(requested_n_imp, limits["n_imp"])
            policy["max_iter_effective"] = min(requested_max_iter, limits["max_iter"])
            policy["n_nearest_features"] = min(limits["features"], max(1, n_features - 1))
            policy["rf_params"] = {
                "n_estimators": limits["trees"],
                "max_depth": limits["depth"],
                "min_samples_leaf": limits["leaf"],
                "max_samples": limits["sample"],
            }
            capped = (
                policy["n_imputations_effective"] != requested_n_imp
                or policy["max_iter_effective"] != requested_max_iter
            )
            policy["wide_table_cap_applied"] = capped
            if capped:
                policy["notes"].append(
                    "Random forest imputation used adaptive limits "
                    f"({policy['n_imputations_effective']} imputation(s), "
                    f"{policy['max_iter_effective']} iteration(s), "
                    f"{policy['n_nearest_features']} nearest features) for a "
                    f"{size_class} matrix of {n_rows} rows x {n_features} features. "
                    f"Requested parameters were {requested_n_imp} imputation(s) and "
                    f"{requested_max_iter} iteration(s)."
                )
            return policy

        limits = {
            "small": {"n_imp": 5, "max_iter": 10, "features": 60},
            "medium": {"n_imp": 4, "max_iter": 8, "features": 36},
            "large": {"n_imp": 2, "max_iter": 3, "features": 20},
            "xlarge": {"n_imp": 1, "max_iter": 2, "features": 16},
        }[size_class]
        policy["n_imputations_effective"] = min(requested_n_imp, limits["n_imp"])
        policy["max_iter_effective"] = min(requested_max_iter, limits["max_iter"])
        policy["n_nearest_features"] = min(limits["features"], max(1, n_features - 1))
        capped = (
            policy["n_imputations_effective"] != requested_n_imp
            or policy["max_iter_effective"] != requested_max_iter
        )
        if capped:
            policy["notes"].append(
                "MICE imputation used adaptive limits "
                f"({policy['n_imputations_effective']} imputation(s), "
                f"{policy['max_iter_effective']} iteration(s), "
                f"{policy['n_nearest_features']} nearest features) for a "
                f"{size_class} matrix of {n_rows} rows x {n_features} features. "
                f"Requested parameters were {requested_n_imp} imputation(s) and "
                f"{requested_max_iter} iteration(s)."
            )
        return policy

    @staticmethod
    def _build_numeric_imputer(method: str, seed: int, policy: Dict):
        method = str(method).lower()
        if method == "rf":
            rf_params = policy["rf_params"]
            return IterativeImputer(
                estimator=RandomForestRegressor(
                    n_estimators=rf_params["n_estimators"],
                    max_depth=rf_params["max_depth"],
                    min_samples_leaf=rf_params["min_samples_leaf"],
                    max_samples=rf_params["max_samples"],
                    random_state=seed,
                    n_jobs=-1,
                ),
                max_iter=policy["max_iter_effective"],
                random_state=seed,
                initial_strategy="median",
                n_nearest_features=policy["n_nearest_features"],
                skip_complete=True,
            )
        return IterativeImputer(
            max_iter=policy["max_iter_effective"],
            random_state=seed,
            sample_posterior=True,
            initial_strategy="median",
            n_nearest_features=policy["n_nearest_features"],
            skip_complete=True,
        )

    def _impute_with_knn_policy(self, data: np.ndarray, policy: Dict) -> np.ndarray:
        imputer = KNNImputer(
            n_neighbors=policy["knn_neighbors"],
            weights="distance",
        )
        reference_rows = policy.get("knn_reference_rows")
        if not reference_rows or reference_rows >= len(data):
            return imputer.fit_transform(data)

        reference_idx = self._select_knn_reference_rows(
            data,
            int(reference_rows),
            seed=int(policy.get("random_state", 42)),
        )
        fitted = imputer.fit(data[reference_idx])
        return fitted.transform(data)

    @staticmethod
    def _select_knn_reference_rows(data: np.ndarray, target_rows: int, seed: int) -> np.ndarray:
        rng = np.random.default_rng(seed)
        missing_per_row = np.isnan(data).sum(axis=1)
        ordered = np.argsort(missing_per_row, kind="stable")
        low_missing_count = min(len(data), max(target_rows // 2, 1_000))
        selected = set(int(i) for i in ordered[:low_missing_count])

        remaining = np.array([i for i in range(len(data)) if i not in selected], dtype=int)
        supplement_count = max(0, min(target_rows - len(selected), len(remaining)))
        if supplement_count:
            supplement = rng.choice(remaining, size=supplement_count, replace=False)
            selected.update(int(i) for i in supplement)

        observed = ~np.isnan(data)
        for col in range(data.shape[1]):
            selected_idx = np.fromiter(selected, dtype=int)
            if selected_idx.size and observed[selected_idx, col].any():
                continue
            candidates = np.flatnonzero(observed[:, col])
            if candidates.size:
                best = candidates[np.argmin(missing_per_row[candidates])]
                selected.add(int(best))

        return np.array(sorted(selected), dtype=int)

    @staticmethod
    def _default_numeric_value(col: str) -> float:
        defaults = {
            "sex": 0, "group": 0, "smoke": 0, "diabetes": 0,
            "hypertension": 0, "nyha": 2, "outcome90": 0,
            "death": 0, "ae": 0, "event_time_day": 0,
        }
        return float(defaults.get(col, 0))

    def _impute_and_validate_dates(self, df: pd.DataFrame, date_cols: list) -> Tuple[pd.DataFrame, Dict]:
        report = {}

        admit_median = self._median_timestamp(df.get("admit_date"), pd.Timestamp("2026-01-01"))
        discharge_median = self._median_timestamp(df.get("discharge_date"), admit_median + pd.Timedelta(days=7))
        followup_median = self._median_timestamp(df.get("followup_date"), discharge_median + pd.Timedelta(days=90))
        birth_median = self._median_timestamp(df.get("birth_date"), admit_median - pd.DateOffset(years=60))

        los_days = self._median_delta_days(df, "admit_date", "discharge_date", default=7, min_days=0, max_days=60)
        followup_days = self._median_delta_days(df, "discharge_date", "followup_date", default=90, min_days=1, max_days=730)

        for col in date_cols:
            report[col] = {"missing_before": int(df[col].isnull().sum())}

        for idx, row in df.iterrows():
            if "admit_date" in date_cols and pd.isna(df.at[idx, "admit_date"]):
                df.at[idx, "admit_date"] = admit_median

            admit = df.at[idx, "admit_date"] if "admit_date" in df.columns else admit_median

            if "birth_date" in date_cols:
                age = row.get("age")
                if pd.isna(df.at[idx, "birth_date"]):
                    df.at[idx, "birth_date"] = self._birth_date_from_age(admit, age, birth_median)
                elif pd.notna(age):
                    inferred = (pd.to_datetime(admit) - pd.to_datetime(df.at[idx, "birth_date"])).days / 365.25
                    if inferred < 0 or abs(float(age) - inferred) > 5:
                        df.at[idx, "birth_date"] = self._birth_date_from_age(admit, age, birth_median)

            if "discharge_date" in date_cols:
                if pd.isna(df.at[idx, "discharge_date"]) or pd.to_datetime(df.at[idx, "discharge_date"]) < pd.to_datetime(admit):
                    df.at[idx, "discharge_date"] = pd.to_datetime(admit) + pd.Timedelta(days=los_days)

            discharge = df.at[idx, "discharge_date"] if "discharge_date" in df.columns else discharge_median

            for followup_col in [c for c in date_cols if c.startswith("followup")]:
                if pd.isna(df.at[idx, followup_col]) or pd.to_datetime(df.at[idx, followup_col]) < pd.to_datetime(discharge):
                    days = 30 if "30" in followup_col else followup_days
                    df.at[idx, followup_col] = pd.to_datetime(discharge) + pd.Timedelta(days=days)

            if "readmission_date" in date_cols:
                if pd.isna(df.at[idx, "readmission_date"]):
                    df.at[idx, "readmission_date"] = pd.to_datetime(discharge) + pd.Timedelta(days=30)
                elif pd.to_datetime(df.at[idx, "readmission_date"]) < pd.to_datetime(discharge):
                    df.at[idx, "readmission_date"] = pd.to_datetime(discharge) + pd.Timedelta(days=30)

            if "death_date" in date_cols:
                fallback = df.at[idx, "followup_date"] if "followup_date" in df.columns else followup_median
                if pd.isna(df.at[idx, "death_date"]):
                    df.at[idx, "death_date"] = fallback
                elif pd.to_datetime(df.at[idx, "death_date"]) < pd.to_datetime(admit):
                    df.at[idx, "death_date"] = fallback

        for col in date_cols:
            if df[col].isnull().any():
                fill = {
                    "birth_date": birth_median,
                    "admit_date": admit_median,
                    "discharge_date": discharge_median,
                    "followup_date": followup_median,
                }.get(col, followup_median)
                df[col] = df[col].fillna(fill)
            report[col]["missing_after"] = int(df[col].isnull().sum())
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime("%Y-%m-%d")

        return df, report

    @staticmethod
    def _median_timestamp(series, default: pd.Timestamp) -> pd.Timestamp:
        if series is None:
            return default
        valid = pd.to_datetime(series, errors="coerce").dropna()
        if len(valid) == 0:
            return default
        return valid.sort_values().iloc[len(valid) // 2]

    @staticmethod
    def _median_delta_days(df: pd.DataFrame, start_col: str, end_col: str, default: int, min_days: int, max_days: int) -> int:
        if start_col not in df.columns or end_col not in df.columns:
            return default
        start = pd.to_datetime(df[start_col], errors="coerce")
        end = pd.to_datetime(df[end_col], errors="coerce")
        delta = (end - start).dt.days
        valid = delta[(delta >= min_days) & (delta <= max_days)].dropna()
        if len(valid) == 0:
            return default
        return int(round(float(valid.median())))

    @staticmethod
    def _birth_date_from_age(reference_date, age, fallback: pd.Timestamp) -> pd.Timestamp:
        if pd.isna(reference_date) or pd.isna(age):
            return fallback
        age_int = int(round(float(age)))
        try:
            return pd.to_datetime(reference_date) - pd.DateOffset(years=age_int)
        except Exception:
            return fallback

    @staticmethod
    def _finalize_types_and_ranges(df: pd.DataFrame) -> pd.DataFrame:
        categorical_bounds = {
            "sex": (0, 1),
            "gender_code": (0, 1),
            "group": (0, 1),
            "treatment_group": (0, 1),
            "diabetes": (0, 1),
            "hypertension": (0, 1),
            "outcome90": (0, 1),
            "death": (0, 1),
            "ae": (0, 1),
            "smoke": (0, 2),
            "nyha": (1, 4),
        }

        for col in df.columns:
            encoded_bounds = DataCleaner.categorical_bounds_from_name(col)
            if encoded_bounds:
                low, high = encoded_bounds
                df[col] = pd.to_numeric(df[col], errors="coerce").round().clip(low, high).astype("Int64")
            elif col in categorical_bounds:
                low, high = categorical_bounds[col]
                df[col] = pd.to_numeric(df[col], errors="coerce").round().clip(low, high).astype("Int64")
            elif col in {"age", "event_time_day"}:
                low, high = DataCleaner.bounds_for_column(col) or (0, np.inf)
                df[col] = pd.to_numeric(df[col], errors="coerce").round().clip(low, high).astype("Int64")
            elif DataCleaner.bounds_for_column(col):
                low, high = DataCleaner.bounds_for_column(col)
                df[col] = pd.to_numeric(df[col], errors="coerce").clip(low, high).round(4)
            elif pd.api.types.is_float_dtype(df[col]):
                df[col] = df[col].round(4)
        return df

    @staticmethod
    def _final_fallback(df: pd.DataFrame, report: Dict) -> pd.DataFrame:
        remaining = df.isnull().sum()
        if not remaining.any():
            return df

        for col in df.columns:
            missing = int(df[col].isnull().sum())
            if missing == 0:
                continue
            if pd.api.types.is_numeric_dtype(df[col]):
                fill_value = df[col].median()
                if pd.isna(fill_value):
                    fill_value = 0
            else:
                mode = df[col].dropna().mode()
                fill_value = mode.iloc[0] if len(mode) else "unknown"
            df[col] = df[col].fillna(fill_value)
        report["convergence_notes"].append("Final fallback fill applied to guarantee zero missing values.")
        return df
