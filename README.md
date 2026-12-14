# Fund Portfolio Bench — transformaciones

Procesos que leen los datos de fondos (tabla Delta + SQLite) y generan otros a partir de
ellos. Cada proceso es un subcomando de `fpb-transform`.

| Proceso | Qué genera |
| ------- | ---------- |
| `web` | Los ficheros JSON que lee [fund-portfolio-bench-front](https://github.com/GuilleAbril/fund-portfolio-bench-front) |

## Uso

Requisitos: Python 3.12 y [uv](https://docs.astral.sh/uv/). Desde la raíz del repo:

```bash
uv sync                                                    # la primera vez

uv run fpb-transform web                                   # muestra: data/ -> data/web/
uv run fpb-transform web --data ../fund-portfolio-bench-data   # datos completos

uv run pytest
uv run ruff check .
```

## Carpetas de datos

`--data` elige la carpeta. De ella se lee y en ella se escribe, en una subcarpeta por proceso:

```
<carpeta>/
  metadata_funds.db      entrada: SQLite, tabla funds (isin, name, start_date, end_date)
  funds_total_return/    entrada: tabla Delta particionada por isin (isin, date, total_return)
  web/                   salida del proceso web
```

| Carpeta | Para qué |
| ------- | -------- |
| `data/` (por defecto) | Muestra de pocos fondos, para pruebas |
| `../fund-portfolio-bench-data/` | Datos completos, fuera del repo. De aquí sale lo que se publica |

- Ninguna va a git. En un clon nuevo, `data/` no existe: hay que copiar ahí una muestra con
  esa estructura. Los tests no la necesitan, usan datos sintéticos.
- La entrada nunca se modifica. `total_return` es un índice de rentabilidad total (nivel),
  no un retorno diario.

## Proceso `web`

Con todos los fondos (unos 3.300) tarda unos 20 s y genera unos 90 MB, 26 MB con gzip.

1. **Lee** el catálogo y las series.
2. **Valida:** sin nulos, valores ≤ 0, fines de semana ni fechas duplicadas, y con el catálogo
   de acuerdo con las series. Si algo falla, indica en qué fondos y no escribe nada.
3. **Escribe** en una carpeta temporal y, al terminar, la cambia por la anterior.

```
web/
  version.json                  {"version": "<v>"}
  <v>/catalog.json              fondos, ordenados por nombre
  <v>/featured.json             ISIN destacados, en orden
  <v>/funds/<ISIN>.json         {"isin", "start": "YYYY-MM-DD", "gaps": [0, 1, 3, …], "tr": […]}
  <v>/plantilla_carteras.xlsx   plantilla para importar carteras
  robots.txt, 404.html
```

- `gaps`: días naturales desde la observación anterior. Ocupa mucho menos que repetir fechas.
- `tr`: `total_return` con 8 cifras significativas (error relativo máximo de 5·10⁻⁸).
- `<v>` sale del contenido: con los mismos datos se obtiene la misma versión.

Si cambia este formato, hay que cambiar también `web/src/data/store.ts` en el front.

## Publicar los datos

Requisito: `npm install -g firebase-tools` y `firebase login`. En PowerShell, desde la raíz:

```powershell
uv run fpb-transform web --data ../fund-portfolio-bench-data
firebase deploy --only hosting --public (Resolve-Path ../fund-portfolio-bench-data/web).Path
```

Los ficheros publicados los puede descargar cualquiera. Sin `--public` da error, para no
publicar la muestra por descuido.
