"""Tests for loading, guessing columns and cleaning data."""

import io
from pathlib import Path

import pandas as pd
import pytest

from src.data_utils import clean_data, guess_columns, load_csv

SAMPLE_FILE = Path(__file__).parent.parent / "data" / "sample_sales.csv"


# ---------------------------------------------------------------- load_csv
def test_load_csv_reads_a_normal_file():
    df = load_csv(io.BytesIO(b"Product,Sales\nMug,10\nHat,20\n"))
    assert list(df.columns) == ["Product", "Sales"]
    assert len(df) == 2


def test_load_csv_falls_back_to_latin1():
    # "Café" saved in latin-1 is not valid UTF-8
    df = load_csv(io.BytesIO("Product,Sales\nCafé,10\n".encode("latin-1")))
    assert df["Product"].iloc[0] == "Café"


def test_load_csv_strips_spaces_from_column_names():
    df = load_csv(io.BytesIO(b" Product , Sales \nMug,10\n"))
    assert list(df.columns) == ["Product", "Sales"]


def test_load_csv_rejects_empty_file():
    with pytest.raises(ValueError, match="empty"):
        load_csv(io.BytesIO(b""))


def test_load_csv_rejects_header_only_file():
    with pytest.raises(ValueError, match="no data rows"):
        load_csv(io.BytesIO(b"Product,Sales\n"))


# ---------------------------------------------------------------- guess_columns
def test_guess_columns_superstore_style():
    df = pd.DataFrame(columns=[
        "Order ID", "Order Date", "Ship Date", "Product ID", "Category",
        "Sub-Category", "Product Name", "Sales", "Profit",
    ])
    guesses = guess_columns(df)
    assert guesses == {
        "sales": "Sales",
        "product": "Product Name",
        "category": "Category",
        "date": "Order Date",
    }


def test_guess_columns_retail_style_uses_category_as_product():
    df = pd.DataFrame(columns=[
        "Transaction ID", "Date", "Customer ID", "Product Category",
        "Quantity", "Price per Unit", "Total Amount",
    ])
    guesses = guess_columns(df)
    assert guesses["sales"] == "Total Amount"
    assert guesses["category"] == "Product Category"
    assert guesses["product"] == "Product Category"  # no product-name column, so fall back
    assert guesses["date"] == "Date"


def test_guess_columns_returns_none_when_nothing_matches():
    guesses = guess_columns(pd.DataFrame(columns=["foo", "bar"]))
    assert guesses == {"sales": None, "product": None, "category": None, "date": None}


# ---------------------------------------------------------------- clean_data
@pytest.fixture
def messy_df():
    return pd.DataFrame({
        "Product": ["Mug", "Mug", "Hat", "Scarf", "Cap", "Bag", None],
        "Category": ["Home", "Home", "Clothing", "Clothing", "", "Home", "Home"],
        "Date": ["2025-01-05", "2025-01-05", "bad", "2025-02-10", "2025-02-11", "2025-03-01", "2025-03-02"],
        "Sales": ["$1,200.50", "$1,200.50", "30", "N/A", 40, None, "10"],
    })


def test_clean_data_fixes_the_mess(messy_df):
    clean, report = clean_data(messy_df, "Sales", "Product", "Category", "Date")

    assert report["rows_before"] == 7
    assert report["duplicates_removed"] == 1      # the second Mug row
    assert report["invalid_sales_removed"] == 2   # "N/A" and None
    assert report["missing_text_filled"] == 2     # Category "" and Product None
    assert report["invalid_dates"] == 1           # "bad"
    assert report["rows_after"] == len(clean) == 4

    assert clean["Sales"].sum() == pytest.approx(1280.5)   # $1,200.50 + 30 + 40 + 10
    assert "Unknown" in clean["Product"].tolist()
    assert "Unknown" in clean["Category"].tolist()
    assert pd.api.types.is_datetime64_any_dtype(clean["Date"])
    assert clean["Date"].isna().sum() == 1


def test_clean_data_does_not_change_the_original(messy_df):
    before = messy_df.copy()
    clean_data(messy_df, "Sales", "Product", "Category", "Date")
    pd.testing.assert_frame_equal(messy_df, before)


def test_clean_data_works_without_optional_columns():
    df = pd.DataFrame({"Sales": [1, 2, 3]})
    clean, report = clean_data(df, "Sales")
    assert len(clean) == 3
    assert report["invalid_dates"] == 0


def test_clean_data_raises_when_no_sales_are_numbers():
    df = pd.DataFrame({"Sales": ["a", "b", "c"], "Product": ["x", "y", "z"]})
    with pytest.raises(ValueError, match="No valid numbers"):
        clean_data(df, "Sales", "Product")


def test_clean_data_keeps_negative_sales_and_counts_them():
    df = pd.DataFrame({"Sales": [100, -20, 50]})
    clean, report = clean_data(df, "Sales")
    assert len(clean) == 3
    assert report["negative_sales_rows"] == 1


# ---------------------------------------------------------------- whole sample file
def test_sample_file_goes_through_the_whole_pipeline():
    raw = load_csv(SAMPLE_FILE)
    guesses = guess_columns(raw)
    clean, report = clean_data(
        raw, guesses["sales"], guesses["product"], guesses["category"], guesses["date"]
    )
    assert report["rows_after"] < report["rows_before"]
    assert clean[guesses["sales"]].notna().all()
    assert (clean[guesses["sales"]] > 0).all()
