"""Base común de la ruleta americana de GTAHUB: casillas, orden del cilindro, apuestas y carga de giros.

Codificación de casillas: 0..36 tal cual y el doble cero (00) como 37.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATOS = ROOT / "datos"
N = 38
DOBLE_CERO = 37

# Orden del cilindro americano en sentido horario (supuesto: no se ha visto el cilindro de GTAHUB por dentro).
ORDEN_CILINDRO = [0, 28, 9, 26, 30, 11, 7, 20, 32, 17, 5, 22, 34, 15, 3, 24, 36, 13, 1,
                  37, 27, 10, 25, 29, 12, 8, 19, 31, 18, 6, 21, 33, 16, 4, 23, 35, 14, 2]
ROJOS = frozenset({1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36})

# Apuestas: nombre -> (casillas cubiertas, pago neto por unidad). Todas tienen EV -2/38 salvo la de cinco números.
APUESTAS = {
    "pleno-10": ({10}, 35),
    "caballo-2-5": ({2, 5}, 17),
    "caballo-7-8": ({7, 8}, 17),
    "calle-1-2-3": ({1, 2, 3}, 11),
    "cuadro-1-2-4-5": ({1, 2, 4, 5}, 8),
    "cinco-0-00-1-2-3": ({0, 37, 1, 2, 3}, 6),
    "linea-1-6": (set(range(1, 7)), 5),
    "docena-1": (set(range(1, 13)), 2),
    "columna-1": (set(range(1, 37, 3)), 2),
    "rojo": (set(ROJOS), 1),
    "par": ({n for n in range(1, 37) if n % 2 == 0}, 1),
}
# Con la entrada automática el marcador solo llega a estas (pasos desde el centro): FINDINGS.md R3.
ALCANZABLES = {"caballo-2-5": 0, "caballo-7-8": 1, "pleno-10": 2}


def casilla(texto):
    """'00' -> 37, '0'..'36' -> int. Lanza ValueError si no es una casilla."""
    t = str(texto).strip()
    if t == "00":
        return DOBLE_CERO
    n = int(t)
    if not 0 <= n <= 36:
        raise ValueError(t)
    return n


def nombre(n):
    return "00" if n == DOBLE_CERO else str(n)


def ev(apuesta):
    cubre, pago = APUESTAS[apuesta]
    return (len(cubre) * pago - (N - len(cubre))) / N


def cargar_giros(historial=True):
    """Giros observados, en orden: dicts con ts, mesa, n (0..37) y fuente.

    Fuentes: datos/HANDS.csv (filas de ruleta, 'sale N') y datos/GIROS.csv (fase 3) si existe.
    historial=False descarta los números leídos del panel de historial (fuente 'historial').
    """
    giros = []
    with (DATOS / "HANDS.csv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            m = re.search(r"sale (00|\d+)", r["dealer_visible"]) if r["game"] == "ruleta" else None
            if m:
                giros.append(dict(ts=r["timestamp"], mesa=r["table"], n=casilla(m.group(1)), fuente="apuesta"))
    f = DATOS / "GIROS.csv"
    if f.exists():
        with f.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if historial or r.get("fuente", "apuesta") != "historial":
                    giros.append(dict(ts=r["timestamp"], mesa=r["mesa"], n=casilla(r["numero"]), fuente=r.get("fuente", "apuesta")))
    return giros


def _selftest():
    assert sorted(ORDEN_CILINDRO) == list(range(N))
    assert all(abs(ev(a) + 2 / 38) < 1e-12 for a in APUESTAS if not a.startswith("cinco"))
    assert abs(ev("cinco-0-00-1-2-3") + 3 / 38) < 1e-12
    assert casilla("00") == 37 and nombre(37) == "00" and casilla(" 7 ") == 7
    g = cargar_giros()
    assert len(g) >= 30 and all(0 <= x["n"] < N for x in g)
    return len(g)


if __name__ == "__main__":
    print("ok, giros cargados:", _selftest())
