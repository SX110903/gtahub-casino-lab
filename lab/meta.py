"""Matemática de metas: probabilidad de llegar a una meta G antes de arruinarse, en la ruleta de GTAHUB.

Saldo en unidades de 1.000 fichas. Estado x = saldo; 0 = ruina; x >= G = meta. Una política estacionaria
fija para cada saldo el tipo de apuesta y su tamaño s(x) <= x (si queda menos que la apuesta, se apuesta
lo que quede). Cada apuesta mueve el saldo con pocos saltos (2 en ruleta, 5 en blackjack), así que
V = c + M·V se resuelve iterando con numpy, sin inversas densas, con una cota de error rigurosa.
La política óptima sale por iteración de políticas (optimista) sobre todos los tipos de apuesta y
tamaños 1..tope, con un certificado de optimalidad (residuo de Bellman) al final.

Supuestos, no comprobados en GTAHUB: pagos de la ruleta americana (nunca se ha visto cobrar una apuesta
de ruleta en el servidor: el 35:1 es supuesto), giros independientes y uniformes en las 38 casillas,
y el jackpot no cuenta (no se sabe cómo se gana). El blackjack usa el motor exacto de casino.py.

Uso: python -m lab.meta
"""
import math
import sys
import time
from functools import cache

import numpy as np

from lab.registro_ruleta import SEG_GIRO
from lab.ruleta_base import ALCANZABLES, APUESTAS, N, ROOT

# Tipos de apuesta distintos por (casillas, pago): docena = columna; rojo = par = cualquier sencilla 1:1.
_TIPOS = {}
for _clave, (_cubre, _pago) in APUESTAS.items():
    _TIPOS.setdefault((len(_cubre), _pago), "sencilla" if _pago == 1 else _clave.split("-")[0])
NOMBRES = list(_TIPOS.values())             # pleno, caballo, calle, cuadro, cinco, linea, docena, sencilla
T = {nom: i for i, nom in enumerate(NOMBRES)}
PROB = np.array([k / N for k, _ in _TIPOS])
PAGO = np.array([m for _, m in _TIPOS])
VENTAJA = 1 - PROB * (PAGO + 1)             # pérdida media por unidad apostada: 2/38 (cinco números: 3/38)
TODOS = list(range(len(NOMBRES)))
AUTO = sorted({T[a.split("-")[0]] for a in ALCANZABLES})  # pleno 10 y caballos: lo único alcanzable a máquina
SEG_MANO = 28                               # segundos por mano de blackjack (por giro: SEG_GIRO del registro)

# Resultados exactos del 20-12 (analisis/run2.txt): S=349, G=1000, tope 20 salvo donde se dice.
ANTES = {"pleno 12 fijo": 0.2759575660819392, "pleno 20 fijo": 0.2615212118255775,
         "caballo 20 fijo": 0.27515954465768533, "pleno justo": 0.3239918930209455,
         "BJ 5 fijo (dobla)": 0.0005721331082092194, "BJ 20 fijo (sin doblar)": 0.028375530983383832,
         "bold sencilla sin tope": 0.3144311593640923}
ANTES_OPT = 0.32913724274407274             # óptima con 2 apuestas a la vez y blackjack (tope 20)
ANTES_OPT_SIN_TOPE = 0.33309602942052574    # óptima con 4 tipos de apuesta simple, hasta 500


# ---------- políticas ----------
def bold(t, G, tope=None):
    """Bold play con el tipo t: lo justo para llegar a G si sale, sin pasar del saldo ni del tope."""
    x = np.arange(G + 1)
    s = np.minimum(x, -(-(G - x) // PAGO[t]))
    return np.full(G + 1, t), np.minimum(s, tope or G)


def fija(t, s0, G):
    """Apuesta fija de s0 unidades del tipo t; con menos saldo se apuesta lo que quede."""
    return np.full(G + 1, t), np.minimum(np.arange(G + 1), s0)


def saltos(pol, G):
    """Siguiente saldo (Y) y probabilidad (A) de ganar / perder, de forma (2, G+1)."""
    t, s = pol
    x = np.arange(G + 1)
    assert ((s[1:G] >= 1) & (s[1:G] <= x[1:G])).all(), "cada apuesta debe ir de 1 unidad al saldo que quede"
    return np.stack([x + PAGO[t] * s, x - s]), np.stack([PROB[t], 1 - PROB[t]])


@cache
def dist_bj(dobla):
    """Reparto del neto de una mano de blackjack (en apuestas base), estrategia óptima de casino.py.

    BJ del crupier: se pierde solo la apuesta base (mano 50). Sin doblar = el motor con n=3 (no ofrece D).
    """
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import casino as C
    tot = {}
    for up, pu in C.P.items():
        _, pbj = C.dealer_dist(up, C.RULES["h17"])
        for c1, p1 in C.P.items():
            for c2, p2 in C.P.items():
                if {c1, c2} == {10, 11}:
                    rep = {C.RULES["bj_pay"]: 1 - pbj, 0: pbj}
                else:
                    a, o = C.best(C.val(c1) + C.val(c2), 11 in (c1, c2), 2 if dobla else 3, 0, up)
                    rep = {k: (1 - pbj) * v for k, v in o[a].items()}
                    rep[-1] = rep.get(-1, 0) + pbj
                for k, v in rep.items():
                    tot[round(k)] = tot.get(round(k), 0) + pu * p1 * p2 * v
    return tot


def saltos_bj(b, G, tope):
    """Blackjack fijo de b unidades (o lo que quede); dobla solo si el doble cabe en el saldo y en el tope."""
    x = np.arange(G + 1)
    s = np.minimum(x, b)
    dobla = 2 * s <= np.minimum(x, tope or G)
    D, ND = dist_bj(True), dist_bj(False)
    netos = sorted(D)
    return (np.array([x + j * s for j in netos]),
            np.array([np.where(dobla, D[j], ND.get(j, 0.0)) for j in netos]))


# ---------- evaluación exacta ----------
def _cadena(Y, A, G):
    """Partes de V = c + M·V: índice y probabilidad de cada salto que sigue vivo, y qué saltos llegan a G."""
    vivo = np.zeros(G + 1)
    vivo[1:G] = 1
    A = A * vivo
    meta = Y >= G
    fuera = meta | (Y <= 0)
    return np.where(fuera, 0, Y), np.where(fuera, 0.0, A), A, meta, vivo


def evaluar(Y, A, G, apostado=None, tol=1e-12):
    """Evalúa una política dada por saltos Y (siguiente saldo) y probabilidades A, de forma (K, G+1).

    Devuelve vectores por saldo inicial 0..G: P (llegar a la meta), T (apuestas), X (saldo final) y,
    si se da `apostado` (lo que se apuesta en cada saldo), W (total apostado).
    V_n = c + M·V_{n-1}; el incremento d_n = M^n c es lo que aporta la apuesta n. La fila de T da
    σ_n = max_x P(seguir jugando tras n apuestas) = ||M^n|| y T_n; como ||(I-M)^-1|| = max_x E_x[apuestas]
    <= ||T_n|| / (1 - σ_n), el error cumple ||V - V_n|| <= ||d_n|| · ||T_n|| / (1 - σ_n). Se para cuando
    esa cota es < tol en P (absoluta) y < 1e-10 relativa en lo demás. Vale aunque la cadena sea periódica.
    """
    idx, Ain, A, meta, vivo = _cadena(Y, A, G)
    d = [(A * meta).sum(0), vivo, (A * np.where(meta, Y, 0)).sum(0)]
    if apostado is not None:
        d.append(apostado * vivo)
    V = [f.copy() for f in d]
    n = 0
    while True:
        n += 1
        d = [sum(Ain[k] * f[idx[k]] for k in range(len(Ain))) for f in d]
        for v, f in zip(V, d):
            v += f
        sigma = d[1].max()              # fila de T: d_n = M^n·1 = P(seguir jugando tras n apuestas)
        if sigma < 1 and n % 16 == 0:
            factor = V[1].max() / (1 - sigma)
            cota = [f.max() * factor for f in d]
            if cota[0] <= tol and all(c <= 1e-10 * v.max() for c, v in zip(cota[1:], V[1:])):
                break
        if n > 2_000_000:
            raise RuntimeError("evaluar: no converge")
    V[0][G], V[2][G] = 1, G
    return dict(zip("PTXW", V), iter=n, err=cota[0])


# ---------- política óptima ----------
def _acciones(G, tope, tipos):
    """Lista plana, por tipo, de las apuestas posibles en cada saldo x = 1..G-1: tamaños 1..smax(x), con
    smax = min(tope, x, lo justo para llegar a G). Apostar más de lo justo no sirve: si sale da lo mismo
    y si no se pierde más (el óptimo crece con el saldo). Guarda el saldo tras ganar y tras perder."""
    x = np.arange(1, G)
    acc = []
    for t in tipos:
        smax = np.minimum(x, -(-(G - x) // PAGO[t]))
        if tope:
            smax = np.minimum(smax, tope)
        ini = np.cumsum(smax) - smax
        xs = np.repeat(x, smax)
        ss = np.arange(len(xs)) - np.repeat(ini, smax) + 1
        acc.append((t, smax, ini, np.minimum(xs + PAGO[t] * ss, G).astype(np.int32), (xs - ss).astype(np.int32)))
    return acc


def mejor(V, acc, G):
    """Mejor apuesta (valor, tipo, tamaño) en cada saldo según V. En empate: tipo anterior y tamaño menor."""
    Vx = V.copy()
    Vx[G] = 1.0
    q_b, t_b, s_b = np.full(G + 1, -1.0), np.zeros(G + 1, int), np.zeros(G + 1, int)
    for t, smax, ini, gana, pierde in acc:
        q = PROB[t] * Vx[gana] + (1 - PROB[t]) * Vx[pierde]
        qmax = np.maximum.reduceat(q, ini)
        pos = np.flatnonzero(q >= np.repeat(qmax, smax) - 1e-13)
        s = pos[np.searchsorted(pos, ini)] - ini + 1   # primer tamaño que llega al máximo
        mejora = qmax > q_b[1:G] + 1e-13
        q_b[1:G][mejora], t_b[1:G][mejora], s_b[1:G][mejora] = qmax[mejora], t, s[mejora]
    return q_b, t_b, s_b


def optimizar(G, tope, tipos):
    """Maximiza P(meta) con iteración de políticas optimista: k pasos de Jacobi con la política actual y
    luego se mejora la política. Empieza en V = 0, una cota inferior, así que V sube de forma monótona
    hacia el óptimo. Al final: evaluación exacta y residuo de Bellman max_x(max_a Q - V) como certificado.
    Devuelve (política, residuo, vueltas, evaluación)."""
    acc = _acciones(G, tope, tipos)
    k = max(64, sum(len(a[3]) for a in acc) // G)   # tanto tiempo en evaluar como en mejorar
    pol = bold(tipos[0], G, tope)
    V = np.zeros(G + 1)
    for vuelta in range(1, 100_000):
        q, t, s = mejor(V, acc, G)
        idx, Ain, A, meta, _ = _cadena(*saltos(pol, G), G)
        c = (A * meta).sum(0)
        cambia = q > c + Ain[0] * V[idx[0]] + Ain[1] * V[idx[1]] + 1e-13
        cambia[[0, G]] = False
        if cambia.any():
            pol = np.where(cambia, t, pol[0]), np.where(cambia, s, pol[1])
            idx, Ain, A, meta, _ = _cadena(*saltos(pol, G), G)
            c = (A * meta).sum(0)
        for _ in range(k):
            V, antes = c + Ain[0] * V[idx[0]] + Ain[1] * V[idx[1]], V
        if not cambia.any() and np.abs(V - antes).max() < 1e-11:
            r = evaluar(*saltos(pol, G), G, apostado=pol[1])
            q, _, _ = mejor(r["P"], acc, G)
            res = (q - r["P"])[1:G].max()
            if res < 1e-10:
                return pol, res, vuelta, r
            V = r["P"].copy()
    raise RuntimeError("optimizar: no converge")


def resumen(pol, G, S, r=None):
    """P, apuestas, total apostado y saldo final esperados desde S, y cuántos saldos suben la apuesta tras perder."""
    if r is None:
        r = evaluar(*saltos(pol, G), G, apostado=pol[1])
    t, s = pol
    x = np.arange(1, G)
    y = x - s[x]
    sube = int(((y > 0) & (s[np.maximum(y, 0)] > s[x])).sum())
    return dict(P=r["P"][S], T=r["T"][S], W=r["W"][S], X=r["X"][S], sube=sube, Pv=r["P"], pol=pol,
                inicio=f"{NOMBRES[t[S]]} {s[S]}", err=r["err"])


# ---------- fase 3: coste de recoger datos ----------
def fase3(S=500, Ns=(100, 500, 1000, 3000), umbrales=(400, 250, 0), t=T["caballo"]):
    """Apuestas de 1 unidad del tipo t desde S: pérdida, caídas por debajo de cada umbral y ruina en N giros.

    Cadena exacta hacia adelante (sin meta). Bajar de L = llegar a L-1, porque se baja de 1 en 1.
    Devuelve {umbral: {N: P(caer)}} y, para la ruina, {N: (pérdida media, sd, P(ir ganando))}.
    """
    p, m, nmax = PROB[t], PAGO[t], max(Ns)
    caidas, saldo = {}, {}
    for L in umbrales:
        a = L - 1 if L else 0           # nivel absorbente
        d = S - a
        f = np.zeros(d + m * nmax + 1)
        f[d] = 1
        caidas[L] = {}
        for n in range(1, nmax + 1):
            g = np.zeros_like(f)
            g[:-1] = (1 - p) * f[1:]
            g[0] += f[0]
            g[1 + m:] += p * f[1:-m]
            f = g
            if n in Ns:
                caidas[L][n] = f[0]
                if L == 0:
                    pos = np.arange(len(f))
                    media = pos @ f
                    saldo[n] = (S - media, np.sqrt(pos ** 2 @ f - media ** 2), f[S + 1:].sum())
    return caidas, saldo


def ruina(saldo, n, p=1 / N, pago=35):
    """P(quedarse sin fichas en n apuestas o menos) con apuestas de 1 ficha que pagan pago:1 con probabilidad p.

    Exacta por el teorema del tiempo de llegada: el saldo baja de 1 en 1, así que P(ruina justo en la apuesta t) =
    saldo/t · P(Bin(t, p) = j), con j = (t − saldo)/(pago + 1) aciertos (t − saldo múltiplo de pago + 1).
    Da lo mismo que la cadena de fase3() (autotest) y cuesta n/(pago + 1) términos."""
    if saldo <= 0:
        return 1.0
    lp, lq, k = math.log(p), math.log1p(-p), pago + 1
    return min(1.0, sum(math.exp(math.log(saldo / t) + math.lgamma(t + 1) - math.lgamma(j + 1) - math.lgamma(t - j + 1)
                                 + j * lp + (t - j) * lq)
                        for t, j in ((t, (t - saldo) // k) for t in range(saldo, n + 1, k))))


# ---------- informe ----------
def dec(x, d):
    """Número con formato español: 2.084,3."""
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def sci(x, d=1):
    return f"{x:.{d}e}".replace(".", ",")


def pct(x, d=3):
    return f"{dec(x * 100, d)} %"


def puntos(x, d):
    return f"{dec(x * 100, d)} puntos"


def pp(x):
    """P(meta) con 4 decimales; por debajo del error numérico (1e-12) se da como cota."""
    return "< 1e-8 %" if x < 1e-10 else pct(x, 4) if x >= 1e-6 else f"{sci(x * 100)} %"


def miles(x):
    return f"{x:,.0f}".replace(",", ".")


def linea_tabla(nombre, r, antes=None):
    h = r["T"] * SEG_GIRO / 3600
    extra = f"  antes {pct(antes, 4)} (dif {sci(abs(r['P'] - antes))})" if antes is not None else ""
    return (f"  {nombre:34s} {pp(r['P']):>11s} {dec(r['T'], 1):>9s} {dec(h, 2):>7s} h {miles(r['W'] * 1000):>12s}"
            f" {miles(r['sube']):>6s}   {r['inicio']}{extra}")


CABECERA = (f"  {'política':34s} {'P(meta)':>11s} {'apuestas':>9s} {'tiempo':>9s} {'apostado':>12s}"
            f" {'sube*':>6s}   1.ª apuesta")


def tabla(S, G, tope):
    """Filas: óptimas (todas / alcanzables), bold play, pleno justo y apuestas fijas al tope.
    Aparte, la óptima entre sencillas, para compararla con bold play."""
    filas = []
    for nombre, tipos in (("óptima, 1 apuesta por giro", TODOS), ("óptima 1/giro, solo alcanzables", AUTO)):
        pol, res, _, ev = optimizar(G, tope, tipos)
        filas.append((nombre, dict(resumen(pol, G, S, ev), res=res)))
    pol, res, _, ev = optimizar(G, tope, [T["sencilla"]])
    se = dict(resumen(pol, G, S, ev), res=res)
    b = bold(T["sencilla"], G, tope)
    igual = all(np.array_equal(u[1:G], v[1:G]) for u, v in zip(b, pol))   # misma política: no repetir
    filas.append(("bold play sencilla (Dubins-Savage)", se if igual else resumen(b, G, S)))
    filas.append(("pleno justo (bold al pleno)", resumen(bold(T["pleno"], G, tope), G, S)))
    if tope:
        for t in ("pleno", "caballo"):
            filas.append((f"{t} fijo {tope}", resumen(fija(T[t], tope, G), G, S)))
    return filas, se


def uso(pol, G):
    t = pol[0][1:G]
    return ", ".join(f"{NOMBRES[i]} {miles((t == i).sum())}" for i in TODOS if (t == i).any())


def informe():
    t0 = time.time()
    print("== Matemática de metas: ruleta americana de GTAHUB (lab/meta.py) ==")
    print("Unidad: 1.000 fichas. Supuesto (no visto en GTAHUB): pagos de ruleta americana, 38 casillas uniformes")
    print("e independientes; el jackpot no cuenta. Aquí no hay contrastes estadísticos: todo es cálculo exacto")
    print("bajo ese supuesto. Cada política se evalúa con error < 1e-12 en P(meta); cuánto puede quedar la")
    print("«óptima» por debajo del óptimo verdadero se acota en la sección 2.\n")

    print("-- 0. Por qué ningún plan da EV positivo --")
    print(f"Cada unidad apostada pierde de media 2/38 = {pct(2 / 38, 2)} (cinco números: {pct(3 / 38, 2)}).")
    print("El saldo es una supermartingala, así que para cualquier forma de apostar (subir, bajar, cambiar de")
    print("apuesta, parar cuando sea):  E[saldo final] <= S − 0,0526 × E[total apostado] < S.")
    print("Igualdad si no se usa la de cinco números (pierde 3/38). E[total apostado] es siempre finito, como")
    print("mucho S / 0,0526 = 19·S, porque no se puede apostar lo que no se tiene.")
    print("Si se para al llegar a G o al arruinarse: P(meta) <= S/G. El techo S/G solo se tocaría con un juego")
    print("justo. Lo único que acerca P(meta) al techo es apostar MENOS en total: pocas apuestas grandes y")
    print("de pago alto. Ningún sistema (martingala, D'Alembert, Fibonacci…) cambia el signo del EV.\n")
    print(f"Columnas: P(meta); apuestas = número medio de apuestas hasta acabar; tiempo = apuestas × {SEG_GIRO} s;")
    print("apostado = total apostado medio (fichas); sube* = saldos en los que la política sube la apuesta")
    print("justo después de perder; 1.ª apuesta = lo que hace en el saldo inicial (tipo y unidades).")
    print("Óptima = la mejor política con UNA apuesta de ruleta por giro. Combinando varias apuestas en el mismo")
    print("giro o jugando blackjack se puede sacar algo más (ver la sección 1); eso no se busca aquí.\n")

    # 1. comprobación con lo calculado el 20-12
    S, G, tope = 349, 1000, 20
    print(f"-- 1. Comprobación: S = 349, G = 1.000, tope 20 (techo S/G = {pct(S / G, 1)}) --")
    print(CABECERA)
    for nombre, pol in (("pleno 12 fijo", fija(T["pleno"], 12, G)), ("pleno 20 fijo", fija(T["pleno"], 20, G)),
                        ("caballo 20 fijo", fija(T["caballo"], 20, G)), ("pleno justo", bold(T["pleno"], G, 20)),
                        ("bold sencilla sin tope", bold(T["sencilla"], G))):
        r = resumen(pol, G, S)
        assert abs(r["P"] - ANTES[nombre]) < 1e-9 and r["X"] < S, (nombre, r["P"])
        print(linea_tabla(nombre, r, ANTES[nombre]))
    for nombre, b in (("BJ 5 fijo (dobla)", 5), ("BJ 20 fijo (sin doblar)", 20)):
        r = evaluar(*saltos_bj(b, G, tope), G)
        assert abs(r["P"][S] - ANTES[nombre]) < 1e-9, (nombre, r["P"][S])
        print(f"  {nombre:34s} {pct(r['P'][S], 4):>11s} {dec(r['T'][S], 1):>9s} {dec(r['T'][S] * SEG_MANO / 3600, 2):>7s} h"
              f"  ({SEG_MANO} s/mano)  antes {pct(ANTES[nombre], 4)} (dif {sci(abs(r['P'][S] - ANTES[nombre]))})")
    print("    (blackjack de casino.py SIN el bug B17: A,A y luego un 10 cuenta como 22 y se pierde; con B17 el EV")
    print("    por mano es algo peor, ver lab/blackjack_b17, y estas P(meta) son algo menores)")
    opt, res1, _, ev = optimizar(G, tope, TODOS)
    r = resumen(opt, G, S, ev)
    print(linea_tabla("óptima, 1 apuesta por giro", r))
    print(f"    (el 20-12, con dos apuestas a la vez y blackjack: {pct(ANTES_OPT, 4)}; aquí una apuesta por giro)")
    opt2, res2, _, ev = optimizar(G, None, TODOS)
    r2 = resumen(opt2, G, S, ev)
    assert r2["P"] >= ANTES_OPT_SIN_TOPE - 1e-9
    print(linea_tabla("óptima sin tope, 1 apuesta/giro", r2))
    print(f"    (el 20-12, sin tope y solo 4 tipos: {pct(ANTES_OPT_SIN_TOPE, 4)})")
    print("  «Sin tope» con meta 1.000.000: ninguna apuesta pasa de 500.000, el máximo anotado en FINDINGS.md.")
    print("  Nota: la cifra exacta del pleno fijo de 12.000 es 27,596 % (run2.txt; ESTRATEGIA_1M.md la redondea a")
    print("  27,60 %); el 27,557 % de mc_run.txt es la simulación de Monte Carlo.\n")

    # 2-3. tablas desde 500.000
    S = 500
    print("-- 2. Desde 500.000 (S = 500) --")
    print("Topes por apuesta: 20.000 = la regla propia antigua (ESTRATEGIA_1M.md); 100.000 = máximo de la mesa")
    print("de sillas negras; 500.000 = máximo anotado en FINDINGS.md, el más alto visto. Nada pasa de 500.000.")
    print("La óptima no es única (hay empates exactos entre apuestas): sube* y 1.ª apuesta son los de una")
    print("de ellas.")
    certificados, difs, cuadro, n_pleno = [res1, res2], [], [], 0
    for G in (1000, 2000, 5000):
        for tope in (20, 100, 500):
            filas, se = tabla(S, G, tope)
            print(f"\nMeta {miles(G * 1000)}, tope {miles(tope * 1000)}"
                  f"   (techo S/G = {pct(S / G, 1)})")
            print(CABECERA)
            for nombre, r in filas:
                assert r["P"] < S / G and r["X"] < S      # ninguna política gana de media
                print(linea_tabla(nombre, r))
            op, al, bo, pj = (r for _, r in filas[:4])
            dif = np.abs(se["Pv"] - bo["Pv"]).max()
            difs.append(dif)
            certificados += [op["res"], al["res"], se["res"]]
            cuadro.append((G, tope, bo["P"], pj["P"], op["P"]))
            n_pleno += op["inicio"].startswith("pleno")
            print(f"    la óptima usa (n.º de saldos): {uso(op['pol'], G)}")
            print(f"    óptima entre sencillas − bold play: máx. {dif:.0e} en todos los saldos;"
                  f" limitarse a lo alcanzable cuesta {puntos(op['P'] - al['P'], 4)}")
    res = max(certificados)
    print(f"\nResiduo de Bellman máximo de las óptimas: {sci(res)} (max_a Q − V). Con una apuesta por giro, el")
    print("óptimo verdadero supera a la óptima hallada como mucho en (residuo + 2·1e-12) × E[apuestas del óptimo]")
    print(f"<= (residuo + 2e-12) × 19·S = {sci((res + 2e-12) * 19 * S)} en P(meta): por debajo del redondeo de las"
          " tablas.")
    print("* La regla de la misión prohíbe subir el riesgo tras una mala racha: las políticas con sube* > 0")
    print("  la rompen.\n")

    print("-- 3. Bold play frente al óptimo --")
    print("Dubins y Savage: en un juego desfavorable a la par (1:1) y sin tope, bold play (apostar todo o lo justo")
    print("para llegar) es óptimo. Comprobado aquí con unidades de 1.000 y también con tope: la óptima entre")
    print(f"sencillas da la misma P(meta) que bold play en todos los saldos (máx. diferencia {max(difs):.0e} en")
    print("los 9 casos).")
    print("Pero con 38 casillas la sencilla no es la mejor apuesta. Desde 500.000:")
    print(f"  {'meta':>10s} {'tope':>8s} {'bold sencilla':>14s} {'pleno justo':>12s} {'óptima':>10s}"
          f" {'techo S/G':>10s}")
    for G, tope, b, j, o in cuadro:
        print(f"  {miles(G * 1000):>10s} {miles(tope * 1000):>8s} {pp(b):>14s}"
              f" {pp(j):>12s} {pp(o):>10s} {pct(S / G, 1):>10s}")
    sin = {G: evaluar(*saltos(bold(T["sencilla"], G), G), G)["P"][S] for G in (2000, 5000)}
    opt_sin = {G: optimizar(G, None, TODOS)[3]["P"][S] for G in (2000, 5000)}
    dif_opt = max(abs(opt_sin[G] - o) for G, tope, *_, o in cuadro if tope == 500 and G in opt_sin)
    con = {G: b for G, tope, b, *_ in cuadro if tope == 500}
    mayor = {G: miles(bold(T["sencilla"], G)[1].max() * 1000) for G in sin}
    print(f"Sin ningún tope, bold sencilla daría {pp(sin[2000])} (meta 2.000.000) y {pp(sin[5000])} (meta 5.000.000),")
    print(f"pero apuesta hasta {mayor[2000]} y {mayor[5000]} de golpe, por encima de 500.000, el máximo visto en una")
    print(f"mesa: con ese tope da {pp(con[2000])} y {pp(con[5000])} (tabla de arriba). La óptima sin tope da")
    print(f"{pp(opt_sin[2000])} y {pp(opt_sin[5000])}: lo mismo que con tope 500.000 (dif. máx. {sci(dif_opt)}).")
    hueco = max(o - j for *_, j, o in cuadro)
    print("Con tope bajo, la sencilla necesita cientos de apuestas y la casa se lleva el 5,26 % de cada una; el")
    print("pleno (35:1) llega a la meta con mucho menos apostado en total. Por eso la óptima apuesta sobre todo al")
    print(f"pleno (empieza con un pleno en {n_pleno} de los 9 casos) y el «pleno justo» (lo justo para llegar si")
    print(f"sale, sin pasar del tope) se queda como mucho a {puntos(hueco, 2)} de ella.\n")

    # 4. fase 3
    t = T["caballo"]
    v = VENTAJA[t]
    print(f"-- 4. Fase 3: coste de recoger datos con 1.000 por giro al caballo 2/5 desde 500.000 ({SEG_GIRO} s por giro) --")
    caidas, saldo = fase3()
    print(f"  {'giros':>6s} {'horas':>6s} {'pérdida media':>14s} {'sd':>9s} {'ir ganando':>11s}"
          f" {'baja 400k':>10s} {'baja 250k':>10s} {'ruina':>9s}")
    for n, (perd, sd, gan) in saldo.items():
        print(f"  {miles(n):>6s} {dec(n * SEG_GIRO / 3600, 1):>6s} {miles(perd * 1000):>14s} {miles(sd * 1000):>9s}"
              f" {pct(gan, 1):>11s} {pct(caidas[400][n], 2):>10s} {pct(caidas[250][n], 2):>10s}"
              f" {pct(caidas[0][n], 3):>9s}")
    giros_ruina, coste = 500 / v, dec(1000 * v, 1)
    print(f"  Pérdida media = N × 1.000 × 2/38 = {coste} fichas por giro mientras queda saldo (con N = 3.000")
    print("  sale algo menos porque a veces el saldo se acaba antes). Ir ganando = saldo por encima de 500.000.")
    print(f"  Giros esperados hasta la ruina: 500 / (2/38) = {miles(giros_ruina)} (Wald; exacto porque se baja de")
    print(f"  1 en 1), unas {dec(giros_ruina * SEG_GIRO / 3600, 0)} h de juego a {SEG_GIRO} s por giro.")
    print(f"  La columna ruina sale de la cadena exacta; el teorema del tiempo de llegada (ruina()) da lo mismo:"
          f" {pct(ruina(500, 1000, PROB[t], PAGO[t]), 3)} a los 1.000 giros.")
    print("  El caballo 2/5 es la apuesta alcanzable de menos varianza (17:1 frente al 35:1 del pleno): el coste")
    print("  medio por giro es el mismo con cualquier apuesta (2/38 de lo apostado), solo cambia cuánto oscila.\n")

    print("-- Qué significan estos números --")
    print("Ninguna política hace el EV positivo: en todas las tablas P(meta) queda por debajo de S/G y el saldo")
    print("final esperado es menor que el inicial. La mejor forma de intentar una meta es la más corta (pocas")
    print("apuestas grandes al pleno), y aun así lo más probable es perderlo todo. Recoger datos en la fase 3")
    print(f"cuesta {coste} fichas de media por giro: 3.000 giros ≈ {miles(saldo[3000][0] * 1000)} fichas"
          f" (sd {miles(saldo[3000][1] * 1000)}) y {dec(3000 * SEG_GIRO / 3600, 0)} h.")
    print("Solo un generador predecible o sesgado, un fallo del juego a favor del jugador o un jackpot conocido")
    print("y grande podrían cambiar esto, y ninguno está demostrado.")
    print(f"\n({dec(time.time() - t0, 1)} s)")


# ---------- autotest ----------
def _denso(Y, A, G, apostado):
    """Solución directa con np.linalg.solve, solo para comprobar evaluar() en casos pequeños."""
    tr = np.arange(1, G)
    M = np.zeros((G + 1, G + 1))
    c = np.zeros((4, G + 1))
    for k in range(len(Y)):
        for x in tr:
            y, a = Y[k, x], A[k, x]
            if y >= G:
                c[0, x] += a
                c[2, x] += a * y
            elif y > 0:
                M[x, y] += a
    c[1, tr], c[3, tr] = 1, apostado[tr]
    sol = np.linalg.solve(np.eye(G - 1) - M[np.ix_(tr, tr)], c[:, tr].T)
    return sol.T


def _selftest():
    t0 = time.time()
    rng = np.random.default_rng(1)
    # evaluar() frente a la solución directa: ruleta con tipos y tamaños al azar y blackjack fijo
    G = 60
    x = np.arange(G + 1)
    pol = rng.integers(0, len(NOMBRES), G + 1), np.minimum(x, rng.integers(1, 9, G + 1))
    assert all(np.array_equal(u, v) for u, v in zip(saltos_bj(3, G, 10), saltos_bj(3, G, None)))
    for Y, A, ap in ((*saltos(pol, G), pol[1]), (*saltos_bj(3, G, 10), np.minimum(x, 3))):
        r, ref = evaluar(Y, A, G, ap), _denso(Y, A, G, ap)
        for i, k in enumerate("PTXW"):
            assert np.allclose(r[k][1:G], ref[i], rtol=1e-10, atol=1e-12), k
    # blackjack: reparto que suma 1 y EV igual al de casino.py
    import casino as C
    assert abs(sum(dist_bj(True).values()) - 1) < 1e-12 and abs(sum(dist_bj(False).values()) - 1) < 1e-12
    assert abs(sum(k * v for k, v in dist_bj(True).items()) - C.house_edge()) < 1e-12
    # identidad de la supermartingala: E[saldo final] = S − ventaja × E[total apostado]
    G = 300
    for pol in (fija(T["pleno"], 7, G), bold(T["sencilla"], G, 25), fija(T["cinco"], 3, G)):
        r = evaluar(*saltos(pol, G), G, apostado=pol[1])
        assert np.allclose(r["X"][1:G], np.arange(1, G) - VENTAJA[pol[0][0]] * r["W"][1:G], atol=1e-8)
    # Dubins-Savage con unidades: bold play = óptimo entre sencillas, en todos los saldos (sin tope y con tope)
    for tope in (None, 7):
        pol, res, _, ev = optimizar(G, tope, [T["sencilla"]])
        P_opt = ev["P"]
        P_bold = evaluar(*saltos(bold(T["sencilla"], G, tope), G), G)["P"]
        assert np.abs(P_opt - P_bold).max() < 1e-9 and res < 1e-10
    # óptima con todos los tipos: >= bold, <= techo S/G, y la política es mejor que cualquier apuesta suelta
    pol, res, _, ev = optimizar(G, 20, TODOS)
    P = ev["P"]
    assert (P[1:G] <= np.arange(1, G) / G + 1e-12).all() and (P >= P_bold - 1e-12).all() and res < 1e-10
    # optimizar() frente a fuerza bruta: iteración de valores con los 8 tipos y todos los tamaños 1..min(x, tope),
    # sin la restricción de «lo justo». Desde abajo (V = 0) y desde arriba (V = x/G, supersolución porque ningún
    # tipo es favorable): las dos acotan el óptimo y deben coincidir con optimizar().
    G, tope = 60, 7
    xs, ss = np.arange(1, G)[:, None, None], np.arange(1, tope + 1)
    p, m = PROB[:, None], PAGO[:, None]
    gana, pierde, vale = np.minimum(xs + m * ss, G), np.maximum(xs - ss, 0), ss <= xs
    abajo, arriba = np.zeros(G + 1), np.arange(G + 1) / G
    abajo[G] = 1
    for _ in range(100_000):
        for V in (abajo, arriba):
            V[1:G] = np.where(vale, p * V[gana] + (1 - p) * V[pierde], -1).max((1, 2))
        if (arriba - abajo).max() < 1e-13:
            break
    P_opt = optimizar(G, tope, TODOS)[3]["P"]
    assert np.abs(P_opt - abajo).max() < 1e-10 and np.abs(P_opt - arriba).max() < 1e-10
    # comprobación con el 20-12: pleno 12.000 fijo de 349.000 a 1.000.000
    r = resumen(fija(T["pleno"], 12, 1000), 1000, 349)
    assert abs(r["P"] - ANTES["pleno 12 fijo"]) < 1e-9
    # fase 3: E[saldo tras N] = S − (2/38)·Σ_{n<N} P(seguir vivo tras n giros) (Wald) y caídas ordenadas
    Ns = range(1, 301)
    caidas, saldo = fase3(S=30, Ns=Ns, umbrales=(20, 0))
    vivos = 1 + sum(1 - caidas[0][n] for n in Ns[:-1])
    assert abs(saldo[300][0] - VENTAJA[T["caballo"]] * vivos) < 1e-9
    assert all(caidas[20][n] >= caidas[0][n] for n in Ns) and 0 < caidas[0][300] < 1
    # ruina() por el teorema del tiempo de llegada = cadena exacta de fase3, con caballo y con pleno
    for t in (T["caballo"], T["pleno"]):
        cadena = fase3(S=30, Ns=Ns, umbrales=(0,), t=t)[0][0]
        assert all(abs(ruina(30, n, PROB[t], PAGO[t]) - cadena[n]) < 1e-12 for n in Ns), NOMBRES[t]
    assert abs(ruina(500, 1000, PROB[T["caballo"]], 17) - 1.0308e-4) < 1e-8    # fase 3: 0,010 % a los 1.000 giros
    return (f"ok: evaluar = solución directa (1e-10), BJ = casino.py, identidad E[X] = S − v·W, bold = óptimo"
            f" en sencillas, optimizar = fuerza bruta (8 tipos), pleno 12k = {pct(r['P'])}, fase 3 cuadra con Wald,"
            f" ruina exacta = cadena;"
            f" {dec(time.time() - t0, 1)} s")


if __name__ == "__main__":
    informe()
