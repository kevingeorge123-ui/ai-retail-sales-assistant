"""Load a CSV file, guess which columns matter, and clean the data with Pandas."""

import io
import re
from pathlib import Path

import pandas as pd


def load_csv(file):
    """Read a CSV from an uploaded file or a file path and return a DataFrame.

    Raises ValueError with a friendly message if the file cannot be read.
    """
    # Get the raw bytes, whether we were given a path or an uploaded file object
    if isinstance(file, (str, Path)):
        raw_bytes = Path(file).read_bytes()
    else:
        raw_bytes = file.getvalue()

    # Some CSV files (for example many Kaggle "Superstore" files) are not UTF-8.
    # Try UTF-8 first, then fall back to latin-1, which can read any byte.
    df = None
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(raw_bytes), encoding=encoding)
            break
        except UnicodeDecodeError:
            continue  # try the next encoding
        except pd.errors.EmptyDataError:
            raise ValueError("The file is empty. Please upload a CSV that contains data.") from None
        except pd.errors.ParserError:
            raise ValueError("This file could not be read as a CSV. Please check the file format.") from None

    if df is None or df.empty:
        raise ValueError("The file has a header but no data rows.")

    # Remove stray spaces from column names so they are easier to work with
    df.columns = [str(column).strip() for column in df.columns]
    return df


def _find_column(columns, keywords, exclude=()):
    """Return the first column whose name contains one of the keywords."""
    for keyword in keywords:
        for column in columns:
            name = column.lower()
            words = re.split(r"[^a-z0-9]+", name)  # "Sub-Category" -> ["sub", "category"]
            if keyword in name and not any(word in words for word in exclude):
                return column
    return None


def guess_columns(df):
    """Guess which columns hold sales, product, category and date.

    The user can change these guesses in the app, so they only need to be good enough.
    """
    columns = list(df.columns)
    category = _find_column(columns, ["category", "department"], exclude=["sub"])
    product = _find_column(
        columns, ["product name", "product_name", "item", "product"], exclude=["category", "id"]
    )
    if product is None:
        product = category  # some datasets only have categories

    return {
        "sales": _find_column(
            columns, ["sales", "revenue", "total amount", "total", "amount", "price"], exclude=["id"]
        ),
        "product": product,
        "category": category,
        "date": _find_column(columns, ["order date", "date"], exclude=["ship", "due"]),
    }


def clean_data(df, sales_col, product_col=None, category_col=None, date_col=None):
    """Clean the data and return (clean_df, report).

    The report is a dictionary that counts what was fixed or removed.
    Raises ValueError if the sales column has no usable numbers.
    """
    df = df.copy()
    report = {"rows_before": len(df)}

    # 1. Remove completely empty rows and exact duplicate rows
    before = len(df)
    df = df.dropna(how="all")
    report["empty_rows_removed"] = before - len(df)

    before = len(df)
    df = df.drop_duplicates()
    report["duplicates_removed"] = before - len(df)

    # 2. Turn the sales column into numbers. "$1,234.50" becomes 1234.5 and
    #    values that are not numbers (like "N/A") become missing, then are removed.
    text = df[sales_col].astype("string").str.replace(r"[$€£,\s]", "", regex=True)
    df[sales_col] = pd.to_numeric(text, errors="coerce").astype("float64")

    invalid = df[sales_col].isna()
    report["invalid_sales_removed"] = int(invalid.sum())
    df = df[~invalid].copy()

    if df.empty:
        raise ValueError(
            f"No valid numbers were found in the '{sales_col}' column. "
            "Please choose a different sales column."
        )
    report["negative_sales_rows"] = int((df[sales_col] < 0).sum())  # e.g. refunds (kept)

    # 3. Fill missing product/category names with "Unknown" instead of dropping the row
    filled = 0
    for column in {c for c in (product_col, category_col) if c}:
        text = df[column].astype("string").fillna("").str.strip()
        missing = text == ""
        filled += int(missing.sum())
        df[column] = text.mask(missing, "Unknown").astype(str)
    report["missing_text_filled"] = filled

    # 4. Convert the date column to real dates. Bad dates become NaT (missing)
    #    but the row is kept, because its sales still count toward the totals.
    report["invalid_dates"] = 0
    if date_col:
        parsed = pd.to_datetime(df[date_col], errors="coerce")
        report["invalid_dates"] = int(parsed.isna().sum())
        df[date_col] = parsed

    report["rows_after"] = len(df)
    return df.reset_index(drop=True), report
