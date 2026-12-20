"""Blackjack con el fallo B17 de GTAHUB, sobre el motor exacto de casino.py (sin modificarlo).

B17 (FINDINGS.md, mano 137): con el par inicial A,A, una carta de valor 10 se cuenta como 22 y la mano
se da por perdida. Modos de contar un par inicial A,A:
  correcto  como debe ser (12 blando).
  b17       alcance mínimo (solo lo visto): si la 3.ª carta vale 10 se cuenta 22 (pasada; al doblar se pierde
            el doble). El resto de la mano se cuenta bien.
  duro12    alcance amplio: el par A,A queda como 12 duro toda la mano (el as blando se pierde). Es lo que da la
            hipótesis de FINDINGS («12 con un as ya reducido»).
Los dos cuadran con la mano 137 y con las manos 6 y 41 (ases que llegan después, bien contados): no se sabe cuál es.
Supuesto: las manos 6 y 41 (verde-1, mañana) y la 137 (morada-1, tarde) corren el mismo código.
El crupier admite los mismos modos (nada observado: escenario hipotético) y una cota, «siempre»:
el crupier que empieza con A,A se pasa siempre.

Uso: python -m lab.blackjack_b17
"""
import math
import re
import sys
import time
from collections import defaultdict
from contextlib import contextmanager
from functools import cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import casino as C  # noqa: E402
from lab.meta import SEG_MANO  # noqa: E402  s por mano de blackjack (ESTRATEGIA_1M.md)

AS, DIEZ = 11, 10
P_AA = C.P[AS] ** 2                       # 1/169: par inicial A,A
P_AA_DIEZ = P_AA * C.P[DIEZ]              # 4/2197: A,A y luego una carta de valor 10
CARTAS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]  # carta visible del crupier, en el orden de casino.chart()
ESCENARIOS = [(m, pk) for m in ("b17", "duro12") for pk in (True, False)]  # lo que no se sabe del jugador
ACCIONES = "SHhD"                         # jugadas con A,A (ver jugadas_aa)
RANGO = re.compile(r"(10|[2-9AJQK])[SHDC]?")  # cartas escritas en HANDS.csv («A», «10S», «K», ...)


def carta(c):
    return "A" if c == AS else str(c)


def pct(x, d=3):
    return f"{x * 100:+.{d}f} %".replace(".", ",")


def num(x, d=4, signo="+"):
    return f"{x:{signo}.{d}f}".replace(".", ",")


def miles(n):
    return f"{n:,.0f}".replace(",", ".")


# ---------------- reglas y crupier (cambios temporales del estado de casino.py) ----------------
@contextmanager
def reglas(**cambios):
    """Cambia casino.RULES mientras dura el bloque (y limpia la caché de best, que depende de ellas)."""
    guardadas = dict(C.RULES)
    C.RULES.update(cambios)
    C.best.cache_clear()
    try:
        yield
    finally:
        C.RULES.clear()
        C.RULES.update(guardadas)
        C.best.cache_clear()


def _crupier_aa(modo, h17):
    """Totales finales del crupier que empieza con A,A, como en casino.dealer_from: ((total, prob), ...)."""
    if modo == "siempre":
        return (("bust", 1.0),)
    if modo == "duro12":
        return C.dealer_from(12, False, h17)
    res = defaultdict(float)
    for r, p in C.P.items():  # modo b17
        for k, v in (("bust", 1.0),) if r == DIEZ else C.dealer_from(2 + C.val(r), True, h17):
            res[k] += p * v
    return tuple(res.items())


@contextmanager
def crupier(modo):
    """Sustituye casino.dealer_dist por una versión con el fallo del crupier mientras dura el bloque."""
    original = C.dealer_dist
    if modo != "correcto":
        @cache
        def dist(up, h17):
            res, pbj = defaultdict(float), 0.0
            for h, p in C.P.items():
                if {up, h} == {DIEZ, AS}:
                    pbj += p
                    continue
                sub = _crupier_aa(modo, h17) if up == h == AS else C.dealer_from(C.val(up) + C.val(h), AS in (up, h), h17)
                for k, v in sub:
                    res[k] += p * v
            return {k: v / (1 - pbj) for k, v in res.items()}, pbj
        C.dealer_dist = dist
    C.best.cache_clear()
    try:
        yield
    finally:
        C.dealer_dist = original
        C.best.cache_clear()


# ---------------- jugador con A,A ----------------
def opciones_aa(up, modo):
    """Reparto del neto de A,A contra `up` por acción (S, H, D), sin BJ del crupier y con juego óptimo después."""
    if modo == "correcto":
        return C.best(2, True, 2, 0, up)[1]
    if modo == "duro12":
        return C.best(12, False, 2, 0, up)[1]
    pedir, doblar = defaultdict(float), defaultdict(float)
    for r, p in C.P.items():
        if r == DIEZ:  # B17: 1+1+10 se cuenta 22
            pedir[-1] += p
            doblar[-2] += p
            continue
        a, o = C.best(2 + C.val(r), True, 3, 0, up)
        for k, v in o[a].items():
            pedir[k] += p * v
        for k, v in C.stand_dist(C.tot(2 + C.val(r), True), up).items():
            doblar[2 * k] += p * v
    return {"S": C.stand_dist(12, up), "H": dict(pedir), "D": dict(doblar)}


def evs_aa(up, modo):
    """EV de cada acción con A,A contado desde el reparto (BJ del crupier incluido), con las RULES activas."""
    _, pbj = C.dealer_dist(up, C.RULES["h17"])
    sin_peek = not C.RULES["peek"]  # sin peek, el doble se pierde entero contra un BJ oculto
    return {a: (1 - pbj) * C.ev(d) - pbj * (2 if sin_peek and a == "D" else 1) for a, d in opciones_aa(up, modo).items()}


def ev_juego(jugador="correcto", jugada_aa=None):
    """EV por mano del juego entero (unidades de apuesta) con las RULES y el crupier activos.
    Solo cambia la fila A,A respecto a casino.house_edge(). jugada_aa: {up: acción de jugadas_aa} fija;
    None = la óptima. La H de la tabla de casino.py es pedir y seguir como blanda."""
    assert C.RULES["max_split"] == 0, "con separar, A,A se separaría: este cálculo no lo cubre"
    delta = 0.0
    for up, pu in C.P.items():
        ok = evs_aa(up, "correcto")
        e = ok if jugador == "correcto" else jugadas_aa(up, jugador)
        a = jugada_aa[up] if jugada_aa else max(e, key=e.get)
        delta += pu * P_AA * (e[a] - max(ok.values()))
    return C.house_edge() + delta


def pago_natural_neutro(ev):
    """Pago del natural (x:1) que llevaría a 0 un EV `ev` calculado con las reglas y el crupier activos.
    El EV es lineal en el pago y la estrategia no depende de él."""
    pend = sum(pu * 2 * C.P[DIEZ] * C.P[AS] * (1 - C.dealer_dist(up, C.RULES["h17"])[1]) for up, pu in C.P.items())
    return C.RULES["bj_pay"] - ev / pend


def _accion(duro, n, up, plan):
    """Jugada tras pedir con A,A (duro = total con todos los ases a 1) según el plan del jugador:
    'b17' = la mano como blanda (BLANDAS), 'duro12' = como 12 duro (DURAS). Si el juego no da por pasada una mano
    que duro12 daría por pasada, duro12 queda descartado y se juega con la cuenta correcta."""
    if plan == "duro12" and duro + 10 <= 21:
        return C.best(duro + 10, False, n, 0, up)[0]
    return C.best(duro, True, n, 0, up)[0]


def ev_pedir_aa(up, verdad, plan):
    """EV (sin BJ del crupier) de pedir con A,A si el juego cuenta según `verdad` y el jugador sigue el `plan`."""
    @cache
    def g(duro, n):  # mano viva
        t = C.tot(duro, True) if verdad == "b17" else duro + 10
        if _accion(duro, n, up, plan) != "H":
            return C.ev(C.stand_dist(t, up))
        return sum(p * (-1 if duro + C.val(r) + (10 if verdad == "duro12" else 0) > 21 else g(duro + C.val(r), n + 1))
                   for r, p in C.P.items())
    return sum(p * (-1 if r == DIEZ else g(2 + C.val(r), 3)) for r, p in C.P.items())


def jugadas_aa(up, verdad):
    """EV desde el reparto de las 4 jugadas posibles con A,A: S, D, H (pedir y seguir como blanda), h (como 12 duro)."""
    e = evs_aa(up, verdad)
    _, pbj = C.dealer_dist(up, C.RULES["h17"])
    e["H"], e["h"] = ((1 - pbj) * ev_pedir_aa(up, verdad, plan) - pbj for plan in ("b17", "duro12"))
    return e


def filas_aa():
    """Filas de A,A (una jugada por carta del crupier) cuando no se sabe cuál de los 4 ESCENARIOS es el verdadero.
    Coste de una fila en un escenario = puntos por mano que pierde frente a la jugada óptima de ese escenario.
      minimax: menor coste máximo. El escenario verdadero es uno y el mismo en todas las celdas, así que no basta con
               elegir celda a celda: se buscan las 4^10 filas por fuerza bruta (vectorizado, < 1 s).
      media:   menor coste medio con los 4 escenarios igual de probables (sí se elige celda a celda).
    Devuelve ({'minimax': fila, 'media': fila}, evs, coste) con coste(fila) -> {escenario: puntos por mano}."""
    # ponytail: solo dos planes puros tras pedir (blanda o dura); un plan mixto estado a estado sería un minimax completo
    evs = {}
    for modo, peek in ESCENARIOS:
        with reglas(peek=peek):
            for up in CARTAS:
                evs[modo, peek, up] = jugadas_aa(up, modo)
    reg = np.array([[[C.P[u] * P_AA * (max(evs[(*t, u)].values()) - evs[(*t, u)][a]) for a in ACCIONES]
                     for u in CARTAS] for t in ESCENARIOS])  # [escenario, carta, jugada]
    idx = np.indices((len(ACCIONES),) * len(CARTAS), dtype=np.uint8).reshape(len(CARTAS), -1)
    costes = np.zeros((len(ESCENARIOS), idx.shape[1]))
    for i in range(len(CARTAS)):
        costes += reg[:, i, idx[i]]
    mejor = idx[:, costes.max(axis=0).argmin()]
    filas = {"minimax": {u: ACCIONES[a] for u, a in zip(CARTAS, mejor)},
             "media": {u: ACCIONES[a] for u, a in zip(CARTAS, reg.mean(axis=0).argmin(axis=1))}}

    def coste(fila):
        return {t: sum(reg[k, i, ACCIONES.index(fila[u])] for i, u in enumerate(CARTAS)) for k, t in enumerate(ESCENARIOS)}
    return filas, evs, coste


def p_distingue(up, plan):
    """P(una mano A,A contra up, en la que se pide, distingue b17 de duro12): tras una 3.ª carta que no vale 10
    se sigue pidiendo según `plan` y el total con ases a 1 llega a 12 o más (duro12 la daría por pasada)."""
    @cache
    def f(duro, n):
        if duro >= 12:
            return 1.0
        if _accion(duro, n, up, plan) != "H":
            return 0.0
        return sum(p * f(duro + C.val(r), n + 1) for r, p in C.P.items())
    return sum(p * f(2 + C.val(r), 3) for r, p in C.P.items() if r != DIEZ)


def manos_95(p):
    """Manos para ver el suceso de probabilidad p al menos una vez con un 95 % de probabilidad."""
    return math.ceil(math.log(0.05) / math.log1p(-p))


def p_vivo(up):
    """P(el jugador no se pasa) con juego óptimo contra `up`, sin BJ del crupier. Tras pasarse el jugador, el crupier
    no juega su mano (manos 16 y 90); tras un natural sí (mano 129), así que el natural cuenta como viva.
    No incluye el B17 del jugador (cambiaría el resultado como mucho en 1/169 · 4/13)."""
    @cache
    def pasa(duro, as_, n):
        a = C.best(duro, as_, n, 0, up)[0]
        if a == "S":
            return 0.0
        res = 0.0
        for r, p in C.P.items():
            d, s = duro + C.val(r), as_ or r == AS
            res += p * (1.0 if C.tot(d, s) > 21 else pasa(d, s, n + 1) if a == "H" else 0.0)
        return res
    return 1 - sum(p1 * p2 * pasa(C.val(c1) + C.val(c2), AS in (c1, c2), 2)
                   for c1, p1 in C.P.items() for c2, p2 in C.P.items() if {c1, c2} != {DIEZ, AS})


def datos_bj():
    """Recuento de datos/HANDS.csv: manos de blackjack, pares A,A del jugador, manos con as del crupier arriba,
    cuántas de ellas con la oculta vista y cuántas de esas con A,A."""
    manos = [r for r in C.read_hands() if r["game"] == "bj"]
    aa = sum(RANGO.findall(r["player_cards"])[:2] == ["A", "A"] for r in manos)
    con_as = [r["dealer_visible"] for r in manos if RANGO.findall(r["dealer_visible"])[:1] == ["A"]]
    vistas = [d for d in con_as if not re.search("no vist|sin ver", d)]
    return len(manos), aa, len(con_as), len(vistas), sum(RANGO.findall(d)[:2] == ["A", "A"] for d in vistas)


def _celdas(tabla):
    """{(fila, carta del crupier): acción} a partir del texto de casino.chart()."""
    return {(l[:6].strip(), up): a for l in tabla.splitlines()
            if not l.startswith(" " * 6) and len(l[6:].split()) == 10
            for up, a in zip(CARTAS, l[6:].split())}


# ---------------- informe ----------------
def informe():
    t0 = time.perf_counter()
    he = C.house_edge()
    jugada_tabla = {up: C.decide([AS, AS], up)["action"] for up in CARTAS}
    print("BLACKJACK CON EL FALLO B17 (GTAHUB Orion) — cálculo exacto, baraja infinita, motor de casino.py\n")
    print("Hechos (observados): S17, natural 1:1, sin separar, sin seguro, sin rendición, doblar con 2 cartas.")
    print("  B17 visto 1 vez: mano 137, A,A contra 8, pide, sale K -> el juego marca 22 y cobra la pérdida.")
    print("  Manos 6 (5,K,A,A) y 41 (9,5,A,A): ases que llegan después se cuentan bien.")
    print("Supuestos: baraja infinita; peek (doblar contra un BJ oculto pierde solo 1; sin probar, ver §3);")
    print("  que doblar A,A + 10 pierda el doble; el alcance de B17 más allá de la 3.ª carta (b17 frente a duro12);")
    print("  las manos 6 y 41 se jugaron en verde-1 (mañana) y la 137 en morada-1 (tarde): descartar el fallo general")
    print("  de dos ases supone el mismo código en las dos mesas; el fallo del crupier (§2), que no se ha visto nunca;")
    print("  y que B17 sea determinista (visto 1 sola vez): si lo es, un solo caso bien visto confirma o descarta cada")
    print("  hipótesis (§5); si fuera intermitente (estado de manos anteriores, código distinto por mesa) harían falta más.")
    print("Aquí no hay contrastes estadísticos (ningún p-valor, nada que corregir con Holm): es cálculo exacto")
    print("bajo reglas fijas.\n")

    print("§1. A,A contra cada carta del crupier (peek supuesto). EV por acción en unidades de apuesta, desde el reparto")
    print("  Juego óptimo después de pedir, sabiendo cómo cuenta el juego (§4 trata el caso de no saberlo).")
    print(" Crup | correcto        | b17 (mínimo): S, H, D -> jugada      | duro12 (amplio): S, H, D -> jugada")
    for up in CARTAS:
        ok = evs_aa(up, "correcto")
        cols = []
        for modo in ("b17", "duro12"):
            e = evs_aa(up, modo)
            cols.append(" ".join(num(e[a]) for a in "SHD") + f" -> {max(e, key=e.get)}")
        a_ok = max(ok, key=ok.get)
        print(f"  {carta(up):>3} | {a_ok} {num(ok[a_ok])}       | {cols[0]:<36} | {cols[1]}")
    print(f"\n  EV del juego por mano: sin fallo {pct(he)}")
    for modo in ("b17", "duro12"):
        viejo, nuevo = ev_juego(modo, jugada_tabla), ev_juego(modo)
        print(f"  {modo:<6}: jugando A,A como la tabla de casino.py {pct(viejo)} ({num((viejo - he) * 100, 3)} puntos);"
              f" con A,A corregida {pct(nuevo)} ({num((nuevo - he) * 100, 3)} puntos)")
    print(f"  Una mano A,A sale 1 de cada 169 (≈ {169 * SEG_MANO / 60:.0f} min a {SEG_MANO} s por mano): el fallo cuesta poco en total.")

    print("\n§2. Escenario hipotético (sin confirmar): el crupier con A,A inicial también cuenta mal")
    print("  EV por mano. Filas: cómo se cuenta el A,A del jugador; columnas: el del crupier ('siempre' = cota: se pasa siempre)")
    modos_c = ("correcto", "b17", "duro12", "siempre")
    print("  jugador \\ crupier  " + "".join(f"{m:>12}" for m in modos_c))
    tabla_base = C.chart()
    for jug in ("correcto", "b17", "duro12"):
        celdas = []
        for mc in modos_c:
            with crupier(mc):
                celdas.append(pct(ev_juego(jug)))
        print(f"  {jug:<18} " + "".join(f"{x:>12}" for x in celdas))
    with crupier("b17"):
        cambios = [f"{f} contra {carta(u)}: {a} -> {b}" for ((f, u), a), b
                   in zip(_celdas(tabla_base).items(), _celdas(C.chart()).values()) if a != b]
        neutro_b17 = pago_natural_neutro(ev_juego("b17"))
    with crupier("siempre"):
        he_cota = C.house_edge()
        neutro_cota = pago_natural_neutro(ev_juego("b17"))
        with reglas(bj_pay=1.5, max_split=1):
            he_tapete = C.house_edge()
    print(f"  Cambios de estrategia del jugador con el fallo b17 del crupier: {', '.join(cambios) or 'ninguno'}.")
    e_jug = ev_juego("b17")
    with crupier("b17"):
        e_ambos = ev_juego("b17")
    print(f"  Si los dos usan la misma función (b17/b17), el fallo del crupier devuelve el"
          f" {(e_ambos - e_jug) / (he - e_jug) * 100:.0f} % de lo que quita el del jugador.")
    print(f"  Ni la cota lo hace rentable: como mucho {pct(he_cota)} con el jugador sin fallo"
          f" ({num((he_cota - he) * 100, 3)} puntos, cuando harían falta {num(-he * 100, 3, '')}).")
    print(f"  Para EV = 0, con el B17 del jugador, el natural tendría que pagar {num(neutro_b17, 3, '')}:1 con el fallo b17"
          f" del crupier ({num(neutro_cota, 3, '')}:1 con la cota); hoy paga 1:1.")
    print(f"  Con las reglas del tapete (3:2 y separar una vez), la cota y el jugador sin fallo: {pct(he_tapete)}"
          f" ({'rentable' if he_tapete > 0 else 'tampoco es rentable'}).")
    print("  Y eso exigiría además que el juego cambiara dos reglas comprobadas en contra (B1 y B3).")

    print("\n§3. Sensibilidad a la regla sin probar: doblar contra un BJ oculto (peek=False: se pierde el doble)")
    print("  modo      con peek      sin peek    diferencia")
    for modo in ("correcto", "b17", "duro12"):
        con = ev_juego(modo)
        with reglas(peek=False):
            sin = ev_juego(modo)
        print(f"  {modo:<8} {pct(con):>10} {pct(sin):>12} {num((sin - con) * 100, 3):>10} puntos")
    filas, evs, coste = filas_aa()
    fila = filas["minimax"]
    print("  Jugada óptima con A,A por escenario:")
    print("  escenario        " + " ".join(f"{carta(u):>2}" for u in CARTAS))
    for m, pk in ESCENARIOS:
        print(f"  {m:<6} {'con' if pk else 'sin'} peek   " + " ".join(
            f"{max(evs[m, pk, u], key=evs[m, pk, u].get):>2}" for u in CARTAS))

    print("\n§4. Tabla para la fase 3 si se juega blackjack (solo cambia la fila A,A)")
    print("  No se sabe si el juego cuenta b17 o duro12, ni si hay peek. Para A,A se elige, entre S, D, H (pedir y")
    print("  seguir como blanda) y h (pedir y seguir como 12 duro), la fila de menor coste máximo en los 4 escenarios")
    print("  (minimax, buscada entre las 4^10 filas: el escenario verdadero es el mismo en todas las celdas).")
    nueva = " ".join(f"{fila[u]:>2}" for u in CARTAS)
    print("\n".join("  " + (l[:6] + nueva if l.startswith("  A,A ") else l) for l in tabla_base.splitlines()))
    cambios = [f"contra {carta(u)}: {jugada_tabla[u]} -> {fila[u]}" for u in CARTAS if fila[u] != jugada_tabla[u]]
    print(f"  Cambios respecto a casino.py (H allí = pedir y seguir como blanda): {', '.join(cambios) or 'ninguno'}.")
    print("  H = pedir y seguir la mano como blanda (tabla BLANDAS); h = pedir y seguir como 12 duro (12 + cartas, DURAS);")
    print("  S = plantarse; D = doblar. Coste en puntos por mano frente a la jugada óptima de cada escenario:")
    candidatas = {"minimax (la de la tabla)": fila,
                  "menor coste medio, escenarios igual de probables": filas["media"],
                  "H en todas (sirve para la prueba de §5)": dict.fromkeys(CARTAS, "H")}
    for nombre, jugada in candidatas.items():
        c = coste(jugada)
        print(f"  {' '.join(f'{jugada[u]:>2}' for u in CARTAS)}  {nombre}: " + "; ".join(
            f"{m} {'con' if pk else 'sin'} peek {num(v * 100, 4, '')}" for (m, pk), v in c.items())
            + f"; máximo {num(max(c.values()) * 100, 4, '')}.")
    print("  El juego sigue siendo de EV negativo: esta tabla es la forma de perder menos, no de ganar.")

    print("\n§5. Frecuencias y cuántas manos hacen falta para ver cada caso al menos una vez con probabilidad 95 %")
    sin_bj = {u: 1 - C.dealer_dist(u, C.RULES["h17"])[1] for u in CARTAS}  # con peek, solo se juega si no hay BJ
    plan = {u: {"H": "b17", "h": "duro12"}.get(fila[u]) for u in CARTAS}  # fila minimax de §4
    p_rep = sum(C.P[u] * sin_bj[u] * P_AA_DIEZ for u in CARTAS if plan[u])
    p_dist = sum(C.P[u] * sin_bj[u] * P_AA * p_distingue(u, plan[u]) for u in CARTAS if plan[u])
    p_dist_h = sum(C.P[u] * sin_bj[u] * P_AA * p_distingue(u, "b17") for u in CARTAS)
    vivo = p_vivo(AS)
    for texto, p in (("jugador A,A (cualquier jugada)", P_AA),
                     ("jugador A,A, pide y sale carta de 10 (repite B17), con la fila de §4", p_rep),
                     ("b17 frente a duro12 (A,A, pide, no sale 10, sigue pidiendo y pasa de 11 con ases a 1),"
                      " con la fila de §4", p_dist),
                     ("lo mismo pidiendo H en todas las A,A", p_dist_h),
                     (f"crupier A,A + carta de 10; juega su mano solo si el jugador no se ha pasado (P = {num(vivo, 4, '')}"
                      " contra A)", P_AA_DIEZ * vivo),
                     ("  lo mismo si el crupier jugara siempre su mano (cota, no es lo observado)", P_AA_DIEZ)):
        n = manos_95(p)
        print(f"  {texto}: 1 de cada {miles(1 / p)} manos; {miles(n)} manos (≈ {num(n * SEG_MANO / 3600, 1, '')} h)")
    print("  El crupier no juega su mano si el jugador se ha pasado (manos 16 y 90: se queda en 15 y en 12); tras un")
    print("  natural del jugador sí la juega (mano 129). Con A,A + 10 el crupier no tiene BJ: el peek no cambia nada.")
    n, aa, n_as, n_vistas, aa_crup = datos_bj()
    print(f"  Datos hasta hoy (HANDS.csv): {aa} par A,A del jugador en {n} manos de blackjack (esperado {num(n / 169, 2, '')});"
          f" A,A inicial del crupier: {aa_crup} visto, pero con as arriba la oculta solo se vio en {n_vistas} de {n_as} manos.")
    print(f"\nTiempo del informe: {num(time.perf_counter() - t0, 2, '')} s")


def _selftest():
    he = C.house_edge()
    assert abs(he + 0.033416) < 1e-5, he
    for up in CARTAS:
        for modo in ("correcto", "b17", "duro12"):
            assert all(abs(sum(d.values()) - 1) < 1e-12 for d in opciones_aa(up, modo).values())
        ok, b = opciones_aa(up, "correcto"), opciones_aa(up, "b17")
        # B17 solo cambia la rama de la 3.ª carta de valor 10: correcto - b17 = P(10) · (EV con 12 duro + 1 o + 2)
        a12, o12 = C.best(12, True, 3, 0, up)
        assert abs(C.ev(ok["H"]) - C.ev(b["H"]) - C.P[DIEZ] * (C.ev(o12[a12]) + 1)) < 1e-12
        assert abs(C.ev(ok["D"]) - C.ev(b["D"]) - C.P[DIEZ] * (2 * C.ev(C.stand_dist(12, up)) + 2)) < 1e-12
        for m in ("b17", "duro12"):  # seguir la tabla del modo verdadero es la jugada óptima de opciones_aa
            assert abs(ev_pedir_aa(up, m, m) - C.ev(opciones_aa(up, m)["H"])) < 1e-12
        assert all(0 <= p_distingue(up, plan) <= 1 - C.P[DIEZ] for plan in ("b17", "duro12"))
        e = {m: max(evs_aa(up, m).values()) for m in ("correcto", "b17", "duro12")}
        assert e["duro12"] <= e["b17"] + 1e-12 <= e["correcto"] + 2e-12  # cada modo pasa la mano en más casos
    for peek in (True, False):
        with reglas(peek=peek):
            assert abs(ev_juego("correcto") - C.house_edge()) < 1e-12
    d_b17 = ev_juego("b17") - he
    assert -0.0015 < d_b17 < -0.0005, d_b17
    # crupier: el reparto suma 1, el contexto se restaura, y el fallo b17 cuadra con una simulación independiente
    with crupier("b17"):
        dd, _ = C.dealer_dist(AS, False)
        assert abs(sum(dd.values()) - 1) < 1e-12 and ev_juego("correcto") > he
    assert C.house_edge() == he
    exacto = dict(_crupier_aa("b17", False))["bust"]
    rng = np.random.default_rng(17)
    n = 200_000
    rangos = np.array([2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 1])  # as = 1 en el total duro
    tercera = rangos[rng.integers(0, 13, n)]
    pasa, duro = tercera == 10, 2 + tercera
    activo = ~pasa
    for _ in range(15):
        total = np.where(duro + 10 <= 21, duro + 10, duro)  # siempre hay as (A,A inicial)
        pide = activo & (total < 17)  # S17
        if not pide.any():
            break
        duro = np.where(pide, duro + rangos[rng.integers(0, 13, n)], duro)
    pasa |= duro > 21
    z = (pasa.mean() - exacto) / math.sqrt(exacto * (1 - exacto) / n)
    assert abs(z) < 5, z
    # fila minimax: ninguna otra fila (las de coste medio y 300 al azar) tiene menor coste máximo
    filas, _, coste = filas_aa()
    cmax = {k: max(coste(f).values()) for k, f in filas.items()}
    cmed = {k: sum(coste(f).values()) for k, f in filas.items()}
    assert cmax["minimax"] <= cmax["media"] + 1e-15 and cmed["media"] <= cmed["minimax"] + 1e-15
    for fila in rng.integers(0, len(ACCIONES), (300, len(CARTAS))):
        assert max(coste({u: ACCIONES[a] for u, a in zip(CARTAS, fila)}).values()) >= cmax["minimax"] - 1e-15
    vivo = p_vivo(AS)  # 0,71035: valor del motor independiente del verificador (jugador se pasa 0,2897)
    assert abs(vivo - 0.710349) < 1e-5 and all(0.5 < p_vivo(u) <= 1 for u in CARTAS), vivo
    n, aa, n_as, n_vistas, _ = datos_bj()
    assert aa >= 1 and n_vistas <= n_as <= n, (n, aa, n_as, n_vistas)  # la mano 137 es un par A,A
    fila = "".join(filas["minimax"][u] for u in CARTAS)
    return (f"ok: EV {pct(he)}, B17 {num(d_b17 * 100, 3)} puntos, crupier A,A b17 se pasa {num(exacto, 4, '')} si juega"
            f" (simulado z = {num(z, 2)}), fila minimax A,A {fila} (coste máx. {num(cmax['minimax'] * 100, 4, '')}),"
            f" jugador vivo contra A {num(vivo, 4, '')}")


if __name__ == "__main__":
    informe()
