# Fund Portfolio Bench — transformaciones

Uso, carpetas de datos y formato de salida: `README.md`.

## Reglas

- Repo **público**: nada de datos, secretos, rutas personales ni cómo se obtienen los datos.
  Aquí solo se conoce el contrato de entrada (tabla `funds` + Delta).
- La Delta y el SQLite son de solo lectura. Cada proceso escribe solo en su subcarpeta de `--data`.
- Solo rama `main`. Commit, push y publicar, únicamente si el usuario lo pide.
- Documentación en español y corta; el detalle, en `notas/` (gitignored).

## Estructura

```
src/fpb_transform/
  cli.py            Comando fpb-transform: un subcomando por proceso
  source.py         Lectura y validación de la entrada, común a todos los procesos
  web/export.py     Proceso web: ficheros, versión y escritura en disco
  web/featured.py   Fondos destacados por categoría (orden = prioridad)
  web/template.py   Plantilla .xlsx para importar carteras
  web/static/       robots.txt y 404.html, se copian tal cual
tests/              Datos sintéticos
```

- **Proceso nuevo** = subpaquete en `src/fpb_transform/` + subcomando en `cli.py` + fila en la
  tabla del README.
- `featured.py` y `template.py` vienen de `fund-portfolio-bench` (`data/featured.py` y
  `services/portfolio_import.py`): si cambian en un sitio, revisar el otro.
- En Windows, el antivirus o el editor bloquean unos segundos las carpetas recién escritas: por
  eso `_rename` reintenta.

## Estado (2026-12-15)

- [x] Proceso `web`, comprobado fila a fila contra la Delta completa (3.346 fondos).
- [x] `firebase.json` del sitio de datos (`fund-portfolio-bench-datos`): CORS abierto (`*`) para que
      la web cargue en `web.app` y en `fundportfoliobench.com` (en uso desde el 2026-12-15),
      `version.json` sin caché y `<v>/**` una semana (las cabeceras también van en los 404).
- [x] Datos publicados (2026-12-14, 3.346 fondos); el usuario confirmó que se pueden difundir.
      Se actualizan a mano desde el PC: README, *Publicar los datos*.
- [ ] Métricas de todos los fondos (rankings, filtros), cada dos semanas o cada mes: idea, sin
      empezar. Solo si el usuario lo pide.
