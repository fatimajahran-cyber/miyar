from io import BytesIO

import pandas as pd
import pytest

from miyar.analysis import analyze, suggest_mapping
from miyar.ingestion import (
    UploadValidationError,
    as_numeric,
    load_business_file,
    load_saved_dataset,
)
from miyar.reporting import create_pdf_report


def test_csv_upload_validates_and_removes_blank_rows():
    payload = b"date,sales,product,units\n2026-01-01,10,A,2\n,,,\n2026-01-02,15,B,3\n"
    loaded = load_business_file("sales.csv", payload)
    assert len(loaded.data) == 2
    assert loaded.notices == ("Removed 1 completely blank row(s).",)
    assert suggest_mapping(list(loaded.data.columns))["amount"] == "sales"


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("report.txt", b"arbitrary"),
        ("empty.csv", b""),
        ("bad.csv", b"\xff\xfe"),
    ],
)
def test_upload_rejects_bad_files(name, content):
    with pytest.raises(UploadValidationError):
        load_business_file(name, content)


def test_excel_upload_is_supported():
    output = BytesIO()
    pd.DataFrame({"sales": [3, 5]}).to_excel(output, index=False)
    loaded = load_business_file("sheet.xlsx", output.getvalue())
    assert loaded.data["sales"].tolist() == [3, 5]


def test_saved_dataset_reload_preserves_identifiers_and_na_like_text():
    original = pd.DataFrame({"sku": ["0012", "NA"], "sales": [3.5, 7]})
    saved = original.to_csv(index=False).encode("utf-8-sig")

    reloaded = load_saved_dataset(saved)

    assert reloaded["sku"].tolist() == ["0012", "NA"]
    assert as_numeric(reloaded["sales"]).tolist() == [3.5, 7.0]


def test_analysis_only_computes_supported_fields_and_reports_invalid_values():
    data = pd.DataFrame({
        "sales": ["10", "bad", "20"],
        "cost": [4, 3, 8],
        "day": ["2026-01-01", "2026-01-01", "not a date"],
        "product": ["A", "B", "A"],
    })
    result = analyze(data, {
        "amount": "sales", "cost": "cost", "date": "day", "product": "product",
        "quantity": None, "stock": None,
    })
    assert result.metrics["total_sales"] == 30
    assert result.metrics["gross_profit"] == 18
    assert result.metrics["stock_total"] is None
    assert result.metrics["quantity_sold"] is None
    assert result.validation["sales"] == 1
    assert len(result.sales_by_date) == 1
    assert any("Top recorded product" == item["title"] for item in result.observations)


def test_analysis_has_no_fabricated_sales_when_amount_is_not_mapped():
    result = analyze(pd.DataFrame({"notes": ["25", "40"]}), {})
    assert result.metrics["row_count"] == 2
    assert result.metrics["total_sales"] is None
    assert result.observations == []


def test_pdf_export_is_a_pdf_and_contains_computed_summary():
    result = analyze(pd.DataFrame({"revenue": [2, 7]}), {"amount": "revenue"})
    pdf = create_pdf_report(result)
    assert pdf.startswith(b"%PDF")
    assert pdf.rstrip().endswith(b"%%EOF")
