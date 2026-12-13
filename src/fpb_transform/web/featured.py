"""Fondos destacados: los que se muestran por defecto en 'Fondos disponibles'.

Lista curada a mano de fondos conocidos/buscados, agrupada por categoría. Se
eligen por turnos (round-robin) entre categorías, saltando los ISIN que aún no
están en la tabla ``funds`` (aún sin datos), hasta llegar al
límite. Así sale siempre un poco de cada categoría, y cuando se cargue
un fondo más prioritario de su categoría, pasa a mostrarse automáticamente.

Para afinar la selección basta con reordenar/añadir ISINs aquí: dentro de cada
categoría, el orden es la prioridad.
"""

from __future__ import annotations

from fpb_transform.source import Fund

FEATURED_BY_CATEGORY: dict[str, list[str]] = {
    "RV indexada global / EE. UU.": [
        "IE00B03HD191",  # Vanguard Global Stock Index Fund EUR Acc
        "IE00BYX5NX33",  # Fidelity MSCI World Index Fund EUR P Acc
        "IE0032126645",  # Vanguard U.S. 500 Stock Index Fund EUR Acc
        "IE00BYX5MX67",  # Fidelity S&P 500 Index Fund EUR P Acc
        "ES0165265002",  # MyInvestor Nasdaq 100 FI
        "ES0148019005",  # Indexa RV Internacional FI
        "ES0113590006",  # Fondo Naranja Nasdaq 100 FI
        "ES0184894006",  # MyInvestor Mundo Desarrollado y Emergente FI
    ],
    "RV Europa / emergentes": [
        "IE0031786696",  # Vanguard Emerging Markets Stock Index Fund EUR Acc
        "IE0007987690",  # Vanguard European Stock Index Fund EUR Acc
        "IE00BYX5MD61",  # Fidelity MSCI Europe Index Fund EUR P Acc
        "ES0114754007",  # Bankinter Índice Europeo FI C
        "IE0008248795",  # Vanguard Eurozone Stock Index Fund EUR Acc
    ],
    "RV gestión activa / value": [
        "ES0119199000",  # Cobas Internacional FI C
        "ES0114638036",  # Bestinver Internacional FI
        "ES0112611001",  # azValor Internacional FI
        "ES0180792006",  # True Value FI
        "ES0146309002",  # Horos Value Internacional FI
        "ES0165243009",  # MyInvestor Value A FI
        "ES0165283005",  # Nao Renta Variable Europa D FI
        "ES0165185002",  # MyInvestor Dividendos A FI
    ],
    "Monetarios": [
        "ES0138045002",  # CaixaBank Monetario Rendimiento FI Estándar
        "ES0113589008",  # Fondo Naranja Monetario FI
        "FR0000989626",  # Groupama Trésorerie IC
        "FR0000447823",  # AXA Trésor Court Terme C
        "FR0000991390",  # La Française Trésorerie ISR R
    ],
    "RF corto plazo": [
        "ES0128520006",  # Renta 4 Renta Fija 6 Meses FI
        "ES0138922036",  # Gesconsult Corto Plazo A FI
        "ES0165142037",  # Mutuafondo Corto Plazo FI A
        "FR0010149120",  # Carmignac Sécurité AW EUR Acc
        "LU0080237943",  # DWS Euro Ultra Short Fixed Income Fund NC
        "FR0013346079",  # Groupama Ultra Short Term NC
        "LU1706854152",  # Amundi S.F. Diversified Short-Term Bond Select A
        "IE00BNG2T811",  # Neuberger Berman Short Duration Euro Bond EUR A Acc
    ],
    "RF largo plazo / flexible": [
        "ES0165237035",  # Mutuafondo FI A
        "ES0173319031",  # Renta 4 Renta Fija Euro I FI
        "ES0112618006",  # B&H Deuda FI
        "LU1623762843",  # Carmignac Portfolio Credit A EUR Acc
        "ES0174980005",  # Santander PB Strategic Bond FI
        "ES0138217031",  # Gesconsult Renta Fija Flexible FI A
        "LU0840158819",  # Storm Bond Fund RC EUR
    ],
    "Mixtos": [
        "ES0156572002",  # MyInvestor Cartera Permanente FI
        "ES0148181003",  # Indexa RV Mixta Internacional 75 FI
        "ES0113605002",  # Santander Gestión Global Equilibrado S FI
        "ES0172273007",  # Quality Inversión Conservadora FI
        "ES0175414012",  # Dunas Valor Equilibrado R FI
        "ES0180842009",  # Unifond Conservador A FI
    ],
    "Alternativos / retorno absoluto": [
        "ES0140794001",  # Gamma Global A FI
        "LU1694789451",  # DNCA Invest Alpha Bonds A EUR
        "LU1112771503",  # Helium Fund - Helium Selection B-EUR
        "ES0175316019",  # Dunas Valor Flexible FI R
    ],
}

DEFAULT_LIMIT = 25


def select_featured(available: dict[str, Fund], limit: int = DEFAULT_LIMIT) -> list[Fund]:
    """Hasta ``limit`` fondos destacados presentes en ``available`` (isin -> Fund).

    Round-robin entre categorías respetando la prioridad dentro de cada una.
    """
    queues = [
        [isin for isin in isins if isin in available]
        for isins in FEATURED_BY_CATEGORY.values()
    ]
    selected: list[Fund] = []
    seen: set[str] = set()
    depth = 0
    while len(selected) < limit and any(depth < len(q) for q in queues):
        for queue in queues:
            if depth < len(queue) and len(selected) < limit:
                isin = queue[depth]
                if isin not in seen:
                    seen.add(isin)
                    selected.append(available[isin])
        depth += 1
    return selected
