"""Plantilla .xlsx para importar carteras."""

from __future__ import annotations

import io
import unicodedata
from collections import Counter

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from fpb_transform.source import Fund

MAX_PORTFOLIOS = 5  # = carteras de la pestaña "Comparar carteras"

# Mismos colores que las carteras de la web.
PORTFOLIO_COLORS = ["4878B8", "3D7A5A", "A07838", "944040", "685098"]


def _norm(text: str) -> str:
    """Minúsculas, sin tildes y con espacios simples (para comparar nombres)."""
    decomposed = unicodedata.normalize("NFKD", text)
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(plain.lower().split())


_INSTRUCTIONS = [
    "Cómo rellenar la plantilla",
    "",
    "• Cada cartera ocupa 2 columnas: fondo y peso. Hasta 5 carteras, una al lado de otra.",
    "• Fila 1: nombre de la cartera. Fila 2 (opcional): cabecera «Fondo | Peso %».",
    "• Fondo: ISIN (recomendado) o nombre exacto tal como aparece en «Fondos disponibles».",
    "• Peso en %: por ejemplo 30 o 30,5 (también vale una celda con formato de porcentaje).",
    "• Los pesos de cada cartera deben sumar 100 %.",
    "• Solo se lee la primera hoja. Puedes subir este archivo (.xlsx), un .csv, "
    "o copiar las celdas y pegarlas en la web.",
    "• Lo que no se pueda leer se deja vacío en la web, con un aviso para completarlo a mano.",
]


def build_template(examples: list[Fund], funds: list[Fund]) -> bytes:
    """Plantilla .xlsx con 5 carteras; las 2 primeras con fondos de ejemplo del catálogo."""
    names = Counter(_norm(f.name) for f in funds)
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.title = "Carteras"

    weights_by_count: dict[int, list[float]] = {0: [], 1: [100], 2: [70, 30], 3: [40, 30, 30]}
    first = examples[:2]
    second = examples[:1] + examples[2:4]
    first_refs = [f.isin for f in first]
    # En la segunda cartera, el segundo fondo va por nombre para mostrar que también vale.
    second_refs = [
        f.name if k == 1 and names[_norm(f.name)] == 1 else f.isin for k, f in enumerate(second)
    ]
    blocks: list[tuple[str, list[tuple[str, float]]]] = [
        ("Indexada global", list(zip(first_refs, weights_by_count[len(first)], strict=True))),
        ("Equilibrada", list(zip(second_refs, weights_by_count[len(second)], strict=True))),
    ]
    blocks += [(f"Cartera {i + 1}", []) for i in range(len(blocks), MAX_PORTFOLIOS)]

    sub_font = Font(italic=True, color="666666")
    for b, (name, holdings) in enumerate(blocks):
        col = 1 + 2 * b
        head = sheet.cell(row=1, column=col, value=name)
        head.font = Font(bold=True, color="FFFFFF")
        head.fill = PatternFill("solid", fgColor=PORTFOLIO_COLORS[b])
        head.alignment = Alignment(horizontal="center")
        sheet.merge_cells(start_row=1, start_column=col, end_row=1, end_column=col + 1)
        sheet.cell(row=2, column=col, value="Fondo (ISIN o nombre)").font = sub_font
        sheet.cell(row=2, column=col + 1, value="Peso %").font = sub_font
        for r, (fund_ref, weight) in enumerate(holdings, start=3):
            sheet.cell(row=r, column=col, value=fund_ref)
            sheet.cell(row=r, column=col + 1, value=weight)
        sheet.column_dimensions[get_column_letter(col)].width = 34
        sheet.column_dimensions[get_column_letter(col + 1)].width = 9
    sheet.freeze_panes = "A3"

    help_sheet = workbook.create_sheet("Instrucciones")
    for r, line in enumerate(_INSTRUCTIONS, start=1):
        help_sheet.cell(row=r, column=1, value=line)
    help_sheet["A1"].font = Font(bold=True, size=13)
    help_sheet.column_dimensions["A"].width = 100

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
