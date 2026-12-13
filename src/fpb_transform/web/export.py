"""Exporta los datos a los ficheros estáticos que lee la web. Salida::

    version.json                   {"version": "<v>"}: lo único que cambia sin cambiar de URL
    <v>/catalog.json               fondos ordenados por nombre
    <v>/featured.json              ISIN destacados, en orden
    <v>/funds/<ISIN>.json          {"isin", "start", "gaps", "tr"}
    <v>/plantilla_carteras.xlsx
    robots.txt, 404.html

``gaps`` son los días naturales desde la observación anterior (la primera, 0).
``<v>`` sale del contenido: los mismos datos dan la misma versión, y todo lo que
cuelga de ella se puede guardar en caché para siempre.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from dataclasses import asdict
from pathlib import Path

import polars as pl

from fpb_transform.source import DataError, Fund, read_funds, read_series, validate
from fpb_transform.web.featured import select_featured
from fpb_transform.web.template import build_template

STATIC = Path(__file__).resolve().parent / "static"
SIGNIFICANT_DIGITS = 8  # error relativo máximo: 5e-8


def to_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def fund_files(series: pl.DataFrame) -> dict[str, bytes]:
    """Un JSON por fondo. ``series`` ya viene ordenada por fondo y fecha."""
    grouped = series.group_by("isin", maintain_order=True).agg(
        pl.col("date").first().alias("start"),
        pl.col("date").diff().dt.total_days().fill_null(0).alias("gaps"),
        pl.col("total_return").round_sig_figs(SIGNIFICANT_DIGITS).alias("tr"),
    )
    return {
        f"funds/{isin}.json": to_json(
            {"isin": isin, "start": start.isoformat(), "gaps": gaps, "tr": values}
        )
        for isin, start, gaps, values in grouped.iter_rows()
    }


def build_files(funds: list[Fund], series: pl.DataFrame) -> tuple[str, dict[str, bytes]]:
    """Versión y contenido de cada fichero, con rutas relativas a la versión."""
    by_isin = {f.isin: f for f in funds}
    featured = select_featured(by_isin)
    files = {
        "catalog.json": to_json([asdict(f) for f in funds]),
        "featured.json": to_json([f.isin for f in featured]),
        **fund_files(series),
    }
    digest = hashlib.sha256()
    for path, content in sorted(files.items()):
        digest.update(f"{path}\0{len(content)}\0".encode() + content)

    # Fuera del hash: el .xlsx lleva dentro la hora de creación.
    examples = featured[:4]
    examples += [f for f in funds if f not in examples][: 4 - len(examples)]
    files["plantilla_carteras.xlsx"] = build_template(examples, funds)
    return digest.hexdigest()[:12], files


def _rename(source: Path, target: Path, attempts: int = 30) -> None:
    """Renombra una carpeta. En Windows, el antivirus o el editor pueden bloquear
    durante unos segundos una carpeta recién escrita: se reintenta."""
    for attempt in range(1, attempts + 1):
        try:
            source.rename(target)
            return
        except PermissionError:
            if attempt == attempts:
                raise
            time.sleep(0.5)


def write_site(out: Path, version: str, files: dict[str, bytes]) -> None:
    """Escribe en una carpeta temporal y la cambia por la anterior al terminar.

    La anterior no se borra hasta que la nueva está en su sitio.
    """
    if out.exists() and any(out.iterdir()) and not (out / "version.json").is_file():
        raise DataError(f"{out} no parece una exportación anterior: no se sobrescribe")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(STATIC, tmp)
    (tmp / version / "funds").mkdir(parents=True)
    for path, content in files.items():
        (tmp / version / path).write_bytes(content)
    (tmp / "version.json").write_bytes(to_json({"version": version}))
    old = out.with_name(out.name + ".old")
    shutil.rmtree(old, ignore_errors=True)
    if out.exists():
        _rename(out, old)
    try:
        _rename(tmp, out)
    except OSError:
        if old.exists():
            _rename(old, out)
        raise
    shutil.rmtree(old, ignore_errors=True)


def export(source: Path, out: Path) -> tuple[str, dict[str, bytes]]:
    funds = read_funds(source)
    series = read_series(source)
    validate(funds, series)
    version, files = build_files(funds, series)
    write_site(out, version, files)
    return version, files
