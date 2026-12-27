"""Analysis functions whose results are strictly derived from mapped input data."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from .ingestion import as_numeric

ROLES = ("date", "amount", "product", "quantity", "cost", "stock")


@dataclass
class Analysis:
    metrics: dict[str, Optional[float]]
    observations: list[dict[str, str]]
    sales_by_date: pd.DataFrame
    sales_by_product: pd.DataFrame
    validation: dict[str, int]


def analyze(data: pd.DataFrame, mapping: dict[str, Optional[str]]) -> Analysis:
    """Compute only supported metrics; amount/cost are row-level totals."""
    metrics: dict[str, Optional[float]] = {
        "row_count": float(len(data)),
        "total_sales": None,
        "average_sale": None,
        "total_cost": None,
        "gross_profit": None,
        "quantity_sold": None,
        "stock_total": None,
        "product_count": None,
    }
    validation: dict[str, int] = {}
    observations: list[dict[str, str]] = []
    work = data.copy()
    amount_col = mapping.get("amount")
    quantity_col = mapping.get("quantity")
    cost_col = mapping.get("cost")
    stock_col = mapping.get("stock")
    product_col = mapping.get("product")
    date_col = mapping.get("date")

    amount = _mapped_numeric(work, amount_col, validation)
    if amount is not None:
        valid = amount.dropna()
        if not valid.empty:
            metrics["total_sales"] = float(valid.sum())
            metrics["average_sale"] = float(valid.mean())
            observations.append({
                "title": "Recorded sales",
                "text": f"Sales total {valid.sum():,.2f} across {len(valid):,} rows with valid amounts.",
                "source": f"Column: {amount_col}; {len(valid):,} valid rows.",
            })

    cost = _mapped_numeric(work, cost_col, validation)
    if cost is not None:
        cost_valid = cost.dropna()
        if not cost_valid.empty:
            metrics["total_cost"] = float(cost_valid.sum())
            if amount is not None:
                paired = pd.DataFrame({"amount": amount, "cost": cost}).dropna()
                if not paired.empty:
                    metrics["gross_profit"] = float((paired["amount"] - paired["cost"]).sum())
                    observations.append({
                        "title": "Recorded gross difference",
                        "text": f"Sales minus recorded costs is {metrics['gross_profit']:,.2f} across {len(paired):,} paired rows.",
                        "source": f"Columns: {amount_col} and {cost_col}; row-level amounts.",
                    })

    quantity = _mapped_numeric(work, quantity_col, validation)
    if quantity is not None and quantity.notna().any():
        metrics["quantity_sold"] = float(quantity.sum())
    stock = _mapped_numeric(work, stock_col, validation)
    if stock is not None and stock.notna().any():
        metrics["stock_total"] = float(stock.sum())

    if product_col and product_col in work:
        products = work[product_col].dropna().astype(str).str.strip()
        products = products[products.ne("")]
        if not products.empty:
            metrics["product_count"] = float(products.nunique())

    sales_by_date = pd.DataFrame(columns=["date", "sales"])
    if amount is not None and date_col and date_col in work:
        dates = pd.to_datetime(work[date_col], errors="coerce")
        date_sales = pd.DataFrame({"date": dates, "sales": amount}).dropna()
        if not date_sales.empty:
            sales_by_date = (
                date_sales.groupby(date_sales["date"].dt.date, as_index=False)["sales"]
                .sum()
                .rename(columns={"date": "date"})
                .sort_values("date")
            )
            highest = sales_by_date.loc[sales_by_date["sales"].idxmax()]
            observations.append({
                "title": "Highest recorded sales date",
                "text": f"{highest['date']} has the largest daily total ({highest['sales']:,.2f}) in this file.",
                "source": f"Columns: {date_col} and {amount_col}; {len(date_sales):,} valid dated rows.",
            })

    sales_by_product = pd.DataFrame(columns=["product", "sales"])
    if amount is not None and product_col and product_col in work:
        product_sales = pd.DataFrame({
            "product": work[product_col].astype("string"),
            "sales": amount,
        }).dropna()
        if not product_sales.empty:
            sales_by_product = (
                product_sales.groupby("product", as_index=False)["sales"]
                .sum()
                .sort_values("sales", ascending=False)
            )
            top = sales_by_product.iloc[0]
            observations.append({
                "title": "Top recorded product",
                "text": f"{top['product']} has the highest summed sales ({top['sales']:,.2f}) in this file.",
                "source": f"Columns: {product_col} and {amount_col}; {len(product_sales):,} valid rows.",
            })

    return Analysis(metrics, observations, sales_by_date, sales_by_product, validation)


def _mapped_numeric(
    data: pd.DataFrame, column: Optional[str], validation: dict[str, int]
) -> Optional[pd.Series]:
    if not column or column not in data:
        return None
    numeric = as_numeric(data[column])
    invalid = int((data[column].notna() & numeric.isna()).sum())
    if invalid:
        validation[column] = invalid
    return numeric


def suggest_mapping(columns: list[str]) -> dict[str, Optional[str]]:
    """Conservative header hints; all mappings remain visible/editable."""
    synonyms = {
        "date": ("date", "day", "التاريخ", "تاريخ"),
        "amount": ("sales", "revenue", "amount", "الإيراد", "المبيعات"),
        "product": ("product", "item", "sku", "الصنف", "المنتج"),
        "quantity": ("quantity", "qty", "units", "الكمية"),
        "cost": ("total cost", "cost amount", "total expense", "إجمالي التكلفة", "إجمالي المصروف"),
        "stock": ("stock", "inventory", "on hand", "المخزون", "الرصيد"),
    }
    found: dict[str, Optional[str]] = {}
    for role, terms in synonyms.items():
        found[role] = next(
            (column for column in columns if any(term in column.casefold() for term in terms)),
            None,
        )
    return found
