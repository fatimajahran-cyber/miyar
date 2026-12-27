"""Minimal printable PDF summary; dynamic text is safely normalized for PDF fonts."""

from __future__ import annotations

from io import BytesIO
import re
import unicodedata

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from .analysis import Analysis


def _pdf_safe(value: object) -> str:
    normalized = unicodedata.normalize("NFKD", str(value))
    return normalized.encode("ascii", "ignore").decode("ascii")[:180]


def create_pdf_report(analysis: Analysis, language: str = "en") -> bytes:
    """Generate an English, font-portable PDF summary from computed results."""
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=letter)
    width, height = letter
    pdf.setTitle("Miyar business data report")
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(48, height - 52, "Miyar | Business Data Summary")
    pdf.setFont("Helvetica", 9)
    pdf.drawString(48, height - 70, "Generated from the currently uploaded dataset; unavailable fields are omitted.")

    y = height - 110
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(48, y, "Computed metrics")
    y -= 22
    pdf.setFont("Helvetica", 10)
    labels = {
        "row_count": "Rows analyzed",
        "total_sales": "Recorded sales total",
        "average_sale": "Average recorded amount",
        "total_cost": "Recorded cost total",
        "gross_profit": "Sales minus recorded costs",
        "quantity_sold": "Recorded quantity total",
        "stock_total": "Recorded stock total",
        "product_count": "Distinct products",
    }
    for key, label in labels.items():
        value = analysis.metrics.get(key)
        if value is not None:
            pdf.drawString(56, y, f"{label}: {value:,.2f}")
            y -= 16
    y -= 12
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(48, y, "Evidence-based observations")
    y -= 22
    pdf.setFont("Helvetica", 9)
    for item in analysis.observations:
        for line in (item["title"] + ": " + item["text"], "Source: " + item["source"]):
            text = _pdf_safe(line)
            for segment in re.findall(r".{1,100}(?:\s|$)", text) or [text]:
                if y < 54:
                    pdf.showPage()
                    y = height - 52
                    pdf.setFont("Helvetica", 9)
                pdf.drawString(56, y, segment.strip())
                y -= 14
        y -= 6
    pdf.save()
    return output.getvalue()
