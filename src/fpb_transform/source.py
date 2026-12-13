"""Lectura (solo lectura) y validación de los datos de entrada."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import polars as pl

DB_NAME = "metadata_funds.db"
DELTA_NAME = "funds_total_return"

# El ISIN acaba siendo un nombre de fichero: formato estricto.
_ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")


class DataError(ValueError):
    """Los datos de entrada no cumplen el contrato: no se exporta nada."""


@dataclass(frozen=True)
class Fund:
    isin: str
    name: str
    start_date: str
    end_date: str


def read_funds(source: Path) -> list[Fund]:
    """Catálogo ordenado por nombre."""
    path = source / DB_NAME
    if not path.is_file():
        raise DataError(f"No existe {path}")
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as conn:
        rows = conn.execute(
            "SELECT isin, name, start_date, end_date FROM funds ORDER BY name, isin"
        ).fetchall()
    return [Fund(*row) for row in rows]


def read_series(source: Path) -> pl.DataFrame:
    """Series ``(isin, date, total_return)`` ordenadas por fondo y fecha."""
    path = source / DELTA_NAME
    if not path.is_dir():
        raise DataError(f"No existe {path}")
    return (
        pl.scan_delta(str(path))
        .select("isin", "date", pl.col("total_return").cast(pl.Float64))
        .sort("isin", "date")
        .collect()
    )


def validate(funds: list[Fund], series: pl.DataFrame) -> None:
    """Comprueba el contrato de datos. Lanza ``DataError`` con todos los problemas."""
    problems: list[str] = []

    def check(label: str, bad: list[str]) -> None:
        if bad:
            extra = "…" if len(bad) > 5 else ""
            problems.append(f"{label}: {len(bad)} ({', '.join(bad[:5])}{extra})")

    def check_rows(label: str, condition: pl.Expr) -> None:
        check(label, series.filter(condition)["isin"].unique().sort().cast(pl.String).to_list())

    if not funds:
        problems.append("el catálogo está vacío")
    check("ISIN con formato incorrecto", [f.isin for f in funds if not _ISIN.fullmatch(f.isin)])
    check("fondos sin nombre", [f.isin for f in funds if not (f.name or "").strip()])

    value, day = pl.col("total_return"), pl.col("date")
    check_rows("fondos con nulos", value.is_null() | day.is_null())
    check_rows("fondos con valores no finitos o ≤ 0", ~value.is_finite() | (value <= 0))
    check_rows("fondos con fines de semana", day.dt.weekday() > 5)
    check_rows("fondos con fechas duplicadas", pl.struct("isin", "date").is_duplicated())

    ranges = {
        isin: (str(first), str(last))
        for isin, first, last in series.group_by("isin")
        .agg(day.min().alias("first"), day.max().alias("last"))
        .iter_rows()
    }
    known = {f.isin for f in funds}
    check("fondos del catálogo sin serie", [f.isin for f in funds if f.isin not in ranges])
    check("series que no están en el catálogo", sorted(set(ranges) - known, key=str))
    check(
        "fondos cuyas fechas del catálogo no coinciden con su serie",
        [
            f.isin
            for f in funds
            if f.isin in ranges and ranges[f.isin] != (f.start_date, f.end_date)
        ],
    )
    if problems:
        raise DataError("Los datos no son válidos:\n- " + "\n- ".join(problems))
