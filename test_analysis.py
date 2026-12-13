"""Tests for the sales calculations and the summary text."""

import pandas as pd
import pytest

from src.analysis import (
    build_data_summary,
    monthly_sales,
    money,
    sales_by_category,
    top_products,
    total_sales,
)


@pytest.fixture
def sales_df():
    return pd.DataFrame({
        "Product": ["A", "B", "A", "C", "B", "A"],
        "Category": ["X", "X", "X", "Y", "Y", "X"],
        "Date": pd.to_datetime(["2025-01-10", "2025-01-20", "2025-02-05", "2025-02-06", "2025-03-01", None]),
        "Sales": [10.0, 20.0, 30.0, 5.0, 15.0, 40.0],
    })


def test_money_formats_numbers():
    assert money(1234.5) == "$1,234.50"
    assert money(-5) == "-$5.00"


def test_total_sales(sales_df):
    assert total_sales(sales_df, "Sales") == 120.0


def test_top_products_are_sorted_best_first(sales_df):
    top = top_products(sales_df, "Product", "Sales")
    assert top["Product"].tolist() == ["A", "B", "C"]
    assert top["Sales"].tolist() == [80.0, 35.0, 5.0]


def test_top_products_respects_n_and_ascending(sales_df):
    assert len(top_products(sales_df, "Product", "Sales", n=2)) == 2
    worst = top_products(sales_df, "Product", "Sales", n=1, ascending=True)
    assert worst["Product"].tolist() == ["C"]


def test_sales_by_category_includes_share(sales_df):
    table = sales_by_category(sales_df, "Category", "Sales")
    assert table["Category"].tolist() == ["X", "Y"]
    assert table["share_pct"].tolist() == [83.3, 16.7]


def test_monthly_sales_skips_missing_dates(sales_df):
    monthly = monthly_sales(sales_df, "Date", "Sales")
    assert monthly["month"].tolist() == ["2025-01", "2025-02", "2025-03"]
    assert monthly["Sales"].tolist() == [30.0, 35.0, 15.0]


def test_monthly_sales_returns_none_without_valid_dates():
    all_missing = pd.DataFrame({"Date": pd.to_datetime([None, None]), "Sales": [1.0, 2.0]})
    assert monthly_sales(all_missing, "Date", "Sales") is None

    not_dates = pd.DataFrame({"Date": ["a", "b"], "Sales": [1.0, 2.0]})
    assert monthly_sales(not_dates, "Date", "Sales") is None


def test_summary_contains_the_key_facts(sales_df):
    summary = build_data_summary(sales_df, "Sales", "Product", "Category", "Date")
    assert "Number of sales records: 6" in summary
    assert "Total sales: $120.00" in summary
    assert "Date range: 2025-01-10 to 2025-03-01" in summary
    assert "- A: $80.00" in summary
    assert "- X: $100.00 (83.3% of total)" in summary
    assert "- 2025-02: $35.00" in summary


def test_summary_works_with_only_a_sales_column(sales_df):
    summary = build_data_summary(sales_df, "Sales")
    assert "Total sales: $120.00" in summary
    assert "Top" not in summary
    assert "category" not in summary
