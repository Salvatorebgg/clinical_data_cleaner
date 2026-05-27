from pydantic import BaseModel
from typing import Optional

class CleanConfig(BaseModel):
    session_id: str
    missing_threshold: float = 0.5
    outlier_method: str = "IQR"
    outlier_action: str = "to_nan"
    normalize_columns: bool = True
    trim_strings: bool = True
    standardize_dates: bool = True

class ImputeConfig(BaseModel):
    session_id: str
    method: str = "mice"
    n_imputations: int = 5
    random_state: int = 42
    max_iter: int = 10
