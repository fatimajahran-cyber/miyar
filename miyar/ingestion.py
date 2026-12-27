"""Upload parsing and transparent validation for tabular business data."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

ALLOWED_EXTENSIONS = {".csv", ".xls", ".xlsx"}
MAX_ROWS = 100_000
MAX_COLUMNS = 200


@dataclass(frozen=True)
class UploadResult:
    data: pd.DataFrame
    notices: tuple[str, ...]
    missing_by_column: dict[str, int]
    invalid_numeric_by_column: dict[str, int]


class UploadValidationError(ValueError):
    """A user-correctable file validation or parsing problem."""


def load_business_file(
    filename: str, content: bytes, max_bytes: int = 10 * 1024 * 1024
) -> UploadResult:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise UploadValidationError("Upload a CSV, XLS, or XLSX file.")
    if not content:
        raise UploadValidationError("The uploaded file is empty.")
    if len(content) > max_bytes:
        raise UploadValidationError(
            f"File exceeds the {max_bytes // (1024 * 1024)} MB upload limit."
        )

    try:
        if suffix == ".csv":
            frame = pd.read_csv(BytesIO(content), encoding="utf-8-sig")
        else:
            frame = pd.read_excel(BytesIO(content))
    except (UnicodeDecodeError, pd.errors.ParserError, ValueError, ImportError) as exc:
        raise UploadValidationError(
            "The file could not be read. Check its format and try again."
        ) from exc
    except Exception as exc:
        # Spreadsheet engines raise several format-specific exceptions.
        raise UploadValidationError(
            "The file could not be read. Check that it is a valid, unencrypted spreadsheet."
        ) from exc

    if frame.empty or len(frame.columns) == 0:
        raise UploadValidationError("The file has no tabular data.")
    if len(frame.columns) > MAX_COLUMNS:
        raise UploadValidationError(f"Files may contain at most {MAX_COLUMNS} columns.")
    if len(frame) > MAX_ROWS:
        raise UploadValidationError(f"Files may contain at most {MAX_ROWS:,} rows.")

    frame.columns = [str(column).strip() for column in frame.columns]
    if any(not column for column in frame.columns):
        raise UploadValidationError("Every column must have a non-empty header.")
    if pd.Index(frame.columns).duplicated().any():
        raise UploadValidationError("Column headers must be unique.")

    blank_rows = int(frame.isna().all(axis=1).sum())
    frame = frame.dropna(how="all").reset_index(drop=True)
    if frame.empty:
        raise UploadValidationError("The file contains only blank rows.")

    notices = []
    if blank_rows:
        notices.append(f"Removed {blank_rows:,} completely blank row(s).")
    missing = {str(col): int(count) for col, count in frame.isna().sum().items()}
    invalid_numeric = {}
    for column in frame.select_dtypes(include=["object", "string"]).columns:
        original = frame[column].dropna()
        if len(original) and pd.to_numeric(original, errors="coerce").notna().any():
            invalid_count = int(pd.to_numeric(original, errors="coerce").isna().sum())
            if invalid_count:
                invalid_numeric[str(column)] = invalid_count
    return UploadResult(frame, tuple(notices), missing, invalid_numeric)


def as_numeric(series: pd.Series) -> pd.Series:
    """Coerce a mapped value field without silently treating invalids as zero."""
    return pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)


def load_saved_dataset(content: bytes) -> pd.DataFrame:
    """Reload a stored CSV without converting text identifiers or NA-like labels."""
    return pd.read_csv(
        BytesIO(content), dtype="string", keep_default_na=False, na_values=[""]
    )
