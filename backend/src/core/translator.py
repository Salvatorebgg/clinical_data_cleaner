import re
import unicodedata


class ColumnTranslator:
    """Translate mixed Chinese/English clinical column names to stable snake_case."""

    EXACT_MAPPING = {
        "Subj ID": "subj_id",
        "subject id": "subj_id",
        "patient id": "patient_id",
        "sex 性别": "sex",
        "AGE": "age",
        "BMI": "bmi",
        "HR": "hr",
        "Hb": "hb",
        "WBC": "wbc",
        "PLT": "plt",
        "ALT": "alt",
        "AST": "ast",
        "Cr": "cr",
        "eGFR": "egfr",
        "HbA1c": "hba1c",
        "TC": "tc",
        "LDL_C": "ldl_c",
        "CRP": "crp",
        "BNP/NT-proBNP": "bnp_nt_probnp",
        "admit date": "admit_date",
        "DischargeDate": "discharge_date",
        "remark free text": "remark_free_text",
        "AE": "ae",
        "AE_detail": "ae_detail",
        "SpO2%": "spo2",
    }

    TOKEN_MAPPING = {
        "患者": "patient",
        "受试者": "subject",
        "编号": "id",
        "姓名": "name",
        "性别": "sex",
        "年龄": "age",
        "身高": "height",
        "体重": "weight",
        "出生日期": "birth_date",
        "入院日期": "admit_date",
        "出院日期": "discharge_date",
        "随访日期": "followup_date",
        "再入院日期": "readmission_date",
        "死亡日期": "death_date",
        "中心": "center",
        "分组": "group",
        "血压": "blood_pressure",
        "收缩压": "sbp",
        "舒张压": "dbp",
        "心率": "hr",
        "体温": "temp",
        "血氧": "spo2",
        "血糖": "glucose",
        "糖化血红蛋白": "hba1c",
        "血红蛋白": "hb",
        "白细胞": "wbc",
        "血小板": "plt",
        "肌酐": "cr",
        "估算肾小球滤过率": "egfr",
        "谷丙转氨酶": "alt",
        "谷草转氨酶": "ast",
        "总胆固醇": "tc",
        "低密度脂蛋白": "ldl_c",
        "c反应蛋白": "crp",
        "不良事件": "ae",
        "事件详情": "ae_detail",
        "备注": "remark",
        "吸烟": "smoke",
        "糖尿病": "diabetes",
        "高血压": "hypertension",
        "心功能": "nyha",
        "治疗": "treatment",
        "用药": "medication",
        "结局": "outcome",
        "死亡": "death",
        "事件时间": "event_time",
        "天": "day",
    }

    ALIASES = {
        "subj": "subj_id",
        "subj_id": "subj_id",
        "subject_id": "subj_id",
        "sex_gender": "sex",
        "sex_sex": "sex",
        "gender": "sex",
        "age_years": "age",
        "admitdate": "admit_date",
        "admission_date": "admit_date",
        "dischargedate": "discharge_date",
        "followupdate": "followup_date",
        "spo2_percent": "spo2",
        "spo2_pct": "spo2",
        "spo2": "spo2",
        "bnp_nt_probnp": "bnp_nt_probnp",
        "bnp_nt_pro_bnp": "bnp_nt_probnp",
        "nt_probnp": "bnp_nt_probnp",
        "nt_pro_bnp": "bnp_nt_probnp",
        "remark_free_text": "remark_free_text",
        "event_time_days": "event_time_day",
    }

    def translate(self, name: str) -> str:
        if not isinstance(name, str):
            name = str(name)

        original = self._clean_raw_name(name)
        if original in self.EXACT_MAPPING:
            return self.EXACT_MAPPING[original]

        lowered = original.lower()
        if lowered in self.EXACT_MAPPING:
            return self.EXACT_MAPPING[lowered]

        translated = original
        for cn in sorted(self.TOKEN_MAPPING, key=len, reverse=True):
            translated = translated.replace(cn, f"_{self.TOKEN_MAPPING[cn]}_")

        translated = self._split_camel_case(translated)
        translated = re.sub(r"[\u4e00-\u9fff]+", "_", translated)
        translated = self._format_english(translated)
        return self.ALIASES.get(translated, translated)

    @staticmethod
    def _clean_raw_name(name: str) -> str:
        name = unicodedata.normalize("NFKC", name)
        name = name.replace("\ufeff", "")
        name = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", name)
        return name.strip()

    @staticmethod
    def _split_camel_case(name: str) -> str:
        name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
        name = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", "_", name)
        return name

    @staticmethod
    def _format_english(name: str) -> str:
        name = unicodedata.normalize("NFKC", name).lower()
        name = name.replace("%", "_percent_")
        name = re.sub(r"[^a-z0-9]+", "_", name)
        name = re.sub(r"_+", "_", name).strip("_")

        parts = []
        for part in name.split("_"):
            if part and (not parts or parts[-1] != part):
                parts.append(part)
        name = "_".join(parts)
        return name or "unnamed_column"
