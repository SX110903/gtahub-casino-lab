"""Batería de pruebas de aleatoriedad de la ruleta de GTAHUB y análisis de potencia para la fase 3.

Hipótesis nula de todas las pruebas: giros independientes y uniformes en las 38 casillas.
Los p-valores salen por Monte Carlo con semilla fija: se simulan giros uniformes con la misma estructura
que los datos (mesas, horas y tramos seguidos), así valen igual con 30 giros que con 5.000 y no dependen
de aproximaciones asintóticas. La batería (BATERIA) queda fijada antes de los datos de la fase 3 y se
corrige entera con Holm. Además de las pruebas clásicas lleva tres que miden sesgos que una apuesta podría
aprovechar: casilla más frecuente, frecuencia de las chances simples y sector del cilindro.
Es la familia secundaria del protocolo. La primaria está en lab.registro_ruleta: binomial exacta de una cola sobre
los aciertos del 10, de 2/5 y de 7/8, y por abajo sobre la casilla apostada, con Holm sobre esas 4 pruebas.

Regla y límites del protocolo (PROTOCOLO_FASE3.md; α, puntos de control, ficha y segundos por giro se leen de
lab.registro_ruleta): una prueba cuenta solo con p Holm < α = 1 %, y la fase acaba a los 1.000 giros. Con la
entrada automática solo se apuesta a lo que hay en ruleta_base.ALCANZABLES (pleno al 10, caballos 2/5 y 7/8):
un sesgo solo sirve si cae ahí.

Interpretaciones fijadas: «sesgo rojo/negro de 1 %» = +1 punto en P(rojo); «sector con sesgo de 10 %» =
un arco de 9 casillas que sale 1,10 veces lo normal.

Uso: python -m lab.rng_tests
"""
import math
import time
from datetime import datetime, timedelta
from statistics import NormalDist

import numpy as np

from lab.meta import ruina
from lab.registro_ruleta import ALFA, ALFA_REPLICA, CONTROLES, FICHA as APUESTA, PRIMARIA, SEG_GIRO
from lab.ruleta_base import ALCANZABLES, APUESTAS, DOBLE_CERO, N, ORDEN_CILINDRO, ROJOS, cargar_giros, hora

HUECO_MAX = 75   # s: giros de la misma mesa más separados se tratan como tramos distintos (un giro dura ~40 s)
LAGS = range(1, 11)
TOL_S = 2        # s de margen en la prueba del segundo del minuto (retraso desconocido al anotar la hora)
SECTOR = 9       # casillas seguidas del cilindro en la prueba de sector (~1/4 de rueda)
BORDES_HUECO = np.array([1, 6, 16, 39, 77])  # huecos de 1-5, 6-15, 16-38, 39-76 y 77 o más giros
SEMILLA = 2026
SALDO_F3, FIN_F3 = 500_000, max(CONTROLES)   # fichas de prueba; la fase 3 acaba a los 1.000 giros (protocolo, 6.5)
POTENCIA = 0.8
M_PRIMARIA = len(PRIMARIA)  # pruebas de la familia primaria (10, 2/5 y 7/8 por arriba; la apostada por abajo)
RHOS = (0.05, 0.1)
CELDAS = 5e7     # tope de casillas simuladas por batería con muchos giros (~20 s)
CASA = 2 / N     # ventaja de la casa de toda apuesta salvo la de cinco números
Z, FI = NormalDist().inv_cdf, NormalDist().cdf

_c = np.arange(N)
_cero = (_c == 0) | (_c == DOBLE_CERO)
# casilla -> 1 (sí) / 0 (no) / -1 (0 y 00, fuera de la apuesta)
ROJO, PAR, ALTO = (np.where(_cero, -1, s.astype(int)) for s in (np.isin(_c, list(ROJOS)), _c % 2 == 0, _c >= 19))
DOCENA = np.where(_cero, -1, (_c - 1) // 12)
COLUMNA = np.where(_cero, -1, (_c - 1) % 3)
POS = np.argsort(ORDEN_CILINDRO)  # casilla -> posición en el cilindro
COS, SEN = np.cos(2 * np.pi * _c / N), np.sin(2 * np.pi * _c / N)


def es(x, d=0):
    """Número con formato español: 12.345,6."""
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _g(x):
    """Número pequeño con dos cifras significativas y coma: 4,5e-04."""
    return f"{x:.2g}".replace(".", ",")


# ---------------------------------------------------------------- datos

def preparar(giros):
    """Giros ordenados por hora y todo lo que las pruebas necesitan y no depende del resultado."""
    t = [hora(r["ts"]).timestamp() for r in giros]   # una hora sin desfase se lee como +01:00 (ruleta_base.hora)
    orden = sorted(range(len(giros)), key=t.__getitem__)
    g, t = [giros[i] for i in orden], np.array([t[i] for i in orden])
    n = len(g)
    x = np.array([r["n"] for r in g], np.int16)
    nombres = sorted({r["mesa"] for r in g})
    mesa = np.array([nombres.index(r["mesa"]) for r in g], np.int64)
    nuevo = np.ones(n, bool)
    nuevo[1:] = (mesa[1:] != mesa[:-1]) | (np.diff(t) > HUECO_MAX)
    seg = np.cumsum(nuevo) - 1
    inicios = np.flatnonzero(nuevo)
    fin = np.append(inicios[1:], n)[seg]
    pares = {k: (a, a + k) for k in LAGS for a in [np.flatnonzero(seg[:-k] == seg[k:])]}
    # Huecos esperados por tramo: desde cada giro, la misma casilla vuelve a los g giros con prob. q^(g-1)/38,
    # cortado al final del tramo. No depende de qué casilla sale, así que es exacto con cualquier dato.
    q, quedan = 1 - 1 / N, fin - 1 - np.arange(n)
    hasta = np.minimum(np.append(BORDES_HUECO[1:] - 1, n)[None, :], quedan[:, None])
    e_huecos = np.where(quedan[:, None] >= BORDES_HUECO, q ** (BORDES_HUECO - 1) - q ** hasta, 0).sum(0)
    seg_min = t.astype(np.int64) % 60
    ns = np.bincount(seg_min, minlength=60)
    e_col = ((ns * (ns - 1) / 2).sum() + sum((ns * np.roll(ns, -k)).sum() for k in range(1, TOL_S + 1))) / N
    a1, c1 = pares[1]
    rango_dt = np.argsort(np.argsort(t[c1] - t[a1], kind="stable"), kind="stable").astype(float)
    return dict(x=x, t=t, mesa=mesa, n_mesas=len(nombres), seg=seg, inicios=inicios, inicio=inicios[seg],
                pares=pares, e_huecos=e_huecos, seg_min=seg_min, e_col=e_col, rango_dt=rango_dt - rango_dt.mean(),
                por_mesa={nm: int((mesa == i).sum()) for i, nm in enumerate(nombres)})


def _sinteticos(x, t=None, mesa="sim"):
    """Giros inventados con la forma de cargar_giros: uno cada 41 s (un solo tramo) salvo que se den las horas t."""
    t0 = datetime(2026, 12, 21, 12)
    t = np.arange(len(x)) * 41 if t is None else t
    return [dict(ts=(t0 + timedelta(seconds=int(s))).isoformat(), mesa=mesa, n=int(v), fuente="sim") for v, s in zip(x, t)]


def contar(C, k, mascara=None):
    """Recuento por fila de los códigos 0..k-1 de C (b, n) -> (b, k)."""
    b = C.shape[0]
    C = C.astype(np.int64) + (np.arange(b, dtype=np.int64) * k)[:, None]
    return np.bincount(C.ravel() if mascara is None else C[mascara], minlength=b * k).reshape(b, k)


def _chi2_tabla(C):
    """χ² de independencia de cada tabla de contingencia de C (b, filas, columnas)."""
    C = C.astype(float)
    E = C.sum(2, keepdims=True) * C.sum(1, keepdims=True) / np.maximum(C.sum((1, 2), keepdims=True), 1)
    return np.divide((C - E) ** 2, E, out=np.zeros_like(E), where=E > 0).sum((1, 2))


def _acf(X, d, lags=LAGS):
    """Autocorrelación de la casilla en cada lag, solo con pares del mismo tramo: (r por fila, nº de pares)."""
    V = X.astype(float)
    V -= V.mean(1, keepdims=True)
    den = (V * V).mean(1)
    den[den == 0] = 1
    for k in lags:
        a, c = d["pares"][k]
        if len(a):
            yield (V[:, a] * V[:, c]).mean(1) / den, len(a)


def _saltos(X, d, k=1):
    """Salto en el cilindro (0..37, sentido horario) entre cada giro y el de k giros después."""
    a, c = d["pares"][k]
    P = POS[X]
    return (P[:, c] - P[:, a]) % N


# ---------------------------------------------------------------- pruebas: X (b, n) -> estadístico (b,), mayor = más raro

def t_uniformidad(X, d):
    E = X.shape[1] / N
    return ((contar(X, N) - E) ** 2).sum(1) / E


def t_maximo(X, d):
    return contar(X, N).max(1)


def _frecuencia(lut):
    def t(X, d):
        v = lut[X]
        si, nz = (v == 1).sum(1), (v >= 0).sum(1)
        return np.abs(si - nz / 2) / np.sqrt(np.maximum(nz, 1) / 4)
    return t


def _rachas(lut):
    """Wald-Wolfowitz por tramo, condicionado a cuántos hay de cada lado. 0 y 00 se quitan (no cortan la racha)."""
    def t(X, d):
        v = lut[X]
        b, n = v.shape
        valido = v >= 0
        ult = np.maximum.accumulate(np.where(valido, np.arange(n), -1), axis=1)
        prev = np.concatenate([np.full((b, 1), -1), ult[:, :-1]], 1)  # último válido antes de cada giro
        ok = valido & (prev >= d["inicio"])
        cambios = (ok & (np.take_along_axis(v, np.maximum(prev, 0), 1) != v)).sum(1)
        n1 = np.add.reduceat((v == 1).astype(float), d["inicios"], axis=1)
        n0 = np.add.reduceat((v == 0).astype(float), d["inicios"], axis=1)
        m = n1 + n0
        mu = (2 * n1 * n0 / np.maximum(m, 1)).sum(1)
        var = np.where(m > 1, 2 * n1 * n0 * (2 * n1 * n0 - m) / np.maximum(m * m * (m - 1), 1), 0).sum(1)
        return np.where(var > 0, np.abs(cambios - mu) / np.sqrt(np.where(var > 0, var, 1)), 0)
    return t


def t_lag1(X, d):
    return sum((np.abs(r) * math.sqrt(M) for r, M in _acf(X, d, (1,))), np.zeros(len(X)))


def t_ljung(X, d):
    return sum((M * r * r for r, M in _acf(X, d)), np.zeros(len(X)))


def t_cilindro_q(X, d):
    """Versión circular: para cada lag, (2/M)·|Σ e^(iθ)| ² del salto en el cilindro; ~χ²(2) por lag."""
    out = np.zeros(len(X))
    for k in LAGS:
        s = _saltos(X, d, k)
        if s.shape[1]:
            out += 2 * (COS[s].sum(1) ** 2 + SEN[s].sum(1) ** 2) / s.shape[1]
    return out


def _transicion(lut, k):
    def t(X, d):
        a, c = d["pares"][1]
        A, C = lut[X[:, a]], lut[X[:, c]]
        return _chi2_tabla(contar(A * k + C, k * k, (A >= 0) & (C >= 0)).reshape(-1, k, k))
    return t


def t_huecos(X, d):
    b, n = X.shape
    clave = np.sort(X.astype(np.int64) * n + np.arange(n), axis=1)  # agrupa por casilla, en orden de tiempo
    cas, pos = clave // n, clave % n
    ok = (cas[:, 1:] == cas[:, :-1]) & (d["seg"][pos[:, 1:]] == d["seg"][pos[:, :-1]])
    tramo = np.searchsorted(BORDES_HUECO, pos[:, 1:] - pos[:, :-1], side="right") - 1
    O, E = contar(tramo, len(BORDES_HUECO), ok), d["e_huecos"]
    v = E > 0
    return ((O[:, v] - E[v]) ** 2 / E[v]).sum(1)


def t_repeticion(X, d):
    s = _saltos(X, d)
    return np.abs((s == 0).sum(1) - s.shape[1] / N)


def t_vecinos(X, d):
    s = _saltos(X, d)
    return np.abs(((s <= 2) | (s >= N - 2)).sum(1) - s.shape[1] * 5 / N)


def t_salto(X, d):
    s = _saltos(X, d)
    E = max(s.shape[1], 1) / N
    return ((contar(s, N) - E) ** 2).sum(1) / E if s.shape[1] else np.zeros(len(X))


def t_sector(X, d):
    c = contar(X, N)[:, ORDEN_CILINDRO]
    c = np.concatenate([np.zeros((len(c), 1), np.int64), c, c[:, :SECTOR - 1]], 1).cumsum(1)
    return (c[:, SECTOR:] - c[:, :-SECTOR]).max(1)


def t_mesas(X, d):
    T = d["n_mesas"]
    return _chi2_tabla(contar(d["mesa"] * N + X, T * N).reshape(-1, T, N)) if T > 1 else np.zeros(len(X))


def t_segundo(X, d):
    """Pares de giros con el mismo segundo del minuto (±TOL_S) y la misma casilla, menos los esperados."""
    C = contar(d["seg_min"] * N + X, 60 * N).reshape(-1, 60, N)
    col = (C * (C - 1) // 2).sum((1, 2))
    for k in range(1, TOL_S + 1):
        col = col + (C * np.roll(C, -k, axis=1)).sum((1, 2))
    return col - d["e_col"]


def t_intervalo(X, d):
    """|correlación| entre los segundos desde el giro anterior (en rangos) y la casilla, ×√M."""
    c, r = d["pares"][1][1], d["rango_dt"]
    if len(c) < 3:
        return np.zeros(len(X))
    V = X[:, c].astype(float)
    V -= V.mean(1, keepdims=True)
    den = np.sqrt((V * V).sum(1) * (r @ r))
    return np.abs(V @ r) / np.where(den > 0, den, 1) * math.sqrt(len(c))


BATERIA = [
    ("uniformidad χ² (38 casillas)", t_uniformidad),
    ("casilla más frecuente", t_maximo),
    ("frecuencia rojo/negro", _frecuencia(ROJO)),
    ("frecuencia par/impar", _frecuencia(PAR)),
    ("frecuencia alto/bajo", _frecuencia(ALTO)),
    ("rachas rojo/negro", _rachas(ROJO)),
    ("rachas par/impar", _rachas(PAR)),
    ("rachas alto/bajo", _rachas(ALTO)),
    ("correlación serial lag 1 (casilla)", t_lag1),
    ("Ljung-Box lags 1-10 (casilla)", t_ljung),
    ("serial circular lags 1-10 (cilindro)", t_cilindro_q),
    ("transición docenas", _transicion(DOCENA, 3)),
    ("transición columnas", _transicion(COLUMNA, 3)),
    ("transición rojo/negro", _transicion(ROJO, 2)),
    ("huecos entre apariciones", t_huecos),
    ("repetición inmediata", t_repeticion),
    ("vecinos en el cilindro (±2)", t_vecinos),
    ("salto en el cilindro χ²", t_salto),
    (f"sector de {SECTOR} casillas (barrido)", t_sector),
    ("comparación entre mesas", t_mesas),
    ("tiempo: segundo del minuto", t_segundo),
    ("tiempo: segundos entre giros", t_intervalo),
]


def holm(p):
    p = np.asarray(p, float)
    o = np.argsort(p)
    adj = np.minimum(1, np.maximum.accumulate((len(p) - np.arange(len(p))) * p[o]))
    out = np.empty_like(adj)
    out[o] = adj
    return out


def bateria(giros, B=None, pruebas=BATERIA, semilla=SEMILLA):
    """[(nombre, estadístico, p Monte Carlo, p Holm)], nº de simulaciones y datos preparados.

    p = (1 + simulaciones al menos tan raras) / (1 + B). B por defecto: 20·m/α (44.000 con 22 pruebas), ~20
    simulaciones esperadas en el umbral del primer escalón de Holm (α/m). Con más de ~1.100 giros baja para no pasar
    de CELDAS casillas simuladas, pero nunca de 5·m/α: el umbral sigue alcanzable, con menos potencia (potencia_mc).
    """
    d = preparar(giros)
    x = d["x"][None, :]
    n, m = x.shape[1], len(pruebas)
    # ponytail: tiempo ~ B·n: ~20 s con 1.000-3.000 giros, ~1 min con 10.000 (suelo 5·m/α); la fase 3 acaba a los 1.000
    B = B or max(round(5 * m / ALFA), min(round(20 * m / ALFA), int(CELDAS // n)))
    obs = np.array([f(x, d)[0] for _, f in pruebas], float)
    tol = 1e-9 * (1 + np.abs(obs))
    cuenta = np.zeros(len(pruebas))
    rng = np.random.default_rng(semilla)
    lote = max(1, int(4e6 // max(n, 60 * N)))  # 60·38: tamaño de la tabla de t_segundo
    for i in range(0, B, lote):
        X = rng.integers(0, N, size=(min(lote, B - i), n), dtype=np.int16)
        cuenta += [np.count_nonzero(f(X, d) >= o - e) for (_, f), o, e in zip(pruebas, obs, tol)]
    p = (1 + cuenta) / (1 + B)
    return [(nm, o, pi, ph) for (nm, _), o, pi, ph in zip(pruebas, obs, p, holm(p))], B, d


# ---------------------------------------------------------------- potencia

def chi2_sf(x, gl):
    """P(χ²_gl > x), exacta para gl entero (solo para comprobar el Monte Carlo en el autotest)."""
    if x <= 0:
        return 1.0
    y = x / 2
    if gl % 2 == 0:
        s = sum(math.exp(-y + k * math.log(y) - math.lgamma(k + 1)) for k in range(gl // 2))
    else:
        s = math.erfc(math.sqrt(y)) + sum(math.exp(-y + (k - 0.5) * math.log(y) - math.lgamma(k + 0.5))
                                          for k in range(1, (gl + 1) // 2))
    return min(1.0, s)


def _minimo(f, lo, hi, it=50):
    """Menor v > lo con f(v) cierto, para f monótona: dobla hi hasta que se cumple y luego bisecciona."""
    while not f(hi):
        lo, hi = hi, hi * 2
    for _ in range(it):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if f(mid) else (mid, hi)
    return hi


def _colas(n, p, k0):
    """P(K ≥ k) para k = k0, k0 + 1, … con K ~ Bin(n, p), hasta media + 40 dt (más allá la cola es ~0).
    Solo esa banda: la potencia exacta con n ~ 80.000 cuesta microsegundos."""
    k0 = max(0, k0)
    k1 = min(n, math.ceil(n * p + 40 * math.sqrt(n * p * (1 - p)) + 40))
    if k0 > k1:
        return np.zeros(1)
    k = np.arange(k0, k1)
    l0 = (math.lgamma(n + 1) - math.lgamma(k0 + 1) - math.lgamma(n - k0 + 1)
          + k0 * math.log(p) + (n - k0) * math.log1p(-p))
    lp = l0 + np.concatenate([[0.0], np.cumsum(np.log((n - k) / (k + 1)) + math.log(p / (1 - p)))])
    return np.cumsum(np.exp(lp)[::-1])[::-1]


def _pot_binom(n, p0, p1, alfa):
    """Potencia de la binomial exacta de una cola con n ensayos: rechaza si K ≥ c, con c el menor que da P0(K ≥ c) ≤ alfa."""
    m = math.floor(n * p0)                     # con alfa < 1/2 el valor crítico queda por encima de la media
    i = np.flatnonzero(_colas(n, p0, m) <= alfa)
    c = m + int(i[0]) if len(i) else n + 1
    if c > n:
        return 0.0
    return 1.0 if p1 >= 1 else float(_colas(n, p1, c)[0])


def giros_binomial(p0, p1, alfa, margen=0.05):
    """Ensayos para que la binomial exacta de una cola (H0 p0, H1 p1 > p0) llegue a la potencia pedida.

    La potencia exacta va en diente de sierra con n: se da el menor n desde el que no vuelve a bajar en un margen del 5 %."""
    ok = lambda v: _pot_binom(v, p0, p1, alfa) >= POTENCIA
    n = math.ceil(_minimo(lambda v: ok(math.ceil(v)), 1, 16))
    while malos := [v for v in range(n, math.ceil(n * (1 + margen)) + 1) if not ok(v)]:
        n = malos[-1] + 1
    return n


def giros_correlacion(rho, alfa):
    """Giros (un tramo seguido) para detectar autocorrelación lag 1 = rho, dos colas (transformada de Fisher)."""
    return math.ceil(((Z(1 - alfa / 2) + Z(POTENCIA)) / math.atanh(rho)) ** 2 + 3) + 1


def potencia_lag1(rho, n, alfa, reps=2000, semilla=SEMILLA):
    """Potencia simulada de «correlación serial lag 1» con n giros seguidos y nivel alfa (umbral normal de dos colas).
    Modelo: cada giro repite el anterior con prob. rho y si no sale uniforme (autocorrelación lag 1 = rho)."""
    rng = np.random.default_rng(semilla)
    repite = rng.random((reps, n), np.float32) < rho
    repite[:, 0] = False
    ult = np.maximum.accumulate(np.where(repite, 0, np.arange(n, dtype=np.int32)), axis=1)
    X = np.take_along_axis(rng.integers(0, N, (reps, n), dtype=np.int16), ult, 1)
    return float(np.mean(t_lag1(X, preparar(_sinteticos(np.zeros(n)))) > Z(1 - alfa / 2)))


def potencia_mc(B, nivel, potencia=POTENCIA):
    """Potencia de la prueba con p Monte Carlo ((1 + cuenta)/(1 + B) < nivel) cuando la exacta tendría `potencia`.

    Modelo: estadístico normal desplazado (p verdadero = 1 − Φ(z), z ~ N(δ, 1) con P(p < nivel) = potencia) y
    cuenta de simulaciones más raras ~ Poisson(B·p)."""
    tope = math.ceil(nivel * (B + 1)) - 2      # rechaza si cuenta ≤ tope
    if tope < 0:
        return 0.0
    dz = np.linspace(-8, 8, 1601)
    w = np.exp(-dz ** 2 / 2)
    lam = B * np.array([FI(-(Z(1 - nivel) + Z(potencia) + v)) for v in dz])
    j = np.arange(tope + 1)
    lj = np.array([math.lgamma(i + 1) for i in j])
    cdf = np.exp(-lam[:, None] + j * np.log(np.maximum(lam, 1e-300))[:, None] - lj).sum(1)
    return float((w * cdf).sum() / w.sum())


def p_agotar(n, saldo=SALDO_F3, apuesta=APUESTA):
    """P(gastar todo el saldo en algún momento de n giros) apostando caballos de `apuesta`. Exacta (meta.ruina)."""
    return ruina(saldo // apuesta, n, 2 / N, APUESTAS["caballo-2-5"][1])


def detectable(n, alfa, pares=None):
    """Efecto mínimo que se detecta con 80 % de potencia con n giros seguidos: casilla más frecuente ×f (batería, nivel
    alfa = α/m, Bonferroni sobre 38); el 10 ×f y una casilla de 2/5 ×f (familia primaria, una cola, α/M_PRIMARIA);
    autocorrelación lag 1 (batería, fórmula de Fisher: aproximada)."""
    pares = n - 1 if pares is None else pares
    ap = ALFA / M_PRIMARIA
    f_max, f_10 = (_minimo(lambda f: _pot_binom(n, 1 / N, min(1.0, f / N), a) >= POTENCIA, 1, 2) for a in (alfa / N, ap))
    f_cab = _minimo(lambda f: _pot_binom(n, 2 / N, _p_caballo(f), ap) >= POTENCIA, 1, 2)
    rho = math.tanh((Z(1 - alfa / 2) + Z(POTENCIA)) / math.sqrt(pares - 3)) if pares > 3 else float("nan")
    return f_max, f_10, f_cab, rho


def _ev(apuesta, p):
    """EV por unidad de una apuesta que gana con probabilidad p."""
    return p * (APUESTAS[apuesta][1] + 1) - 1


def _p_caballo(f):
    """P(gana un caballo) si una de sus dos casillas sale ×f y las otras 37 se reparten el resto por igual."""
    return (f + (N - f) / (N - 1)) / N


def _pct(x):
    return f"{'+' if x > 0 else ''}{es(100 * x, 1)} %"


def escenarios(m=len(BATERIA)):
    """[(escenario, familia: prueba, giros para 80 %, apostable con ALCANZABLES y con qué EV, potencia en CONTROLES)].

    Cada efecto con la prueba que lo ve antes. Nivel por prueba: el primer escalón de Holm, el que pasa un efecto real
    si es el único: α/m en la batería (familia secundaria) y α/M_PRIMARIA en la primaria (registro_ruleta).
    Casilla y sector: Bonferroni sobre las 38 casillas/arcos (cota conservadora del máximo: la potencia real es algo mayor).
    La casilla más frecuente detecta una casilla caliente con menos giros que la χ² de uniformidad (37 gl).
    Autocorrelación: fórmula de Fisher, aproximada (la potencia simulada sale en el informe). La potencia en los puntos
    de control solo se da con binomial exacta; None en las demás."""
    a, ap, p0 = ALFA / m, ALFA / M_PRIMARIA, 1 / N

    def binom(nombre, prueba, q0, q1, nivel, uso):
        return nombre, prueba, giros_binomial(q0, q1, nivel), uso, [_pot_binom(c, q0, q1, nivel) for c in CONTROLES]
    pleno = lambda f: f"pleno {_pct(_ev('pleno-10', f * p0))}"
    caballo = lambda f: f"caballo {_pct(_ev('caballo-2-5', _p_caballo(f)))}"
    filas = [binom(f"una casilla cualquiera ×{es(f, 1)}", "batería: casilla más frecuente", p0, f * p0, a / N,
                   f"el 10: {pleno(f)}; 2/5/7/8: {caballo(f)}; otra: no") for f in (2, 1.5)]
    filas += [binom(f"el 10 sale ×{es(f, 1)}", "primaria: aciertos del 10", p0, f * p0, ap, f"sí: {pleno(f)}")
              for f in (2, 1.5)]
    filas += [binom(f"el 2, 5, 7 u 8 sale ×{es(f, 1)}", "primaria: aciertos de su caballo", 2 * p0, _p_caballo(f), ap,
                    f"sí: {caballo(f)}") for f in (2, 1.5)]
    # cola baja como cola alta de los fallos: K ≤ c con p0 es lo mismo que n − K ≥ n − c con 1 − p0
    filas.append(binom("2 y 5 (apostadas) salen ×0,5", "primaria: 2/5 por abajo", 1 - 2 * p0, 1 - p0, ap,
                       "no: va en contra (el resultado dependería de la apuesta)"))
    for dp in (0.01, 0.03):
        pz = 0.5 + dp * N / 36  # P(rojo | no sale 0 ni 00)
        filas.append((f"rojo +{dp * 100:.0f} pp ({es(1800 / N, 1)} → {es(1800 / N + dp * 100, 1)} %)",
                      "batería: frecuencia rojo/negro", math.ceil(giros_binomial(0.5, pz, a / 2) * N / 36),
                      "no: rojo/negro no se alcanza", None))
    for rho in RHOS:
        filas.append((f"autocorrelación lag 1 = {es(rho, 2)}", "batería: lag 1 (aprox., Fisher)",
                      giros_correlacion(rho, a), "solo si predice 10, 2/5 o 7/8", None))
    filas.append(binom(f"sector de {SECTOR} casillas ×1,10", "batería: sector (barrido)", SECTOR / N, 1.1 * SECTOR / N,
                       a / N, f"solo con el 10 en el arco ({SECTOR} de {N}): {pleno(1.1)}"))
    return filas


def umbrales_ev():
    """[(apuesta, p justa, p mínima para EV > 0, giros para detectar ese sesgo con UNA prueba fijada, ¿alcanzable?)]."""
    filas, vistos = [], set()
    for nombre, (cubre, pago) in APUESTAS.items():
        if (len(cubre), pago) not in vistos:
            vistos.add((len(cubre), pago))
            p0, pe = len(cubre) / N, 1 / (pago + 1)
            filas.append((nombre, p0, pe, giros_binomial(p0, pe, ALFA_REPLICA), nombre in ALCANZABLES))
    return filas


# ---------------------------------------------------------------- informe

def _coste(n):
    fase = "dentro" if n <= FIN_F3 else "fuera"
    return f"{es(n):>8s} {es(n * SEG_GIRO / 3600, 1):>7s} {es(n * APUESTA * CASA):>11s} {es(100 * p_agotar(n)):>5s} % {fase:>6s}"


def informe():
    t0 = time.perf_counter()
    giros = cargar_giros(historial=False)
    n_hist = len(cargar_giros()) - len(giros)
    filas, B, d = bateria(giros)
    n, m, M1 = len(d["x"]), len(BATERIA), len(d["pares"][1][0])
    a = ALFA / m
    print("BATERÍA DE ALEATORIEDAD DE LA RULETA (GTAHUB Orion) · lab/rng_tests.py")
    print("=" * 96)
    print(f"Datos: {es(n)} giros ({', '.join(f'{k}: {es(v)}' for k, v in d['por_mesa'].items())}); "
          f"{es(len(d['inicios']))} tramos seguidos, {es(M1)} pares de giros consecutivos.")
    print(f"Excluidos {es(n_hist)} números del panel de historial (sin hora propia; pueden repetir giros ya anotados).")
    poca = "son una muestra diminuta" if n < 100 else "no bastan para efectos pequeños"
    print(f"AVISO: {es(n)} giros {poca}. Que nada salga significativo NO prueba que el generador sea bueno;")
    print("solo que no hay un fallo enorme. La potencia real está en la sección de abajo.")
    print("\nHechos (vistos): número, mesa y hora del PC de cada giro (1 s en HANDS.csv; ms y zona en GIROS.csv; una hora")
    print("  sin zona se lee como +01:00, hora de Madrid en invierno); ruleta americana de 38 casillas;")
    print("  con la entrada automática el marcador solo llega al pleno 10 y a los caballos 2/5 y 7/8 (FINDINGS R3).")
    print("Supuestos: orden del cilindro americano estándar (no se ha visto por dentro: afecta a las 4 pruebas del cilindro);")
    print(f"  giros de la misma mesa a ≤ {HUECO_MAX} s son consecutivos (ninguno saltado); la hora anotada lleva un retraso")
    print("  desconocido respecto al giro; pagos 35:1 y 17:1 nunca vistos (los umbrales de EV dependen de ellos);")
    print("  el resultado no depende de la apuesta. Apostando siempre a lo mismo (pleno al 10 en HANDS.csv, caballo 2/5 en")
    print("  la fase 3), un servidor que mirase las apuestas enfriaría justo esas casillas: lo vigila la prueba por abajo")
    print("  de la familia primaria (fila «2 y 5 salen ×0,5»); en esta batería solo la χ² de uniformidad (37 gl), con poca")
    print("  potencia. Si no depende, el caballo 2/5 tiene el mismo EV que el pleno y menos varianza: agota el saldo más tarde.")

    print(f"\nPRUEBAS. H0: giros independientes y uniformes. p por Monte Carlo ({es(B)} simulaciones, semilla {SEMILLA}),")
    print(f"corregidos con Holm sobre las {m} pruebas. La lista se fijó antes de los datos de la fase 3; los giros de")
    print("HANDS.csv ya se habían mirado (PROTOCOLO_FASE3, 5): si están en la muestra, el resultado es exploratorio.")
    print("Como prueba solo cuenta `python -m lab.registro_ruleta analizar` en un punto de control.")
    print(f"* = p Holm < {es(ALFA, 2)} (la regla del protocolo).")
    print(f"{'prueba':40s} {'estadístico':>12s} {'p MC':>8s} {'p Holm':>8s}")
    for nm, est, p, ph in filas:
        print(f"{nm:40s} {es(est, 3):>12s} {es(p, 4):>8s} {es(ph, 4):>8s}{'  *' if ph < ALFA else ''}")
    r = [float(ri[0]) for ri, _ in _acf(d["x"][None, :], d)]
    print("Autocorrelación de la casilla, lags 1-10 (solo descriptivo):", " ".join(es(v, 2) for v in r))
    sig = [f[0] for f in filas if f[3] < ALFA]
    print("Resultado:", f"significativas tras Holm (p Holm < {es(ALFA, 2)}): {', '.join(sig)}." if sig else
          f"ninguna prueba es significativa tras Holm (el p más bajo sin corregir es {es(min(f[2] for f in filas), 4)}).")
    print(f"Resolución del Monte Carlo: el menor p posible es 1/(B+1) = {_g(1 / (B + 1))}. En el umbral del primer escalón")
    print(f"de Holm (α/m = {_g(a)}) se esperan ~{es(B * a)} simulaciones más raras, así que una prueba que con el p exacto")
    print(f"tendría 80 % de potencia aquí tiene ~{es(100 * potencia_mc(B, a), 1)} % (modelo normal + Poisson; con estadísticos")
    print("discretos la pérdida puede ser algo mayor).")

    ns = " / ".join(es(c) for c in CONTROLES)
    det = {c: detectable(c, a) for c in CONTROLES}
    print(f"\nPOTENCIA (80 %; α = {es(ALFA, 2)} tras Holm sobre {m} pruebas → nivel de cada prueba α/m = {_g(a)}).")
    print(f"La fase 3 acaba a los {es(FIN_F3)} giros, con puntos de control a {ns} (PROTOCOLO_FASE3, 5 y 6).")
    print("Giros con binomial exacta: su potencia va en diente de sierra con n; cada cifra es el menor n desde el que no")
    print("vuelve a bajar del 80 % en un margen del 5 %.")
    a_pri = ALFA / M_PRIMARIA
    print("Efecto mínimo detectable (un solo tramo seguido). «Casilla más frecuente» es la prueba de la batería (Bonferroni")
    print("sobre 38). «El 10» y «2/5» son las pruebas de la familia primaria (registro_ruleta: binomial exacta de una cola")
    print(f"sobre los aciertos del 10 y del caballo 2/5, Holm sobre {M_PRIMARIA} pruebas → nivel α/{M_PRIMARIA} = {_g(a_pri)});")
    print("«2/5» = una de sus dos casillas sale ×f. La autocorrelación sale de la fórmula de Fisher: es aproximada")
    print("(potencia simulada más abajo).")
    print(f"{'giros':>14s} {'casilla más frecuente':>22s} {'el 10':>9s} {'2/5':>9s} {'autocorr. lag 1':>16s}")
    for etiqueta, (fm, f10, fc, rho) in [(f"{es(n)} (actuales)", detectable(n, a, M1))] + [(es(c), det[c]) for c in CONTROLES]:
        print(f"{etiqueta:>14s} {'×' + es(fm, 2):>22s} {'×' + es(f10, 2):>9s} {'×' + es(fc, 2):>9s} {'≈ ' + es(rho, 2):>16s}")
    f_cab = _minimo(lambda f: _p_caballo(f) >= 1 / 18, 1, 2)
    print(f"Rentable sería ya el 10 a ×{es(N / 36, 3)} (pleno) o una casilla de 2/5/7/8 a ×{es(f_cab, 3)} (caballo).")

    print("\nESCENARIOS: giros para 80 % de potencia con la prueba que ve antes cada efecto. Primaria = familia de")
    print(f"registro_ruleta (nivel α/{M_PRIMARIA} = {_g(a_pri)}); batería = esta, la secundaria (α/{m} = {_g(a)}); casilla y sector con")
    print(f"Bonferroni sobre 38. Horas a {SEG_GIRO} s por giro; coste = pérdida esperada a {es(APUESTA)} por giro (ventaja 2/38 = 5,26 %);")
    print(f"P(agotar) = gastar las {es(SALDO_F3)} fichas de prueba antes de acabar, con caballos de {es(APUESTA)} (exacta, meta.ruina);")
    print(f"fase 3 = dentro si cabe en sus {es(FIN_F3)} giros.")
    cab = f"{'giros':>8s} {'horas':>7s} {'coste':>11s} {'P(agotar)':>9s} {'fase 3':>6s}"
    print(f"{'escenario':30s} {'familia: prueba':34s} {cab}  apostable (ALCANZABLES)")
    esc = escenarios(m)
    for e, prueba, ng, uso, _ in esc:
        print(f"{e:30s} {prueba:34s} {_coste(ng)}  {uso}")
    print("Un efecto en el 10, el 2, el 5, el 7 o el 8 lo ven las dos familias: la primaria con los giros de su fila y la")
    print("batería con los de «una casilla cualquiera».")
    sim = [(rho, potencia_lag1(rho, giros_correlacion(rho, a), a, reps=1000)) for rho in RHOS]
    print("Autocorrelación: los giros salen de la fórmula de Fisher y son aproximados. Con esos giros la potencia")
    print("simulada (modelo «repite el anterior», 1.000 series) es "
          + ", ".join(f"ρ {es(rho, 2)}: {es(100 * p)} %" for rho, p in sim) + ".")
    print("Con la entrada automática no se puede apostar a rojo/negro, docenas, columnas ni a un sector de varias casillas")
    print("(FINDINGS R3; con ratón real el panel tapa RED, EVEN, 1-18 y las docenas). Solo cuenta un efecto en el 10, el 2/5")
    print("o el 7/8; en un sector, solo si el 10 cae dentro (los caballos 2/5 y 7/8 nunca caen enteros en un arco de 9).")
    presupuesto = SALDO_F3 / (APUESTA * CASA)
    print(f"Presupuesto: {es(SALDO_F3)} fichas a {es(APUESTA)} por giro aguantan ~{es(presupuesto)} giros de pérdida esperada, "
          f"pero la fase 3 acaba a los {es(FIN_F3)}")
    print(f"(pérdida esperada {es(FIN_F3 * APUESTA * CASA)}, P(agotar) {es(100 * p_agotar(FIN_F3), 3)} %).")

    print("\nUMBRAL DE EV POSITIVO: cuánto sesgo hace falta para que cada apuesta gane a la larga")
    print(f"Giros para detectar un sesgo justo en el umbral con UNA prueba fijada antes y giros nuevos (sin Holm, una cola,")
    print(f"α = {es(ALFA_REPLICA, 2)} como la réplica del protocolo).")
    print(f"{'apuesta':18s} {'p justa':>8s} {'p EV>0':>8s} {'subida':>8s} {cab}  apostable")
    for nombre, p0, pe, ng, ap in umbrales_ev():
        print(f"{nombre:18s} {es(100 * p0, 2):>7s}% {es(100 * pe, 2):>7s}% {es(100 * (pe / p0 - 1), 1):>7s}% {_coste(ng)}  "
              f"{'sí' if ap else 'no (R3)'}")
    print("Detectar «p > p justa» no basta para ganar: para demostrar EV > 0 la prueba es H0: p = umbral (la réplica).")
    for f in (2, 1.5):
        print(f"  el 10 sale ×{es(f, 1)}, pleno al 10:{'':6s}{_coste(giros_binomial(1 / 36, f / N, ALFA_REPLICA))}")
        print(f"  el 2 sale ×{es(f, 1)}, caballo 2/5:{'':7s}{_coste(giros_binomial(1 / 18, _p_caballo(f), ALFA_REPLICA))}")

    fm = [det[c][0] for c in CONTROLES]
    dentro = [(e, prueba, ng, pot) for e, prueba, ng, _, pot in esc if ng <= FIN_F3]
    print("\nCONCLUSIÓN")
    print(f"- Con {es(n)} giros no se puede afirmar nada del generador, ni a favor ni en contra.")
    print(f"- En la fase 3 (α {es(100 * ALFA)} % tras Holm, fin a los {es(FIN_F3)} giros) la batería solo ve una casilla que salga")
    print(f"  ≥ ×{es(fm[-1], 2)} a los {es(CONTROLES[-1])} giros (" + ", ".join(
        f"×{es(f, 2)} a los {es(c)}" for c, f in zip(CONTROLES[-2::-1], fm[-2::-1]))
          + f") o una autocorrelación lag 1 de ≈ {es(det[CONTROLES[-1]][3], 2)} o más (Fisher, aproximada).")
    print("  Escenarios de la tabla que caben en la fase (80 % antes del final), con su potencia a los " + ns + " giros:"
          + ("" if dentro else " ninguno."))
    for e, prueba, ng, pot in dentro:
        print(f"    {e} [{prueba}]: 80 % a los {es(ng)} giros; "
              + (" / ".join(f"{es(100 * x)} %" for x in pot) if pot else "sin cifra exacta") + ".")
    if dentro and not any(prueba.startswith("batería") for _, prueba, *_ in dentro):
        print("  Todos son de la familia primaria: con la batería sola no cabe ninguno.")
    print("- Solo se puede aprovechar un efecto en el 10, el 2/5 o el 7/8 (R3). Un sesgo de rojo/negro no se puede apostar.")
    print("- Un sesgo justo en el umbral de EV (pleno a 1/36) necesita decenas de miles de giros: no se puede comprobar.")
    print("- Plan: en cada punto de control, la familia primaria (`registro_ruleta analizar`) y esta batería como secundaria;")
    print("  una candidata se confirma con giros NUEVOS y una sola hipótesis fijada antes (`registro_ruleta replica`).")
    print(f"\nTiempo: {es(time.perf_counter() - t0, 1)} s")


# ---------------------------------------------------------------- autotest

def _selftest():
    t0 = time.perf_counter()
    rng = np.random.default_rng(7)
    assert np.allclose(holm([0.01, 0.04, 0.03, 0.005]), [0.03, 0.06, 0.06, 0.02])
    assert abs(chi2_sf(3.841458820694124, 1) - 0.05) < 1e-9 and abs(chi2_sf(18.307038053275146, 10) - 0.05) < 1e-9
    assert abs(p_agotar(10**6) - 1) < 1e-9 and p_agotar(100) == 0
    assert abs(p_agotar(FIN_F3) - 1.0308e-4) < 1e-8          # exacta: 0,010 % (la aproximación browniana daba 0,04 %)
    assert 140 < giros_binomial(0.5, 0.6, 0.05) < 170  # aprox. normal: 153
    assert abs(_p_caballo(1) - 2 / N) < 1e-15 and abs(_ev("caballo-2-5", _p_caballo(2)) - 0.4083) < 1e-4

    # Binomial por bandas = suma directa; el n devuelto ya no vuelve a bajar del 80 % (diente de sierra).
    ref = sum(math.comb(500, j) * 0.1 ** j * 0.9 ** (500 - j) for j in range(60, 501))
    assert abs(_colas(500, 0.1, 60)[0] - ref) < 1e-12
    ng = giros_binomial(1 / 36, 2 / N, ALFA_REPLICA)
    pot = lambda v: _pot_binom(v, 1 / 36, 2 / N, ALFA_REPLICA)
    assert pot(ng - 1) < POTENCIA and all(pot(v) >= POTENCIA for v in range(ng, 2 * ng)), ng
    # Mismas cifras que la tabla de potencia del protocolo (registro_ruleta.plan): ×5,92 / ×3,38 / ×2,15.
    fm = [round(detectable(c, ALFA / len(BATERIA))[0], 2) for c in CONTROLES]
    assert fm == [5.92, 3.38, 2.15], fm
    # El 10 ×2 cabe en la fase con la familia primaria (α/4) y no con la batería (casilla más frecuente, α/(22·38)).
    n10, nbat = giros_binomial(1 / N, 2 / N, ALFA / M_PRIMARIA), giros_binomial(1 / N, 2 / N, ALFA / len(BATERIA) / N)
    assert n10 <= FIN_F3 < nbat and _pot_binom(FIN_F3, 1 / N, 2 / N, ALFA / M_PRIMARIA) >= POTENCIA, (n10, nbat)
    # Cola baja por simetría: P(K ≤ c | p) = P(n − K ≥ n − c | 1 − p).
    assert abs(_colas(300, 1 - 2 / N, 300 - 8)[0] - sum(math.comb(300, j) * (2 / N) ** j * (1 - 2 / N) ** (300 - j)
                                                        for j in range(9))) < 1e-12
    # Monte Carlo infinito = prueba exacta; con B finito se pierde algo de potencia.
    assert abs(potencia_mc(10**6, 1e-3) - POTENCIA) < 0.002 and 0.7 < potencia_mc(20 * 22 / ALFA, ALFA / 22) < POTENCIA
    # Ningún caballo alcanzable cabe entero en un arco de SECTOR casillas (lo que dice el informe).
    dist = [abs(int(np.diff(POS[sorted(c)])[0])) for c, _ in (APUESTAS[x] for x in ALCANZABLES) if len(c) == 2]
    assert dist and all(min(v, N - v) >= SECTOR for v in dist), dist

    # El Monte Carlo coincide con la χ² asintótica cuando hay muchos giros.
    (_, est, p_mc, _), = bateria(_sinteticos(rng.integers(0, N, 2000)), B=4000, pruebas=BATERIA[:1])[0]
    assert abs(p_mc - chi2_sf(est, N - 1)) < 0.03
    # Sin efecto: nada significativo tras Holm.
    assert min(f[3] for f in bateria(_sinteticos(rng.integers(0, N, 400)), B=2000)[0]) > ALFA

    def p_max(giros, *nombres):
        filas = bateria(giros, B=2000, pruebas=[b for b in BATERIA if b[0] in nombres])[0]
        assert len(filas) == len(nombres)
        return max(f[2] for f in filas)

    n = 400
    x = rng.integers(0, N, n)
    x[rng.random(n) < 0.15] = 10                                              # casilla caliente
    assert p_max(_sinteticos(x), "casilla más frecuente", "uniformidad χ² (38 casillas)") < 0.002
    x = np.array(ORDEN_CILINDRO)[(3 + 7 * np.arange(n)) % N]                  # salto fijo en el cilindro
    assert p_max(_sinteticos(x), "salto en el cilindro χ²", "serial circular lags 1-10 (cilindro)", "vecinos en el cilindro (±2)") < 0.002
    x = rng.integers(0, N, n)
    for i in np.flatnonzero(rng.random(n) < 0.3)[1:]:                         # repite el anterior
        x[i] = x[i - 1]
    assert p_max(_sinteticos(x), "repetición inmediata", "correlación serial lag 1 (casilla)", "huecos entre apariciones") < 0.002
    rojos, negros = sorted(ROJOS), [c for c in range(1, 37) if c not in ROJOS]
    x = np.where(rng.random(n) < 0.75, rng.choice(rojos, n), rng.choice(negros, n))
    assert p_max(_sinteticos(x), "frecuencia rojo/negro") < 0.002
    x = np.where(np.arange(n) % 2 == 0, rng.choice(rojos, n), rng.choice(negros, n))
    assert p_max(_sinteticos(x), "rachas rojo/negro", "transición rojo/negro") < 0.002
    x = (((np.arange(n) * 41) % 60) * 7) % N                                  # casilla = f(segundo)
    assert p_max(_sinteticos(x), "tiempo: segundo del minuto") < 0.002
    t = np.cumsum(rng.integers(35, 61, n))
    x = np.append(0, np.diff(t) - 30)                                         # casilla = f(espera)
    assert p_max(_sinteticos(x, t), "tiempo: segundos entre giros") < 0.002
    g = _sinteticos(rng.integers(0, N, 200), mesa="a") + _sinteticos(rng.integers(1, 13, 200), np.arange(200) * 41 + 10**5, "b")
    assert p_max(g, "comparación entre mesas") < 0.002

    # Potencia simulada: autocorrelación 0,1 con los giros que da la fórmula de Fisher.
    a = ALFA / len(BATERIA)
    ng = giros_correlacion(0.1, a)
    pot = potencia_lag1(0.1, ng, a)
    assert 0.75 < pot < 0.86, pot

    filas = bateria(cargar_giros(historial=False), B=2000)[0]
    assert len(filas) == len(BATERIA) and all(0 < f[2] <= 1 and f[2] <= f[3] <= 1 for f in filas)
    return (f"ok: {len(BATERIA)} pruebas; MC {es(p_mc, 3)} vs χ² {es(chi2_sf(est, N - 1), 3)}; 8 efectos sembrados "
            f"detectados; potencia protocolo ×{es(fm[0], 2)}/×{es(fm[1], 2)}/×{es(fm[2], 2)}; el 10 ×2: {es(n10)} giros "
            f"(primaria) frente a {es(nbat)} (batería); P(agotar) a los {es(FIN_F3)} = {es(100 * p_agotar(FIN_F3), 3)} %; "
            f"potencia simulada lag 1 ρ = 0,1 con {es(ng)} giros (Fisher, aprox.) = {es(pot, 2)}; "
            f"{es(time.perf_counter() - t0, 1)} s")


if __name__ == "__main__":
    informe()
