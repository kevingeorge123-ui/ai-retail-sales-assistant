"""Simple sales calculations with Pandas, plus a text summary for Claude."""

import pandas as pd

CURRENCY = "$"


def money(value):
    """Format a number like $1,234.56 (or -$5.00 for negatives)."""
    sign = "-" if value < 0 else ""
    return f"{sign}{CURRENCY}{abs(value):,.2f}"


def total_sales(df, sales_col):
    """Add up the whole sales column."""
    return float(df[sales_col].sum())


def top_products(df, product_col, sales_col, n=10, ascending=False):
    """Total sales per product, best first. Use ascending=True for the worst sellers."""
    table = df.groupby(product_col)[sales_col].sum().sort_values(ascending=ascending).head(n)
    return table.reset_index()


def sales_by_category(df, category_col, sales_col):
    """Total sales per category, plus each category's share of all sales (%)."""
    table = df.groupby(category_col)[sales_col].sum().sort_values(ascending=False).reset_index()
    total = table[sales_col].sum()
    table["share_pct"] = (table[sales_col] / total * 100).round(1) if total else 0.0
    return table


def monthly_sales(df, date_col, sales_col):
    """Total sales per month, oldest first. Returns None if there are no valid dates."""
    if not pd.api.types.is_datetime64_any_dtype(df[date_col]):
        return None
    valid = df.dropna(subset=[date_col])
    if valid.empty:
        return None
    monthly = valid.groupby(valid[date_col].dt.to_period("M"))[sales_col].sum().reset_index()
    monthly.columns = ["month", sales_col]
    monthly["month"] = monthly["month"].astype(str)  # e.g. "2025-03"
    return monthly


def build_data_summary(df, sales_col, product_col=None, category_col=None, date_col=None, top_n=10):
    """Turn the data into a short text summary that we send to Claude.

    We send this summary instead of the whole CSV because it is cheaper, faster,
    fits in the model's input limit, and shares less of your data.
    """
    total = total_sales(df, sales_col)
    lines = [
        f"Number of sales records: {len(df):,}",
        f"Total sales: {money(total)}",
        f"Average sales per record: {money(total / len(df))}",
    ]

    if date_col and pd.api.types.is_datetime64_any_dtype(df[date_col]):
        dates = df[date_col].dropna()
        if not dates.empty:
            lines.append(f"Date range: {dates.min().date()} to {dates.max().date()}")

    if product_col:
        best = top_products(df, product_col, sales_col, top_n)
        lines.append(f"\nTop {len(best)} products by sales:")
        lines += [f"- {name}: {money(value)}" for name, value in zip(best[product_col], best[sales_col])]

        # Also include the weakest products so Claude can comment on them
        if df[product_col].nunique() > top_n:
            worst = top_products(df, product_col, sales_col, 5, ascending=True)
            lines.append("\nLowest 5 products by sales:")
            lines += [f"- {name}: {money(value)}" for name, value in zip(worst[product_col], worst[sales_col])]

    if category_col:
        categories = sales_by_category(df, category_col, sales_col)
        lines.append("\nSales by category:")
        lines += [
            f"- {name}: {money(value)} ({share}% of total)"
            for name, value, share in zip(categories[category_col], categories[sales_col], categories["share_pct"])
        ]

    if date_col:
        monthly = monthly_sales(df, date_col, sales_col)
        if monthly is not None:
            lines.append("\nSales by month (most recent 24 months):")
            recent = monthly.tail(24)
            lines += [f"- {month}: {money(value)}" for month, value in zip(recent["month"], recent[sales_col])]

    return "\n".join(lines)
