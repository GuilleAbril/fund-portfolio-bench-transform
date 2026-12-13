"""Comando ``fpb-transform``: un subcomando por proceso.

Cada proceso lee los datos de la carpeta ``--data`` y escribe en una subcarpeta suya.
"""

from __future__ import annotations

import argparse
import gzip
import sys
from pathlib import Path

from fpb_transform.source import DataError
from fpb_transform.web.export import export

ROOT = Path(__file__).resolve().parents[2]


def run_web(args: argparse.Namespace) -> None:
    out = args.data / "web"
    version, files = export(args.data, out)
    raw = sum(map(len, files.values()))
    packed = sum(len(gzip.compress(content)) for content in files.values())
    count = sum(path.startswith("funds/") for path in files)
    print(f"{count} fondos en {out} (versión {version})")
    print(f"{raw / 1e6:.1f} MB, {packed / 1e6:.1f} MB con gzip")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):  # consola de Windows en cp1252
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--data",
        type=Path,
        default=ROOT / "data",
        help="carpeta con metadata_funds.db y funds_total_return/ (por defecto, la muestra data/)",
    )
    parser = argparse.ArgumentParser(
        prog="fpb-transform", description="Transformaciones de los datos de fondos."
    )
    commands = parser.add_subparsers(required=True, metavar="proceso")
    web = commands.add_parser("web", parents=[common], help="ficheros estáticos para la web")
    web.set_defaults(run=run_web)

    args = parser.parse_args()
    try:
        args.run(args)
    except DataError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0
