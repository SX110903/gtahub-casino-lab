"""Jackpot de las ruletas de GTAHUB: con qué regla y qué valores tendría EV positivo, y cómo averiguar la regla.

Carteles vistos: 3.600.000 en las ruletas de sillas negras (máx. 100.000) y 18.000.000 en las de sillas blancas
de High Limit (máx. 500.000). Nadie ha visto ganar el jackpot ni sabe cómo se gana: todo es hipótesis hasta verlo.

Modelos (s = apuesta, e = EV por ficha de la apuesta, J = jackpot):
  (a) probabilidad fija q por giro con apuesta;
  (b) suceso concreto de probabilidad p por giro (acertar un caballo, un pleno...) con apuesta mínima exigida m;
  (c) progresivo: cada 1.000 apostadas (por cualquiera) suben el bote 1.000·f y lo disparan con probabilidad r;
      al cobrarse vuelve a J0;
  (d) cartel fijo = 36 × apuesta máxima, lo que devuelve un pleno ganado con la máxima: no hay bote.
(a), (b) y (c) caben en una fórmula: EV del giro = s·(e − f_pagada) + q·J, con q la probabilidad de cobrar J en ese
giro ((a) q; (b) p si s ≥ m; (c) r·s/1.000) y f_pagada lo que pone el jugador de su bolsillo para el bote.

Datos: la columna jackpot de datos/GIROS.csv (una lectura del cartel por giro, la anota lab.registro_ruleta).
"""
import math
import time

import numpy as np

from lab.meta import ruina
from lab.registro_ruleta import CONTROLES, CSV_GIROS, FICHA as MIN, MESA, PAUSA_SESION, SEG_GIRO, leer, neto
from lab.ruleta_base import ALCANZABLES, APUESTAS, cargar_giros, casilla, ev, hora

VENTAJA = 2 / 38                     # −e de las apuestas alcanzables (pleno-10, caballo-2-5, caballo-7-8)
MESAS = {"negra": (3_600_000, 100_000), "blanca": (18_000_000, 500_000)}   # (cartel visto, apuesta máxima vista)
PRESUPUESTO = 500_000                # fichas de prueba de la fase 3
PAUSA = PAUSA_SESION.total_seconds()
ALFA = 0.05                          # error de T1 y T3 en toda la fase 3 (familia aparte de la del protocolo)
ALFA_PUNTO = ALFA / len(CONTROLES)   # α de cada punto de control (cota de la unión); Holm entre T1 y T3 dentro


# ---------------------------------------------------------------- economía
def ev_giro(J, q, apuesta="pleno-10", s=MIN, f_pagada=0.0):
    """EV en fichas de un giro con apuesta s y probabilidad q de cobrar J."""
    return s * (ev(apuesta) - f_pagada) + q * J


def equilibrio(x, apuesta="pleno-10", s=MIN, f_pagada=0.0):
    """EV = 0. Con x = q devuelve J*; con x = J devuelve q* (la fórmula es simétrica: q*·J* = s·(f_pagada − e))."""
    return s * (f_pagada - ev(apuesta)) / x


def frac_sobre(x, J0, f, r):
    """Modelo (c): fracción de las apuestas de 1.000 que se hacen con el bote ≥ x (incluida la aportación propia)."""
    k = math.ceil((x - J0) / (MIN * f))
    return 1.0 if k <= 1 else math.exp((k - 1) * math.log1p(-r))


def f_minima(rho, paga_jugador):
    """Modelo (c): f mínima para EV > 0 si el J visto es el típico al cobrarse y J0 = rho·J. No depende de J."""
    if paga_jugador:
        return math.inf if rho == 0 else VENTAJA * (1 - rho) / rho
    return VENTAJA * (1 - rho)


# ---------------------------------------------------------------- estadística (sin scipy)
def _lpmf(i, n, p):
    return math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(p) + (n - i) * math.log1p(-p)


def cola_binomial(k, n, p):
    """P(X ≥ k) exacta, X ~ Bin(n, p)."""
    if k <= 0 or p >= 1:
        return 1.0
    if k > n or p <= 0:
        return 0.0
    if k == 1:
        return -math.expm1(n * math.log1p(-p))
    if k > n * p:                      # cola derecha: sumar hacia arriba, los términos ya decrecen
        tot = 0.0
        for i in range(k, n + 1):
            t = math.exp(_lpmf(i, n, p))
            tot += t
            if t < 1e-17 * tot:
                break
        return min(tot, 1.0)
    return max(0.0, 1.0 - sum(math.exp(_lpmf(i, n, p)) for i in range(k)))


def ic_binomial(k, n, conf=0.95):
    """Intervalo exacto de Clopper-Pearson (bisección). conf=0.90 da la cota de una cola al 95 %."""
    a = (1 - conf) / 2

    def raiz(g):                       # g creciente en p
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if g(mid) < 0 else (lo, mid)
        return (lo + hi) / 2
    bajo = 0.0 if k == 0 else raiz(lambda p: cola_binomial(k, n, p) - a)
    alto = 1.0 if k == n else raiz(lambda p: a - (1 - cola_binomial(k + 1, n, p)))
    return bajo, alto


def holm(ps):
    orden = sorted(range(len(ps)), key=ps.__getitem__)
    out, acc = [0.0] * len(ps), 0.0
    for i, j in enumerate(orden):
        acc = max(acc, min(1.0, (len(ps) - i) * ps[j]))
        out[j] = acc
    return out


def estimar_f(s, dt, dJ, delta=1, cadenas=1):
    """Fracción f de cada apuesta que va al bote, por MCO de ΔJ = f·s + β·dt.

    β (lo que suben el bote los demás por segundo) solo se estima si algún tramo cruza una pausa (dt > 30 min): ese
    tramo lleva una sola apuesta propia y todo lo que apostaron otros en la pausa, y es el que separa β de f. Si no
    hay ninguno, se supone β = 0 y f̂ incluye lo de los demás: T1 no es concluyente (entra con p = 1).
    ET con un mínimo de δ²/6 por el redondeo del cartel.
    Devuelve f̂, ET, p de una cola (H0: f = 0, aprox. normal) y la cota f ≤ (ΣΔJ + δ·cadenas)/Σs, válida sea cual sea
    β porque los demás solo suman.
    """
    s, dt, dJ = (np.asarray(x, float) for x in (s, dt, dJ))
    X = np.column_stack([s, dt]) if (dt > PAUSA).any() else s[:, None]
    coef = np.linalg.lstsq(X, dJ, rcond=None)[0]
    res = dJ - X @ coef
    var = max(res @ res / max(len(dJ) - X.shape[1], 1), delta ** 2 / 6)
    se = math.sqrt(var * np.linalg.inv(X.T @ X)[0, 0])
    return coef[0], se, 0.5 * math.erfc(coef[0] / se / math.sqrt(2)), (dJ.sum() + delta * cadenas) / s.sum()


# ---------------------------------------------------------------- datos de la fase 3
def lecturas(filas=None):
    """Tramos entre dos lecturas seguidas del cartel en GIROS.csv (misma mesa).

    Cada tramo: apuesta propia s (suma de importes desde la lectura anterior), segundos dt y subida ΔJ. Un ΔJ < 0 es
    un reinicio: se cuenta y corta la cadena. También cuenta los pagos por encima de lo normal (jackpot candidato) y
    los aciertos pagados por debajo (f_pagada como descuento; solo llegan al CSV con --forzar), y guarda, por tipo de
    apuesta, el mayor importe de un acierto cobrado con el pago normal (descarta (b) para m ≤ él).
    """
    filas = [f for f in (leer(CSV_GIROS) if filas is None else filas) if f["fuente"] == "apuesta"]
    s, dt, dJ = [], [], []
    reinicios = cobrados = rebajas = 0
    cadenas, aciertos, previa, acum = 0, {}, None, 0
    for f in filas:
        numero, importe = casilla(f["numero"]), int(f["importe"])
        exceso = int(f["saldo_despues"]) - int(f["saldo_antes"]) - neto(f["apuesta"], numero, importe)
        acierto = numero in APUESTAS[f["apuesta"]][0]
        cobrados += exceso > 0
        rebajas += exceso < 0 and acierto
        if exceso == 0 and acierto:
            aciertos[f["apuesta"]] = max(aciertos.get(f["apuesta"], 0), importe)
        if previa is not None and previa["mesa"] != f["mesa"]:
            previa = None
        acum += importe
        if not f.get("jackpot"):
            continue
        if previa is None:
            cadenas += 1
        else:
            d = int(f["jackpot"].replace(".", "")) - int(previa["jackpot"].replace(".", ""))
            if d < 0:
                reinicios += 1
                cadenas += 1
            else:
                s.append(acum)
                dt.append((hora(f["timestamp"]) - hora(previa["timestamp"])).total_seconds())
                dJ.append(d)
        previa, acum = f, 0
    return dict(s=np.array(s, float), dt=np.array(dt, float), dJ=np.array(dJ, float), reinicios=reinicios,
                cobrados=cobrados, rebajas=rebajas, cadenas=max(cadenas, 1), aciertos=aciertos)


# ---------------------------------------------------------------- informe
def _d(x, dec=1, signo=""):
    """Número con coma decimal y punto de miles: 3547.4 -> '3.547,4'."""
    return format(x, f"{signo},.{dec}f").replace(",", "_").replace(".", ",").replace("_", ".")


def _m(x):
    return _d(x, 0)


def _p(x, d=2):
    return f"{100 * x:.{d}f}".replace(".", ",") + " %"


def _e(x):
    m, e = f"{x:.2e}".split("e")
    return f"{m.replace('.', ',')}e{int(e)}"


def _n_para(p, prob):
    """Giros para ver al menos un suceso de probabilidad p con probabilidad prob."""
    return math.ceil(math.log(1 - prob) / math.log1p(-p))


def pruebas(L, n):
    """T1 y T3 con los tramos L (de lecturas) y n giros con apuesta. Devuelve (líneas, [p de T1, p de T3]).

    La familia es siempre {T1, T3}. T1 sin tramos, o sin ninguno que cruce una pausa, no es concluyente y entra con
    p = 1: sin pausa no se separa β de f, y si otros jugadores alimentan el bote f̂ > 0 aunque f = 0.
    """
    lineas, p1 = [], 1.0
    if not len(L["s"]):
        lineas.append("T1  no concluyente (entra con p = 1): no hay tramos con dos lecturas del cartel.")
    else:
        f, se, p, cota = estimar_f(L["s"], L["dt"], L["dJ"], cadenas=L["cadenas"])
        pausa = (L["dt"] > PAUSA).any()
        lineas.append(f"T1  {_m(len(L['s']))} tramos, Σs = {_m(L['s'].sum())}: f̂ = {_e(f)} ± {_e(1.96 * se)} (IC 95 %), "
                      f"cota f ≤ {_e(cota)} (δ = 1, vale con cualquier β)" + (f", p = {_d(p, 4)}" if pausa else ""))
        if pausa:
            p1 = p
        else:
            lineas.append("    Sin tramo de pausa β no se separa de f: f̂ incluye lo que apuestan otros. T1 no concluyente"
                          " (entra con p = 1); la cota de f sí vale.")
    lineas.append(f"    Reinicios del cartel vistos: {L['reinicios']}.")
    k = L["cobrados"]
    p3 = cola_binomial(k, n, equilibrio(MESAS["negra"][0]))
    lo, hi = ic_binomial(k, n)
    lineas.append(f"T3  {k} jackpots en {_m(n)} giros con apuesta: q en [{_e(lo)}, {_e(hi)}] (IC 95 %), "
                  f"P(X ≥ {k} | q*) = {_d(p3, 4)}")
    return lineas, [p1, p3]


def informe():
    t0 = time.perf_counter()
    (J1, M1), (J2, M2) = MESAS["negra"], MESAS["blanca"]
    propios = cargar_giros(historial=False)        # giros con apuesta propia: HANDS.csv ('previo') y GIROS.csv
    previos = [g for g in propios if g["fuente"] == "previo"]
    L = lecturas()
    q1, q2 = equilibrio(J1), equilibrio(J2)

    print("JACKPOT DE LA RULETA: CUÁNDO SERÍA RENTABLE Y CÓMO AVERIGUAR SU REGLA")
    print("Todo es HIPÓTESIS hasta que se observe: nadie ha visto ganar el jackpot ni sabe cómo se gana.")

    print("\n0. Qué se sabe")
    print(f"  Visto     carteles {_m(J1)} (sillas negras, máx. {_m(M1)}) y {_m(J2)} (sillas blancas, máx. {_m(M2)});")
    print("            cada tipo de mesa tiene el suyo (R2).")
    dias = ", ".join(sorted({hora(g["ts"]).strftime("%d-%m-%Y") for g in previos}))
    print(f"  Visto     en los {len(previos)} giros de ruleta de HANDS.csv ({dias}) el saldo baja justo lo apostado: no hay recargo")
    print("            para el bote.")
    print("  Visto     R1 («−982» por 1.000, ¿1,8 % al bote?) está descartado: era el contador animado (B16).")
    print("  Visto     mano 102: «Jackpot 3.600.000 sin cambio visible» tras 1.000. Es una sola lectura y no hay")
    print("            cifras de antes, así que no mide nada. Además está anotada en high-limit-2, donde R2 da")
    print("            18.000.000: no se sabe cuál de las dos lecturas es la buena (FINDINGS R2).")
    print("  Supuesto  pagos 35:1 y 17:1: nunca se ha visto ganar una apuesta de ruleta en GTAHUB.")
    print(f"  Indicio   {_m(J1)} = 36 × {_m(M1)} y {_m(J2)} = 36 × {_m(M2)}: es lo que devuelve un pleno ganado con")
    print("            la apuesta máxima. Encaja con (d), un cartel de premio máximo. Visto a posteriori: no es una prueba.")
    print(f"  Datos     {_m(len(propios))} giros con apuesta propia, {_m(L['cobrados'])} pagos por encima de lo normal,\n"
          f"            el 10 salió {_m(sum(g['n'] == 10 for g in propios))} veces, {_m(len(L['s']))} tramos con dos lecturas"
          " del cartel.")

    print("\n1. Una fórmula: EV del giro = s·(e − f_pagada) + q·J;  J* = s·(f_pagada − e)/q;  q* = s·(f_pagada − e)/J")
    print(f"   Apuestas alcanzables con entrada automática ({', '.join(ALCANZABLES)}): e = −2/38, mismo J*.")
    print("   Si el premio no crece con el importe, la apuesta mínima siempre es la mejor: q·J es fijo y la pérdida crece con s.")

    print("\n(a) Probabilidad fija q por giro, apuesta de 1.000")
    print("        q    1 de cada (giros)   horas    EV/1.000 con 3,6 M    con 18 M    J* pleno/caballo   J* cinco núm.")
    for q in (1e-3, 1e-4, 3e-5, 1e-5, 3e-6, 1e-6, 1e-7):
        print(f"   {_e(q):>8}  {_m(1 / q):>17}  {_m(SEG_GIRO / q / 3600):>7}  {_d(ev_giro(J1, q), 1, '+'):>18}  {_d(ev_giro(J2, q), 1, '+'):>10}"
              f"  {_m(equilibrio(q)):>17}  {_m(equilibrio(q, 'cinco-0-00-1-2-3')):>14}")
    for nom, J, q in (("negra", J1, q1), ("blanca", J2, q2)):
        print(f"   Equilibrio mesa {nom} ({_m(J)}): q* = {_e(q)}, 1 jackpot cada {_m(1 / q)} giros "
              f"({_m(SEG_GIRO / q / 3600)} h de juego).")

    print("\n(b) Suceso concreto de probabilidad p por giro, con apuesta mínima exigida m (J además del pago normal)")
    print("   suceso                       p         J* con m = 1.000   EV>0 en la negra si m <   en la blanca si m <")
    eventos = [("acierto de caballo", 2 / 38), ("acierto de pleno", 1 / 38),
               ("pleno + número del jackpot", 1 / 38 ** 2), ("tres plenos seguidos (≈)", 1 / 38 ** 3)]
    for nom, p in eventos:
        cols = [("siempre (≥ máx.)" if p * J / VENTAJA >= M else _m(p * J / VENTAJA)) for J, M in ((J1, M1), (J2, M2))]
        print(f"   {nom:27s} {_e(p):>9}  {_m(equilibrio(p)):>17}  {cols[0]:>23}  {cols[1]:>19}")
    print("   Con entrada automática solo se llega a caballo 2/5, caballo 7/8 y pleno 10 (R3): si el suceso pide otro")
    print("   número, hace falta ratón real.")

    print("\n(c) Progresivo sin memoria: f y r por cada 1.000 apostadas por cualquiera; J0 = valor tras cobrarse")
    print("   J medio al cobrarse = J0 + 1.000·f/r. El bote devuelve de media 1.000·f + r·J0 por cada 1.000 apostadas.")
    print("   EV medio por 1.000 = 1.000·(e − f_pagada + f) + r·J0.  EV ahora > 0 si J > J* = 1.000·(2/38 + f_pagada)/r.")
    print("   P(J ≥ x) = (1 − r)^((x − J0)/(1.000·f)): fracción de las apuestas hechas con el bote por encima de x.")
    print("   f_pagada como recargo está descartada (el saldo baja justo lo apostado). Como descuento en el pago,")
    print("   se verá en el primer acierto (sección 5, T2: aciertos pagados por debajo de lo normal).")
    print("   Si el J visto es el típico al cobrarse y ρ = J0/J, EV ahora > 0 solo si f > f_min (igual en las dos mesas):")
    print("      ρ    f_min, la casa pone el bote   subida del cartel por apuesta de 1.000   f_min, lo ponen los jugadores")
    for rho in (0.0, 0.25, 0.5, 0.75, 0.9):
        fc, fj = f_minima(rho, False), f_minima(rho, True)
        print(f"   {_d(rho, 2):>5}  {_p(fc):>27}  {_d(MIN * fc):>34} fichas  {'imposible' if math.isinf(fj) else _p(fj):>30}")
    print("   Ejemplos (J visto = típico):")
    print("      f   pone el bote    ρ     J* negra      J* blanca    apuestas con EV>0   EV medio por 1.000")
    for f in (0.01, 0.05):
        for paga in (False, True):
            for rho in (0.0, 0.5):
                fp = f if paga else 0.0
                r1, r2 = MIN * f / (J1 * (1 - rho)), MIN * f / (J2 * (1 - rho))
                js1, js2 = equilibrio(r1, f_pagada=fp), equilibrio(r2, f_pagada=fp)
                print(f"   {_p(f, 0):>5}  {'jugadores' if paga else 'casa':>11}  {_d(rho):>4}  {_m(js1):>11}  {_m(js2):>12}"
                      f"  {_p(frac_sobre(js1, rho * J1, f, r1)):>18}  {_d(MIN * (ev('pleno-10') - fp + f) + r1 * rho * J1, 1, '+'):>19}")

    print(f"\n(d) Cartel fijo: EV = {_d(MIN * ev('pleno-10'), 2, '+')} por 1.000 en pleno o caballo "
          f"({_d(MIN * ev('cinco-0-00-1-2-3'), 2, '+')} en cinco números), valga lo que valga el cartel.")

    n_t3 = math.floor(math.log1p(-ALFA_PUNTO / 2) / math.log1p(-q1))
    crit = [next(k for k in range(c + 2) if cola_binomial(k, c, q1) <= ALFA_PUNTO / 2) for c in CONTROLES]
    print("\n2. Protocolo mínimo (fijado el 20-12-2026 y revisado el mismo día, aún sin giros de la fase 3; no cambia la")
    print("   apuesta de docs/PROTOCOLO_FASE3.md)")
    print("  1. En cada giro, lee el cartel con todas sus cifras y anótalo siempre (--jackpot J), aunque no cambie.")
    print("     Coste: 0 fichas. Cada par de lecturas seguidas es un tramo: apuesta propia s, segundos dt y subida ΔJ.")
    print("  2. Entre sesiones no se apuesta. El tramo que cruza la pausa (más de 30 min) lleva una sola apuesta propia y")
    print("     todo lo que apostaron otros en la pausa: es el que separa β de f. Sin él, T1 no es concluyente.")
    print("  3. Si el cartel baja (reinicio) o sale un aviso de jackpot: captura, hora y texto exacto en la nota del giro.")
    print("  4. Al empezar y al acabar cada sesión, lee el cartel de otra ruleta negra y de una blanca (¿bote común?).")
    print("  5. Un acierto que pague más de lo normal es un jackpot candidato. Aplica la regla 6.1 del protocolo")
    print("     (parar, releer, captura) y anótalo con --forzar y una nota.")
    print("  6. Solo fuera de la fase 3 y decidido antes:")
    print("     (i) pleno al 10 hasta el primer acierto, para probar (b) con pleno;")
    print("     (ii) si el cartel se mueve, 5 giros a 10.000 para ver si la subida es proporcional al importe (f) o fija.")
    print("  Estimadores:")
    print("   f  MCO de ΔJ = f·s + β·dt (estimar_f). IC 95 % = f̂ ± 1,96·ET, aprox. normal; ET con mínimo δ²/6, δ = paso del")
    print("      cartel. Cota que no depende de β, porque los demás solo suman: f ≤ (ΣΔJ + δ·cadenas)/Σs.")
    print("      Si el cartel no se mueve: f ≤ δ/Σs, con Σs = (lecturas − 1)·1.000.")
    print("   q  k jackpots en n giros con apuesta: Clopper-Pearson exacto. Con k = 0, q < 1 − 0,05^(1/n) ≈ 3/n.")
    print("      Igual con los reinicios por tramo, para el disparo de toda la mesa.")
    print("   r  En (c): r ≈ 1.000·f̂/(J al cobrarse − J0), con J0 la primera lectura tras un reinicio.")
    print(f"  Pruebas fijadas. Solo cuentan en los puntos de control ({' / '.join(map(_m, CONTROLES))} giros) de la muestra del")
    print(f"  protocolo (GIROS.csv, apuestas en {MESA}), con los c primeros giros, como `registro_ruleta analizar`.")
    print(f"  α = {_p(ALFA, 0)} en toda la fase: {_p(ALFA_PUNTO)} en cada punto (cota de la unión) y Holm entre T1 y T3 dentro")
    print("  de cada punto. La familia es siempre {T1, T3}: una prueba no concluyente entra con p = 1. Es una familia aparte de la")
    print("  de sesgo y generador del protocolo. Fuera de los puntos de control todo es exploratorio.")
    print("   T1  f > 0: una cola sobre f̂/ET. Solo con un tramo de pausa; sin él, β no se separa de f y T1 no es concluyente.")
    print("   T2  (b) con caballo o pleno: verificación directa, sin p-valor. Un acierto con el pago normal descarta ese")
    print("       suceso para m ≤ el importe usado.")
    print(f"   T3  q > q*(3,6 M) = {_e(q1)}: cola binomial exacta P(X ≥ k | n, q*). La rechazan seguro (p ≤ α/2 del punto)")
    print(f"       {' / '.join(map(str, crit))} jackpots en {' / '.join(map(_m, CONTROLES))} giros: uno solo basta hasta "
          f"{_m(n_t3)} giros.")

    print(f"\n3. Precisión según el número de giros ({_m(MIN)} por giro, {SEG_GIRO} s; T3 en la mesa negra, J = 3,6 M)")
    print("   giros  horas  pérd. esp.  P(≥1 caballo)  P(≥1 pleno)  q máx. si 0 jackpots  −EV probado si J <"
          "  res. f (δ=1)  (δ=1.000)  potencia T3 si q = 10·q*")
    for n in (25, 50, 100, 200, 500, 1000, 5000):
        qmax = ic_binomial(0, n, 0.90)[1]
        kc = next(k for k in range(n + 2) if cola_binomial(k, n, q1) <= ALFA_PUNTO / 2)
        print(f"   {_m(n):>5}  {_d(n * SEG_GIRO / 3600):>5}  {_m(n * MIN * VENTAJA):>10}  {_p(1 - (36 / 38) ** n, 1):>13}"
              f"  {_p(1 - (37 / 38) ** n, 1):>11}  {_e(qmax):>20}  {_m(equilibrio(qmax)):>18}  {_e(1 / ((n - 1) * MIN)):>12}"
              f"  {_e(1000 / ((n - 1) * MIN)):>9}  {_p(cola_binomial(kc, n, 10 * q1), 2):>22}")
    print("   q máx.: cota de una cola al 95 %. Resolución de f: δ/((giros − 1)·1.000), una lectura por giro y cartel quieto.")
    print(f"   Potencia T3: p ≤ α/2 de un punto de control ({_p(ALFA_PUNTO / 2)}), sin contar T1.")
    for nom, q in (("3,6 M", q1), ("18 M", q2)):
        n80 = _n_para(q, 0.8)
        perdida = n80 * MIN * VENTAJA
        print(f"   Ver al menos un jackpot con 80 % si q = q*({nom}): {_m(n80)} giros ({_m(n80 * SEG_GIRO / 3600)} h). "
              "Lo que hay que poder arriesgar:")
        print(f"   {_m(perdida)} fichas apostadas y perdidas sin contar el jackpot, ≈ {_d(perdida / PRESUPUESTO)} × el "
              f"presupuesto de {_m(PRESUPUESTO)}.")

    print("\n4. Respuesta: qué haría falta para EV > 0 (plausibilidad = juicio, no dato)")
    n_b2 = _n_para(1 / 38 ** 2, 0.95)
    ruina_b2 = ruina(PRESUPUESTO // MIN, n_b2)
    for nom, J, M, q in (("negra", J1, M1, q1), ("blanca", J2, M2, q2)):
        n80 = _n_para(q, 0.8)
        print(f"  Mesa {nom}, J = {_m(J)}, apuesta máxima {_m(M)}")
        filas = [
            ("(a) q fijo", f"q > {_e(q)} (1 de cada {_m(1 / q)} giros)",
             "posible; es una elección del servidor y no se puede juzgar desde fuera",
             f"no se resuelve jugando: 80 % de ver uno pide {_m(n80)} giros ({_m(n80 * SEG_GIRO / 3600)} h) y "
             f"arriesgar ≈ {_d(n80 * MIN * VENTAJA / PRESUPUESTO)} × el presupuesto"),
            ("(b) caballo acertado", "cualquier m ≤ máx.: EV enorme",
             "muy poco plausible: regalaría J a 1 de cada 19 apuestas", "fase 3: 95 % de ver un acierto en 56 giros"),
            ("(b) pleno acertado", "cualquier m ≤ máx.: EV enorme",
             "muy poco plausible: J a 1 de cada 38 apuestas",
             f"pleno al 10: 95 % en {_n_para(1 / 38, 0.95)} giros, pérdida esperada {_m(_n_para(1 / 38, 0.95) * MIN * VENTAJA)}"),
            ("(b) pleno + nº del jackpot", f"m < {_m(J / 76)}", "posible",
             f"pleno al 10: 95 % de verlo en {_m(n_b2)} giros ({_m(n_b2 * SEG_GIRO / 3600)} h), pérdida esperada "
             f"{_m(n_b2 * MIN * VENTAJA)}, {_p(ruina_b2, 0)} de ruina con {_m(PRESUPUESTO)}"),
            ("(b) tres plenos seguidos", f"m < {_m(J / 2888)}", "posible", "no se resuelve: 1 de cada 54.872 giros"),
            ("(c) progresivo", f"f > {_p(VENTAJA)}·(1 − ρ) si pone la casa; mayor si ponen los jugadores",
             f"poco plausible: subiría el cartel ≥ {_m(MIN * VENTAJA)}·(1 − ρ) fichas por apuesta de {_m(MIN)}",
             "paso 1 lo ve en los primeros giros si el cartel muestra todas las cifras"),
            ("(d) cartel fijo", "nunca", "lo más probable (indicio: J = 36 × máx. en las dos mesas)",
             "cartel quieto toda la fase 3: T1 sin rechazo y f ≤ δ/Σs"),
        ]
        for mod, cond, plaus, como in filas:
            print(f"   {mod:27s} EV>0 si: {cond}")
            print(f"   {'':27s} plausible: {plaus}")
            print(f"   {'':27s} cómo verlo: {como}")

    print("\n5. Pruebas con los datos de hoy")
    print("  Exploratorio: todos los giros con apuesta (HANDS.csv y GIROS.csv, cualquier mesa). No cuenta como prueba.")
    lineas, _ = pruebas(L, len(propios))
    for x in lineas:
        print("   " + x)
    for ap, nom in (("caballo-2-5", "caballo 2/5"), ("caballo-7-8", "caballo 7/8"), ("pleno-10", "pleno al 10")):
        imp = L["aciertos"].get(ap)
        print(f"   T2  {nom}: " + (f"un acierto cobró el pago normal: (b) descartado para m ≤ {_m(imp)}." if imp else
                                    "ningún acierto anotado todavía: sin probar."))
    print(f"   T2  aciertos pagados por debajo de lo normal (f_pagada como descuento): {L['rebajas']}.")
    conf = [f for f in leer(CSV_GIROS) if f["fuente"] == "apuesta" and f["mesa"] == MESA]
    c = max((x for x in CONTROLES if x <= len(conf)), default=None)
    if c is None:
        print(f"  Confirmatorio: {_m(len(conf))} giros en la muestra y ningún punto de control alcanzado (el primero es "
              f"{_m(CONTROLES[0])}): sin veredicto.")
    else:
        lineas, ps = pruebas(lecturas(conf[:c]), c)
        print(f"  Confirmatorio, punto de control {_m(c)}: los {_m(c)} primeros giros de la muestra "
              f"({_m(len(conf) - c)} posteriores fuera), α = {_p(ALFA_PUNTO)}.")
        for x in lineas:
            print("   " + x)
        ph = holm(ps)
        rech = [t for t, x in zip(("T1", "T3"), ph) if x <= ALFA_PUNTO]
        print("   Holm: " + ", ".join(f"{t} p = {_d(p, 4)} → {_d(x, 4)}" for t, p, x in zip(("T1", "T3"), ps, ph)) + ".")
        if not rech:
            print("   Sin rechazos: ningún modelo con EV > 0 tiene apoyo en los datos.")
        if "T1" in rech:
            print("   Rechazada H0 en T1: el cartel sube con mis apuestas (f > 0, con β separado por la pausa). Si basta")
            print("   para EV > 0 lo dicen f̂ y la tabla de (c).")
        if "T3" in rech:
            print("   Rechazada H0 en T3: más jackpots cobrados de los que da q*. Parar y revisarlo antes de apostar más.")

    cota1, cota1000 = 1 / ((1000 - 1) * MIN), 1000 / ((1000 - 1) * MIN)
    print("\n6. Conclusión (hipótesis)")
    print("  - Lo más probable es (d): el cartel muestra el premio máximo de un pleno y no hay bote. Entonces el jackpot")
    print("    no cambia nada y el EV sigue en −5,26 %.")
    print("  - Lo barato y decisivo: leer el cartel en cada giro (gratis) y el primer acierto de la fase 3 (caballo, 95 %")
    print(f"    en 56 giros). Si el cartel no se mueve en 1.000 giros a 1.000: f ≤ {_e(cota1)} si muestra todas las cifras")
    print(f"    (δ = 1, sin verificar), y (c) queda descartado; con δ = 1.000, f ≤ {_e(cota1000)}, que aún lo descarta salvo")
    print(f"    ρ > {_d(1 - cota1000 / VENTAJA, 3)}.")
    print(f"  - (a) y tres plenos seguidos no se resuelven con {_m(PRESUPUESTO)} fichas: solo servirían ver ganar a otro, un")
    print("    aviso del servidor o una regla publicada dentro del juego. Pleno + número del jackpot sí se puede probar,")
    print(f"    con riesgo: {_m(n_b2)} giros ({_m(n_b2 * SEG_GIRO / 3600)} h), pérdida esperada {_m(n_b2 * MIN * VENTAJA)} y "
          f"{_p(ruina_b2, 0)} de ruina.")
    print("  - Hoy ningún modelo justifica subir apuestas: no hay ninguna ventaja demostrada.")
    print(f"\nTiempo: {_d(time.perf_counter() - t0, 2)} s")


# ---------------------------------------------------------------- autotest
def _selftest():
    t0 = time.perf_counter()
    for a in ("pleno-10", "caballo-2-5", "cinco-0-00-1-2-3"):
        for q in (1e-3, 1e-6):
            assert abs(ev_giro(equilibrio(q, a), q, a)) < 1e-6
    assert abs(equilibrio(3_600_000) - 1000 * 2 / 38 / 3.6e6) < 1e-18
    assert all(J == 36 * M for J, M in MESAS.values())
    for rho in (0.25, 0.5, 0.9):                  # con J típico y f = f_min, el EV de ahora es 0
        for paga in (False, True):
            f = f_minima(rho, paga)
            assert abs(ev_giro(3.6e6, MIN * f / (3.6e6 * (1 - rho)), f_pagada=f if paga else 0.0)) < 1e-9
    assert abs(ruina(1, 1) - 37 / 38) < 1e-15 and ruina(1, 2) == ruina(1, 1) and ruina(3, 2) == 0
    assert abs(ruina(2, 2) - (37 / 38) ** 2) < 1e-15

    assert abs(cola_binomial(1, 500, 1e-4) - (1 - (1 - 1e-4) ** 500)) < 1e-12
    assert abs(cola_binomial(3, 10, 0.5) - sum(math.comb(10, i) for i in range(3, 11)) / 1024) < 1e-12
    assert abs(cola_binomial(9, 10, 0.5) - 11 / 1024) < 1e-12
    lo, hi = ic_binomial(0, 100, 0.90)
    assert lo == 0 and abs(hi - (1 - 0.05 ** 0.01)) < 1e-12
    lo, hi = ic_binomial(5, 10)
    assert abs(lo - 0.187086) < 1e-5 and abs(hi - 0.812914) < 1e-5
    assert np.allclose(holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])

    rng = np.random.default_rng(7)                # f = 0,4 % y otros jugadores suben 0,05 fichas por segundo
    n = 300
    s, dt = np.full(n, 1000.0), rng.uniform(35, 50, n)
    dt[::50] = 7200
    dJ = np.round(0.004 * s + 0.05 * dt + rng.normal(0, 2, n))
    f, se, p, cota = estimar_f(s, dt, dJ)
    assert abs(f - 0.004) < 4 * se and p < 1e-6 and cota >= 0.004
    base = dict(cadenas=1, reinicios=0, cobrados=0)
    assert pruebas(dict(base, s=s, dt=dt, dJ=dJ), n)[1][0] == p      # con tramos de pausa, T1 cuenta
    sin_pausa = dict(base, s=s, dt=np.full(n, 40.0), dJ=np.round(0.05 * 40.0 + rng.normal(0, 2, n)))
    lineas, ps = pruebas(sin_pausa, n)                                # f = 0 y otros juegan: T1 no concluyente, no rechaza
    assert ps[0] == 1.0 and "no concluyente" in lineas[1] and "p = " not in lineas[0]
    ps = pruebas(dict(base, s=np.array([]), dt=np.array([]), dJ=np.array([]), cobrados=1), 3000)[1]
    assert ps[0] == 1.0 and 0.025 < ps[1] < ALFA and min(holm(ps)) > ALFA   # familia fija: 1 jackpot en 3.000 no basta
    f, se, p, cota = estimar_f(s[:50], np.full(50, 40.0), np.zeros(50))   # cartel quieto
    assert f == 0 and p == 0.5 and cota == 1 / 50_000

    def fila(seg, num, antes, despues, jp, fuente="apuesta"):
        zona = "" if seg == 0 else "+01:00"          # la primera fila sin zona (formato antiguo): se lee como +01:00
        return dict(timestamp=f"2026-12-21T10:{seg // 60:02d}:{seg % 60:02d}.000{zona}", mesa="negra-exit", numero=num,
                    fuente=fuente, apuesta="caballo-2-5", importe="1000", saldo_antes=antes, saldo_despues=despues,
                    jackpot=jp)
    L = lecturas([fila(0, "10", "10000", "9000", "3600000"), fila(40, "11", "9000", "8000", ""),
                  fila(60, "4", "", "", "", "historial"), fila(80, "12", "8000", "7000", "3600020"),
                  fila(120, "5", "7000", "524000", "1000000"),     # acierto con 500.000 de más y reinicio
                  fila(160, "2", "524000", "541000", "1000010"),   # acierto con el pago normal
                  fila(200, "5", "541000", "550000", "1000020")])  # acierto pagado por debajo (8.000 de menos)
    assert list(L["s"]) == [2000, 1000, 1000] and list(L["dJ"]) == [20, 10, 10] and list(L["dt"]) == [80, 40, 40]
    assert (L["reinicios"], L["cobrados"], L["rebajas"], L["cadenas"], L["aciertos"]) == (1, 1, 1, 2, {"caballo-2-5": 1000})

    hit = rng.random(2_000_000) < 0.01           # progresivo simulado: r = 1 %, f = 1 %, J0 = 5.000
    idx = np.arange(hit.size)
    prev = np.concatenate(([-1], np.maximum.accumulate(np.where(hit, idx, -1))[:-1]))
    J = 5000 + MIN * 0.01 * (idx - prev)
    assert abs((J * hit).mean() / (MIN * 0.01 + 0.01 * 5000) - 1) < 0.03          # el bote devuelve 1.000·f + r·J0
    assert abs((J >= 6500).mean() / frac_sobre(6500, 5000, 0.01, 0.01) - 1) < 0.05
    lecturas()                                    # el GIROS.csv real (o su ausencia) se lee sin errores
    return (f"ok: fórmulas, ruina, binomial exacta, Holm con familia fija, estimador de f, T1 sin pausa no concluyente, "
            f"lector de GIROS (horas con y sin zona) y progresivo simulado ({_d(time.perf_counter() - t0)} s)")


if __name__ == "__main__":
    informe()
