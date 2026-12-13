"""Exportación de extremo a extremo con datos sintéticos."""

import io
import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import polars as pl
import pytest
from openpyxl import load_workbook

from fpb_transform.source import DataError
from fpb_transform.web.export import export

A, B = "IE00B03HD191", "ES0119199000"  # los dos están en la lista de destacados
C = "ES0000000010"
NAMES = {A: "Zeta Índice Global", B: "Alfa Internacional", C: "Medio FI"}


def weekdays(start: date, n: int) -> list[date]:
    days = (start + timedelta(days=i) for i in range(n * 2))
    return [d for d in days if d.weekday() < 5][:n]


def default_rows() -> list[tuple[str, date, float]]:
    rows = []
    for k, isin in enumerate(NAMES):
        days = weekdays(date(2024, 2, 26 + k), 10)
        rows += [(isin, d, 0.14123456789 * 1000**k * 1.01**i) for i, d in enumerate(days)]
    return rows


@pytest.fixture
def make_source(tmp_path):
    def make(rows=None, catalog=None):
        rows = rows if rows is not None else default_rows()
        source = tmp_path / "origen"
        source.mkdir()
        frame = pl.DataFrame(
            rows,
            schema={"isin": pl.String, "date": pl.Date, "total_return": pl.Float64},
            orient="row",
        )
        # Desordenada a propósito: el exportador no puede fiarse del orden.
        frame.reverse().write_delta(
            str(source / "funds_total_return"), delta_write_options={"partition_by": ["isin"]}
        )
        if catalog is None:
            catalog = []
            for isin, name in NAMES.items():
                days = [d for i, d, _ in rows if i == isin and d]
                catalog.append((isin, name, str(min(days)), str(max(days))))
        conn = sqlite3.connect(source / "metadata_funds.db")
        conn.execute("CREATE TABLE funds (isin, name, start_date, end_date)")
        conn.executemany("INSERT INTO funds VALUES (?, ?, ?, ?)", catalog)
        conn.commit()
        conn.close()
        return source

    return make


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_export_round_trip(make_source, tmp_path):
    out = tmp_path / "sitio"
    version, _ = export(make_source(), out)
    assert load(out / "version.json") == {"version": version}
    root = out / version
    assert [f["isin"] for f in load(root / "catalog.json")] == [B, C, A]  # por nombre
    assert load(root / "featured.json") == [A, B]
    assert (out / "robots.txt").is_file()

    for isin in NAMES:
        expected = [(d, v) for i, d, v in default_rows() if i == isin]
        fund = load(root / "funds" / f"{isin}.json")
        assert fund["isin"] == isin and fund["gaps"][0] == 0
        day, days = date.fromisoformat(fund["start"]), []
        for gap in fund["gaps"]:
            day += timedelta(days=gap)
            days.append(day)
        assert days == [d for d, _ in expected]  # incluye el 29 de febrero
        assert fund["tr"] == pytest.approx([v for _, v in expected], rel=5.1e-8, abs=0)


def test_version_depends_only_on_content(make_source, tmp_path):
    source, out = make_source(), tmp_path / "sitio"
    first, _ = export(source, out)
    again, _ = export(source, out)  # también comprueba que sustituye la anterior
    assert first == again


def test_template(make_source, tmp_path):
    out = tmp_path / "sitio"
    version, _ = export(make_source(), out)
    content = (out / version / "plantilla_carteras.xlsx").read_bytes()
    book = load_workbook(io.BytesIO(content))
    assert book.sheetnames == ["Carteras", "Instrucciones"]
    assert [book["Carteras"].cell(1, c).value for c in (1, 3, 5)] == [
        "Indexada global",
        "Equilibrada",
        "Cartera 3",
    ]
    assert [book["Carteras"].cell(r, 1).value for r in (3, 4)] == [A, B]


DAY = date(2024, 2, 27)


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ((A, DAY, 1.0), "fechas duplicadas"),
        ((A, date(2024, 3, 2), 1.0), "fines de semana"),
        ((A, date(2024, 3, 11), 0.0), "≤ 0"),
        ((A, date(2024, 3, 11), float("nan")), "no finitos"),
        ((A, date(2024, 3, 11), None), "nulos"),
        (("ES0000000028", DAY, 1.0), "no están en el catálogo"),
    ],
)
def test_invalid_rows_are_rejected(make_source, tmp_path, extra, message):
    out = tmp_path / "sitio"
    with pytest.raises(DataError, match=message):
        export(make_source(default_rows() + [extra]), out)
    assert not out.exists()


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (("ES0000000028", "Sin serie", "2024-01-01", "2024-01-02"), "sin serie"),
        (("../fuera", "Ruta", "2024-01-01", "2024-01-02"), "formato incorrecto"),
        ((A, NAMES[A], "2020-01-01", "2024-03-08"), "no coinciden"),
    ],
)
def test_invalid_catalog_is_rejected(make_source, tmp_path, row, message):
    with pytest.raises(DataError, match=message):
        export(make_source(catalog=[row]), tmp_path / "sitio")


def test_does_not_overwrite_other_folders(make_source, tmp_path):
    out = tmp_path / "otra"
    out.mkdir()
    (out / "importante.txt").write_text("x")
    with pytest.raises(DataError, match="no se sobrescribe"):
        export(make_source(), out)
    assert (out / "importante.txt").exists()


def test_retries_while_the_folder_is_locked(make_source, tmp_path, monkeypatch):
    """En Windows, una carpeta recién escrita puede estar bloqueada un momento."""
    source, out = make_source(), tmp_path / "sitio"
    version, _ = export(source, out)
    monkeypatch.setattr("time.sleep", lambda _: None)
    rename, failures = Path.rename, iter([PermissionError, PermissionError])

    def locked(self, target):
        if error := next(failures, None):
            raise error
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", locked)
    export(source, out)
    assert load(out / "version.json") == {"version": version}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["origen", "sitio"]


def test_keeps_the_previous_export_if_the_new_one_cannot_be_moved(
    make_source, tmp_path, monkeypatch
):
    source, out = make_source(), tmp_path / "sitio"
    version, _ = export(source, out)
    monkeypatch.setattr("time.sleep", lambda _: None)
    rename = Path.rename

    def locked(self, target):
        if self.name.endswith(".tmp"):
            raise PermissionError
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", locked)
    with pytest.raises(PermissionError):
        export(source, out)
    assert load(out / "version.json") == {"version": version}
