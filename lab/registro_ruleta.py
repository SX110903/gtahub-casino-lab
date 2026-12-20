"""Fase 3: registro de giros de ruleta en datos/GIROS.csv, con la cadena de saldos comprobada en cada fila.

Órdenes (protocolo en docs/PROTOCOLO_FASE3.md):
  python -m lab.registro_ruleta giro 17 --hora 10:00:41.250 --saldo-antes 500000 --saldo-despues 499000 [--jackpot J]
  python -m lab.registro_ruleta historial 2 4 10 1 34 34     números del panel de historial, de izquierda a derecha
  python -m lab.registro_ruleta estado                       giros, saldo, neto frente al esperado y cadena de saldos
  python -m lab.registro_ruleta analizar [--control 100]     familia primaria, lab.rng_tests, lab.prng_fit y jackpot
  python -m lab.registro_ruleta replica 12 300 --apuesta pleno-10   prueba de ventaja en un bloque nuevo (punto 5)
  python -m lab.registro_ruleta test                         autotest en un directorio temporal
Sin argumentos: estado y plan de la fase 3. Con --csv RUTA se usa otro archivo (pruebas).
Horas: ISO 8601 con milisegundos y el desfase UTC del PC (2026-12-21T10:00:00.123+01:00). La de un giro es la de
--hora (el clic de la apuesta, HH:MM:SS[.mmm]); sin --hora, la de la orden. Una hora antigua sin desfase se lee como
+01:00 (ruleta_base.hora).
"""
import argparse
import contextlib
import csv
import importlib.util
import io
import re
import runpy
import sys
import time
from datetime import datetime, timedelta
from itertools import accumulate, islice, takewhile
from math import ceil, exp, log, log1p, sqrt
from pathlib import Path
from statistics import NormalDist

from lab import ruleta_base as rb
from lab.ruleta_base import ALCANZABLES, APUESTAS, DATOS, N, casilla, ev, hora, nombre

CSV_GIROS = DATOS / "GIROS.csv"
COLUMNAS = ["timestamp", "mesa", "numero", "fuente", "apuesta", "importe", "saldo_antes", "saldo_despues", "jackpot", "notas"]
MESA = "negra-exit"                   # la única mesa de la muestra confirmatoria (PROTOCOLO_FASE3.md, puntos 3 y 5)
FICHA = 1000                          # mínimo de mesa y paso de las fichas (B12)
SEG_GIRO = 40                         # segundos por giro, de media
PAUSA_SESION = timedelta(minutes=30)  # más tiempo entre dos giros = sesión nueva
REPETIDA = timedelta(seconds=30)      # una fila igual a otra de hace menos de esto es la misma orden repetida
IGUALES = ("mesa", "numero", "apuesta", "importe", "saldo_antes", "saldo_despues")
CONTROLES = (100, 300, 1000)          # puntos de control fijados de antemano (PROTOCOLO_FASE3.md, punto 5)
ALFA = 0.01                           # α de cada familia en cada punto de control, después de Holm
ALFA_REPLICA = 0.05                   # prueba de ventaja en el bloque nuevo, de una cola contra el punto de equilibrio
# Familia primaria, fijada antes del primer giro: (prueba, casillas). De más = cola alta contra lo justo;
# None = la casilla apostada en cada giro, de menos (cola baja: un servidor que enfría lo apostado).
PRIMARIA = (("el 10, de más", {10}), ("2/5, de más", {2, 5}), ("7/8, de más", {7, 8}), ("la apostada, de menos", None))


def _f(x, signo=""):
    """Entero con punto de miles: -52632 -> '-52.632'; signo='+' fuerza el signo."""
    return format(round(x), signo + ",").replace(",", ".")


def _d(x, dec=1):
    return f"{x:.{dec}f}".replace(".", ",")


def _p(x):
    """p-valor con coma; los muy pequeños en notación científica."""
    return _d(x, 4) if x >= 1e-4 else f"{x:.1e}".replace(".", ",")


def _entero(texto):
    """Acepta '500000' y '500.000'."""
    return int(texto.replace(".", ""))


def _rel(ruta):
    """Ruta para imprimir: relativa a la raíz del repositorio o, si está fuera, solo el nombre."""
    ruta = Path(ruta).resolve()
    return ruta.relative_to(rb.ROOT).as_posix() if ruta.is_relative_to(rb.ROOT) else ruta.name


def neto(apuesta, numero, importe):
    cubre, pago = APUESTAS[apuesta]
    return importe * pago if numero in cubre else -importe


def varianza(apuesta):
    """Varianza del resultado por unidad apostada."""
    cubre, pago = APUESTAS[apuesta]
    q = len(cubre) / N
    return q * pago ** 2 + (1 - q) - ev(apuesta) ** 2


# ---------------------------------------------------------------- binomial exacta (sin scipy)

def _pmf(n, p):
    """Bin(n, p) exacta, en escala logarítmica para no desbordar con n grande o p cerca de 1."""
    lf = list(accumulate((log(i) for i in range(1, n + 1)), initial=0.0))
    lp, lq = log(p), log1p(-p)
    return [exp(lf[n] - lf[j] - lf[n - j] + j * lp + (n - j) * lq) for j in range(n + 1)]


def _colas(n, p):
    """P(X ≥ k) para k = 0..n+1, X ~ Bin(n, p), sumadas desde arriba para no perder las colas pequeñas."""
    return list(accumulate(reversed(_pmf(n, p)), initial=0.0))[::-1]


def _cola(n, p, k):
    """P(X ≥ k) con X ~ Bin(n, p)."""
    return _colas(n, p)[min(k, n + 1)] if k > 0 else 1.0


def _critico(n, p0, alfa):
    """Menor k con P0(X ≥ k) ≤ alfa: la prueba de una cola rechaza si X ≥ k."""
    return next(k for k, c in enumerate(_colas(n, p0)) if c <= alfa)


def _bisecar(f, lo, hi, it=50):
    """Menor p en (lo, hi) con f(p) cierto, para f monótona creciente."""
    for _ in range(it):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if f(mid) else (mid, hi)
    return hi


def _mde(n, p0, alfa, potencia=0.8):
    """Menor p de una casilla que la prueba exacta de una cola a nivel alfa detecta con esa potencia."""
    k = _critico(n, p0, alfa)
    return _bisecar(lambda p: _cola(n, p, k) >= potencia, p0, 1.0)


def _acum(n, p):
    """P(X ≤ j) para j = 0, 1, ..., X ~ Bin(n, p), por recurrencia: barata cuando basta con las primeras."""
    t, acc, r = (1 - p) ** n, 0.0, p / (1 - p)
    for j in range(n + 1):
        acc += t
        yield acc
        t *= (n - j) / (j + 1) * r


def _potencia(n, p0, p1, alfa, baja=False):
    """Potencia exacta contra p1 de la binomial de una cola a nivel alfa (cola alta; baja=True, la de abajo)."""
    if baja:   # rechaza con X ≤ k, el mayor k con P0(X ≤ k) ≤ alfa
        k = sum(1 for _ in takewhile(lambda c: c <= alfa, _acum(n, p0))) - 1
        return 0.0 if k < 0 else next(islice(_acum(n, p1), k, None))
    j = next(j for j, c in enumerate(_acum(n, p0)) if c >= 1 - alfa)   # rechaza con X > j
    return 1 - next(islice(_acum(n, p1), j, None))


def _n80(p0, p1, alfa, baja=False, tope=5000, margen=0.05):
    """Giros para 80 % de potencia (None si pasa de tope). La potencia exacta va en diente de sierra: es el menor n
    desde el que no vuelve a bajar de 80 % en un margen del 5 %, la misma regla que lab.rng_tests."""
    ok = lambda n: _potencia(n, p0, p1, alfa, baja) >= 0.8
    n = next((n for n in range(1, tope + 1) if ok(n)), None)
    while n and (malos := [v for v in range(n, ceil(n * (1 + margen)) + 1) if not ok(v)]):
        n = malos[-1] + 1
    return n


def _cdf_pb(ps, k):
    """P(X ≤ k) con X suma de Bernoulli(p_i) independientes: Poisson-binomial exacta, truncada en k."""
    d = [1.0] + [0.0] * k
    for p in ps:
        for j in range(k, 0, -1):
            d[j] = d[j] * (1 - p) + d[j - 1] * p
        d[0] *= 1 - p
    return sum(d)


def _holm(ps):
    """p ajustados de Holm, en el orden de entrada."""
    out, acc = [0.0] * len(ps), 0.0
    for i, j in enumerate(sorted(range(len(ps)), key=ps.__getitem__)):
        acc = max(acc, min(1.0, (len(ps) - i) * ps[j]))
        out[j] = acc
    return out


def primaria(filas):
    """Familia primaria sobre las filas de la muestra: [(prueba, aciertos, esperados, p, p Holm)].

    Binomial exacta de una cola: de más para el 10, el 2/5 y el 7/8 (H0 p = casillas/38); de menos para la casilla
    apostada en cada giro (Poisson-binomial exacta; es la binomial si la apuesta no cambia). Holm entre las cuatro.
    """
    n, sale, res = len(filas), [casilla(f["numero"]) for f in filas], []
    for prueba, cubre in PRIMARIA:
        if cubre:
            k = sum(x in cubre for x in sale)
            res.append((prueba, k, n * len(cubre) / N, _cola(n, len(cubre) / N, k)))
        else:
            cubres = [APUESTAS[f["apuesta"]][0] for f in filas]
            qs = [len(c) / N for c in cubres]
            k = sum(x in c for x, c in zip(sale, cubres))
            res.append((prueba, k, sum(qs), _cdf_pb(qs, k)))
    return [(*r, h) for r, h in zip(res, _holm([r[3] for r in res]))]


def replica(aciertos, giros, apuesta):
    """Prueba de ventaja del punto 5: H0 p ≤ equilibrio, binomial exacta de una cola, y cota inferior al 95 %."""
    p_eq = 1 / (APUESTAS[apuesta][1] + 1)
    p = _cola(giros, p_eq, aciertos)
    cota = _bisecar(lambda q: _cola(giros, q, aciertos) > ALFA_REPLICA, 0.0, 1.0) if aciertos else 0.0
    return p_eq, p, cota


# ---------------------------------------------------------------- archivo

def leer(ruta):
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _escribir(ruta, filas):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nuevo = not ruta.exists() or ruta.stat().st_size == 0
    if not nuevo:
        with ruta.open(encoding="utf-8") as fh:
            if fh.readline().strip() != ",".join(COLUMNAS):
                raise SystemExit(f"{_rel(ruta)}: la cabecera no es la esperada; no se escribe nada")
        with ruta.open("rb") as fh:          # una última línea sin salto (editada a mano) se pegaría a la nueva
            fh.seek(-1, 2)
            falta_salto = fh.read(1) not in b"\r\n"
    with ruta.open("a", encoding="utf-8", newline="") as fh:
        if not nuevo and falta_salto:
            fh.write("\n")
        w = csv.DictWriter(fh, COLUMNAS, lineterminator="\n")
        if nuevo:
            w.writeheader()
        w.writerows(filas)


def _apuestas(filas):
    """Filas con apuesta y su línea en el CSV (la cabecera es la línea 1)."""
    return [(i, f) for i, f in enumerate(filas, 2) if f["fuente"] == "apuesta"]


def _confirmatorias(filas):
    """Muestra de las pruebas fijadas: giros con apuesta de la mesa negra, en el orden del archivo."""
    return [(i, f) for i, f in _apuestas(filas) if f["mesa"] == MESA]


def _misma_sesion(a, b):
    return hora(b["timestamp"]) - hora(a["timestamp"]) <= PAUSA_SESION


def _hora(ahora=None):
    """Marca de una fila: ISO 8601 con milisegundos y desfase UTC (el del PC si ahora no lo trae)."""
    t = ahora or datetime.now()
    return (t if t.tzinfo else t.astimezone()).isoformat(timespec="milliseconds")


def _hora_clic(texto):
    """--hora HH:MM:SS[.mmm] -> datetime de hoy con el desfase del PC; si esa hora aún no ha llegado, es de ayer."""
    ahora = datetime.now()
    try:
        if not re.fullmatch(r"\d\d:\d\d:\d\d(\.\d{3})?", texto):
            raise ValueError
        t = datetime.fromisoformat(f"{ahora.date().isoformat()}T{texto}")
    except ValueError:
        raise argparse.ArgumentTypeError(f"hora no válida: {texto} (HH:MM:SS o HH:MM:SS.mmm)") from None
    return (t - timedelta(days=1) if t > ahora else t).astimezone()


def registrar_giro(ruta, numero, saldo_antes, saldo_despues, mesa=MESA, apuesta="caballo-2-5",
                   importe=FICHA, jackpot=None, nota="", forzar=False, ahora=None):
    """Valida y añade un giro con apuesta. Devuelve (escrito, mensajes).

    Un pago que no cuadra, un salto de saldo (en la sesión o entre sesiones) o una hora que no avanza no se escriben
    sin forzar; la fila forzada lleva la marca en notas. Una fila igual a la última con apuesta, o a otra de hace
    menos de 30 s, es la misma orden repetida: no se escribe nunca, tampoco con forzar.
    """
    if apuesta not in APUESTAS:
        return False, [f"apuesta desconocida: {apuesta} (hay: {', '.join(APUESTAS)})"]
    if importe < FICHA or importe % FICHA:
        return False, [f"importe {_f(importe)}: la mesa pide múltiplos de {_f(FICHA)}"]
    fila = dict(timestamp=_hora(ahora), mesa=mesa, numero=nombre(numero), fuente="apuesta", apuesta=apuesta,
                importe=importe, saldo_antes=saldo_antes, saldo_despues=saldo_despues,
                jackpot="" if jackpot is None else jackpot, notas=nota)
    t, clave = hora(fila["timestamp"]), [str(fila[c]) for c in IGUALES]
    previas = _apuestas(leer(ruta))
    for k, (linea, ant) in enumerate(previas):
        if [ant[c] for c in IGUALES] == clave and (k == len(previas) - 1 or abs(t - hora(ant["timestamp"])) <= REPETIDA):
            return False, [f"Igual que la fila de la línea {linea}: parece la misma orden repetida. No se escribe "
                           "(tampoco con --forzar)."]
    msgs, marcas = [], []
    esperado, real = neto(apuesta, numero, importe), saldo_despues - saldo_antes
    if real != esperado:
        msgs.append(f"DESCUADRE: el saldo cambia {_f(real, '+')} y {apuesta} de {_f(importe)} con el {nombre(numero)} "
                    f"paga {_f(esperado, '+')}")
        marcas.append(f"saldo {_f(real, '+')}, esperado {_f(esperado, '+')}")
    if previas:
        linea, ant = previas[-1]
        salto = saldo_antes - int(ant["saldo_despues"])
        if salto:
            entre = "" if _misma_sesion(ant, fila) else " entre sesiones"
            msgs.append(f"SALTO{entre}: saldo_antes {_f(saldo_antes)} no es el saldo tras el giro de la línea {linea} "
                        f"({_f(int(ant['saldo_despues']))}): {_f(salto, '+')}")
            marcas.append(f"salto{entre} {_f(salto, '+')}")
        if t <= hora(ant["timestamp"]):
            msgs.append(f"HORA: {fila['timestamp']} no es posterior a la del giro de la línea {linea} "
                        f"({ant['timestamp']}). Revisa --hora.")
            marcas.append("hora")
    if marcas and not forzar:
        return False, msgs + ["No se escribe nada. Relee el saldo dos veces (el contador se anima) y la hora. Si era una "
                              "mala lectura, repite la orden con el valor bueno; si es real (por ejemplo, fichas "
                              "cargadas entre sesiones), captura y SESSION.md, y repite una vez con --forzar --nota "
                              "\"causa\" (protocolo, punto 6.1)."]
    if marcas:
        fila["notas"] = f"[forzado: {'; '.join(marcas)}] {nota}".strip()
    _escribir(ruta, [fila])
    return True, msgs


def registrar_historial(ruta, numeros, mesa=MESA, nota="", ahora=None):
    """Números leídos del panel de historial (sin apuesta), en el orden en que se dan. Devuelve (escritos, mensajes).

    La misma lista de la misma mesa, anotada hace menos de 30 s, es la orden repetida: no se escribe.
    """
    ts, k = _hora(ahora), len(numeros)
    ult = leer(ruta)[-k:]
    if (len(ult) == k and all(f["fuente"] == "historial" and f["mesa"] == mesa for f in ult)
            and [casilla(f["numero"]) for f in ult] == list(numeros)
            and hora(ts) - hora(ult[-1]["timestamp"]) <= REPETIDA):
        return 0, [f"Igual que las {k} últimas filas, de hace menos de 30 s: parece la misma orden repetida. "
                   "No se escribe."]
    _escribir(ruta, [dict(timestamp=ts, mesa=mesa, numero=nombre(n), fuente="historial", apuesta="", importe="",
                          saldo_antes="", saldo_despues="", jackpot="",
                          notas=f"panel {i}/{k} de izquierda a derecha {nota}".strip())
                     for i, n in enumerate(numeros, 1)])
    return k, []


def revisar(filas):
    ap = _apuestas(filas)
    saltos, descuadres, entre = [], [], []
    for k, (linea, f) in enumerate(ap):
        if int(f["saldo_despues"]) - int(f["saldo_antes"]) != neto(f["apuesta"], casilla(f["numero"]), int(f["importe"])):
            descuadres.append(linea)
        salto = int(f["saldo_antes"]) - int(ap[k - 1][1]["saldo_despues"]) if k else 0
        if salto and _misma_sesion(ap[k - 1][1], f):
            saltos.append(linea)
        elif salto:
            entre.append((linea, salto))
    fs = [f for _, f in ap]
    return dict(
        giros=len(fs), historial=len(filas) - len(fs), confirmatorios=sum(f["mesa"] == MESA for f in fs),
        saldo=int(fs[-1]["saldo_despues"]) if fs else None,
        neto=sum(int(f["saldo_despues"]) - int(f["saldo_antes"]) for f in fs),
        esperado=sum(int(f["importe"]) * ev(f["apuesta"]) for f in fs),
        sd=sqrt(sum(int(f["importe"]) ** 2 * varianza(f["apuesta"]) for f in fs)),
        aciertos=sum(casilla(f["numero"]) in APUESTAS[f["apuesta"]][0] for f in fs),
        aciertos_esp=sum(len(APUESTAS[f["apuesta"]][0]) / N for f in fs),
        saltos=saltos, descuadres=descuadres, entre=entre)


def _siguiente_control(n):
    return next((c for c in CONTROLES if c > n), None)


def estado(ruta):
    if not ruta.exists():
        return f"Fase 3: todavía no hay giros ({_rel(ruta)} no existe)."
    r = revisar(leer(ruta))
    if not r["giros"]:
        return f"Fase 3: ningún giro con apuesta todavía ({r['historial']} números del historial)."
    z = (r["neto"] - r["esperado"]) / r["sd"]
    cadena = "OK" if not (r["saltos"] or r["descuadres"]) else (
        f"saltos de saldo en las líneas {r['saltos'] or '-'}; pagos que no cuadran en las líneas {r['descuadres'] or '-'}")
    n, sig = r["confirmatorios"], _siguiente_control(r["confirmatorios"])
    otras = f" ({r['giros'] - n} de otras mesas, fuera de la muestra)" if r["giros"] != n else ""
    return "\n".join([
        f"Fase 3 ({ruta.name}): {_f(r['giros'])} giros con apuesta{otras} y {_f(r['historial'])} números del historial",
        f"Saldo {_f(r['saldo'])}; neto {_f(r['neto'], '+')}, esperado {_f(r['esperado'], '+')} "
        f"(± {_f(r['sd'])}; z = {_d(z, 2)})",
        f"Aciertos: {_f(r['aciertos'])} de {_f(r['giros'])} (esperados {_d(r['aciertos_esp'], 2)})",
        f"Cadena de saldos: {cadena}",
        "Cambios de saldo entre sesiones: " + ("ninguno" if not r["entre"] else
                                                "; ".join(f"línea {l} {_f(s, '+')}" for l, s in r["entre"])),
        f"Siguiente punto de control: {sig} giros de la mesa {MESA} (faltan {sig - n}, unos "
        f"{_d((sig - n) * SEG_GIRO / 60, 0)} min)" if sig else "Puntos de control cumplidos: fin de la fase 3."])


def plan(apuesta="caballo-2-5", importe=FICHA, saldo=500_000):
    """Cifras del protocolo: coste, dispersión, potencia y umbrales (no tocan los datos)."""
    from lab.jackpot import ALFA as ALFA_JACKPOT
    from lab.rng_tests import BATERIA
    m, k = len(BATERIA), len(PRIMARIA)
    e, sd = importe * ev(apuesta), importe * sqrt(varianza(apuesta))
    z = NormalDist().inv_cdf
    za, zb, p0, p1 = z(1 - ALFA / 2), z(0.8), 1 / N, 1 / 36
    n_eq = round(((za * sqrt(p0 * (1 - p0)) + zb * sqrt(p1 * (1 - p1))) / (p1 - p0)) ** 2)
    pot_eq = _cola(n_eq, p1, _critico(n_eq, p0, ALFA / 2))
    uno = [_mde(n, p0, ALFA / 2) for n in CONTROLES]
    bat = [_mde(n, p0, ALFA / (m * N)) for n in CONTROLES]
    p5 = _cola(20, p0, 5)
    cupo = int(ALFA / p5)
    ns = " / ".join(_f(n) for n in CONTROLES)
    pct = lambda x: f"{_d(100 * x, 0)} %"
    mdes = lambda ps: " / ".join(f"{_d(p, 3)} (×{_d(p / p0, 2)})" for p in ps)
    lineas = [f"Plan de la fase 3: {apuesta} a {_f(importe)}, ~{SEG_GIRO} s por giro, saldo inicial {_f(saldo)}",
              f"  EV por giro {_d(e)}; desviación típica por giro {_f(sd)}",
              "  giros   tiempo   neto esperado   ±1 desviación"]
    lineas += [f"  {_f(n):>5}  {_d(n * SEG_GIRO / 3600):>5} h  {_f(n * e, '+'):>13}   ± {_f(sqrt(n) * sd)}" for n in CONTROLES]
    lineas += [
        f"  La pérdida media tardaría ~{_f(saldo / -e)} giros (~{_d(saldo / -e * SEG_GIRO / 3600, 0)} h) en agotar el "
        "saldo; la probabilidad de ruina la da `python -m lab.meta`.",
        f"Muestra de las pruebas: solo giros de GIROS.csv con apuesta en la mesa {MESA}, los {ns} primeros.",
        f"Familia primaria (decide; binomial exacta de una cola, Holm entre las {k}, α {pct(ALFA)} en cada punto):",
        "  el 10 de más (H0 p = 1/38); 2/5 y 7/8 de más (H0 p = 2/38); la casilla apostada de menos (H0 p = la de su "
        "apuesta).",
        f"  Un efecto solo se prueba a α/{k} = {_d(100 * ALFA / k, 2)} % (primer escalón de Holm). Giros para 80 % de "
        f"potencia; potencia a {ns} giros:"]
    for nom, q0, q1, baja in (("el 10 a ×2", 1 / N, 2 / N, False), ("2/5 a ×1,5", 2 / N, 3 / N, False),
                              ("7/8 a ×1,5", 2 / N, 3 / N, False), ("2/5 apostada a ×0,5", 2 / N, 1 / N, True)):
        n80 = _n80(q0, q1, ALFA / k, baja)
        lineas.append(f"    {nom:20s} (p = {_d(q1, 4)}): {_f(n80) if n80 else 'más de 5.000'} giros; "
                      + " / ".join(pct(_potencia(n, q0, q1, ALFA / k, baja)) for n in CONTROLES))
    lineas += [
        f"Familia secundaria (batería de lab.rng_tests, {m} pruebas; cuenta con p Holm < {_d(ALFA, 2)}, que es su "
        "marca *).",
        f"Potencia (binomial exacta, 80 %; lo justo es p = {_d(p0, 4)}). A {ns} giros solo se ve una casilla con p ≥",
        f"  {mdes(bat)} con la batería (casilla más frecuente: Holm sobre {m} pruebas y 38 casillas, "
        f"α/({m}·38) de una cola);",
        f"  {mdes(uno)} en el mejor caso, una sola casilla fijada de antemano a α = {pct(ALFA)} "
        "bilateral (no es una prueba del protocolo: es la cota que ningún análisis mejora).",
        f"  Un sesgo justo en el equilibrio del pleno (p = 1/36 frente a 1/38) necesita ~{_f(n_eq)} giros "
        f"(~{_f(n_eq * SEG_GIRO / 3600)} h; normal de una muestra, α {pct(ALFA)} bilateral; la binomial exacta da ahí "
        f"una potencia del {_d(100 * pot_eq)} %).",
        f"Ventaja (una sola réplica por fase, en un bloque nuevo; H0 p ≤ equilibrio, binomial exacta de una cola, α "
        f"{pct(ALFA_REPLICA)}): aciertos mínimos en {ns} giros"]
    for a in ALCANZABLES:
        pe = 1 / (APUESTAS[a][1] + 1)
        lineas.append(f"  {a:12s} (equilibrio {_d(pe, 4)}): "
                      + " / ".join(f"{_critico(n, pe, ALFA_REPLICA)} ({_d(_critico(n, pe, ALFA_REPLICA) / n, 3)})"
                                   for n in CONTROLES))
    c = len(CONTROLES)
    lineas += [
        f"Predicción de un generador: acertar por azar ≥ 5 de 20 giros tiene p = {_d(p5 * 1e4, 2)}·10⁻⁴; con α = "
        f"{pct(ALFA)} (Bonferroni) caben como máximo {cupo} hipótesis congeladas en toda la fase 3.",
        f"Falsas alarmas en toda la fase: ≤ {pct(c * ALFA)} (primaria, {c} puntos de control) + {pct(c * ALFA)} "
        f"(batería) + {pct(ALFA)} (generador) = {pct((2 * c + 1) * ALFA)}; con la familia del jackpot (α "
        f"{pct(ALFA_JACKPOT)}, aparte) ≤ {pct((2 * c + 1) * ALFA + ALFA_JACKPOT)}."]
    return "\n".join(lineas)


def _muestra(filas, c):
    """Los c primeros giros de la muestra confirmatoria, con la forma de ruleta_base.cargar_giros."""
    return [dict(ts=f["timestamp"], mesa=f["mesa"], n=casilla(f["numero"]), fuente="apuesta")
            for _, f in _confirmatorias(filas)[:c]]


def _jackpot(filas, c):
    """T1 y T3 de lab.jackpot sobre los c primeros giros de la muestra (familia aparte, Holm entre las dos)."""
    from lab import jackpot as jp
    lineas, ps = jp.pruebas(jp.lecturas(filas), c)
    ph = jp.holm(ps)
    rech = [t for t, h in zip(("T1", "T3"), ph) if h <= jp.ALFA_PUNTO]
    print(f"\n- lab.jackpot, T1 y T3 (α {_d(100 * jp.ALFA, 0)} % en la fase: {_d(100 * jp.ALFA_PUNTO, 2)} % en cada "
          "punto, Holm entre las dos):")
    for x in lineas + ["Holm: " + ", ".join(f"{t} p = {_p(p)} → {_p(h)}" for t, p, h in zip(("T1", "T3"), ps, ph)),
                       f"Rechazo en {', '.join(rech)}: para y revísalo antes de seguir (lab.jackpot, sección 5)."
                       if rech else "Sin rechazos."]:
        print("    " + x)


def analizar(ruta, control=None):
    filas = leer(ruta)
    conf, r = _confirmatorias(filas), revisar(filas)
    n = len(conf)
    c = control or max((x for x in CONTROLES if x <= n), default=None)
    print(f"Giros con apuesta en la mesa {MESA} ({ruta.name}): {_f(n)}. Puntos de control fijados: "
          f"{', '.join(map(_f, CONTROLES))}.")
    if c is None or c > n:
        print(f"Punto de control {c} no alcanzado: no hay prueba que hacer." if c else
              "Ningún punto de control alcanzado: no hay prueba que hacer.")
        print("Para explorar: `python -m lab.rng_tests` (mezcla HANDS.csv y GIROS.csv; no cuenta como prueba).")
        return
    muestra, sel = _muestra(filas, c), [f for _, f in conf[:c]]
    print(f"Muestra confirmatoria: los {_f(c)} primeros (líneas {conf[0][0]}–{conf[c - 1][0]}, "
          f"{muestra[0]['ts']} → {muestra[-1]['ts']}).")
    print(f"Fuera de la prueba: {r['giros'] - n} giros de otras mesas, {r['historial']} números del historial y los "
          "giros de HANDS.csv (fuente «previo»: vistos antes de fijar el protocolo, solo exploratorios).")
    res = primaria(sel)
    print(f"\nFamilia primaria (binomial exacta de una cola, Holm entre las {len(res)}; rechaza con p Holm ≤ "
          f"{_d(ALFA, 2)}, marca *):")
    print("  prueba                   aciertos  esperados          p     p Holm")
    for prueba, k, esp, p, h in res:
        print(f"  {prueba:24s} {k:>8}  {_d(esp, 2):>9}  {_p(p):>9}  {_p(h):>9}{'  *' if h <= ALFA else ''}")
    rech = [x[0] for x in res if x[4] <= ALFA]
    print("  " + (f"RECHAZO ({', '.join(rech)}): es una señal, no una ventaja. Falta la réplica (`replica`, una sola "
                  "por fase, punto 5)." if rech else "Sin rechazos."))
    print(f"\nFamilia secundaria: una prueba de lab.rng_tests cuenta solo con p Holm < {_d(ALFA, 2)}, que es su marca *. "
          "Un aviso aquí también es una señal, no una ventaja.")
    original = rb.cargar_giros
    for mod in ("lab.rng_tests", "lab.prng_fit"):
        if importlib.util.find_spec(mod) is None:
            print(f"- {mod}: no está en el repositorio; no se ejecuta.")
            continue
        leidos = []

        def cargar(historial=True):   # sustituye a cargar_giros mientras corre el módulo: solo la muestra fijada
            leidos.append(len(muestra))
            return list(muestra)

        salida, t0, argv = io.StringIO(), time.perf_counter(), sys.argv
        try:
            sys.argv, rb.cargar_giros = [mod], cargar
            with contextlib.redirect_stdout(salida):
                runpy.run_module(mod, run_name="__main__", alter_sys=True)
            fin = "ok"
        except SystemExit as e:
            fin = "ok" if e.code in (0, None) else f"salió con código {e.code}"
        except Exception as e:   # un fallo de un módulo no debe tapar el informe del otro
            fin = f"error: {e!r}"
        finally:
            sys.argv, rb.cargar_giros = argv, original
        probados = f"probó {_f(c)} giros" if leidos else "no leyó giros"
        print(f"\n- {mod} ({fin}, {_d(time.perf_counter() - t0)} s, {probados}):")
        for linea in salida.getvalue().strip().splitlines():
            print("    " + linea)
    try:
        _jackpot(sel, c)
    except Exception as e:
        print(f"\n- lab.jackpot: error {e!r}")


def _selftest():
    import shutil
    import tempfile
    t0 = datetime(2026, 12, 21, 10, 0, 0, 123000, tzinfo=rb.UTC1)
    s = lambda k: t0 + timedelta(seconds=40 * k)
    h2 = timedelta(hours=2)
    rechazos = 0

    def rechaza(*a, **k):
        nonlocal rechazos
        ok, msgs = registrar_giro(*a, **k)
        assert not ok
        rechazos += 1
        return msgs

    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "GIROS.csv"
        filas = lambda: len(leer(ruta))
        assert registrar_giro(ruta, 5, 500_000, 517_000, ahora=t0) == (True, [])      # acierto: caballo 17:1
        assert ruta.read_text(encoding="utf-8").splitlines()[0] == ",".join(COLUMNAS)
        assert leer(ruta)[0]["timestamp"] == "2026-12-21T10:00:00.123+01:00"
        assert registrar_giro(ruta, 37, 517_000, 516_000, ahora=s(1)) == (True, [])   # 00 pierde
        msgs = rechaza(ruta, 2, 516_000, 515_000, ahora=s(2))                         # el 2 gana: saldo mal leído
        assert "DESCUADRE" in msgs[0] and filas() == 2
        assert registrar_giro(ruta, 2, 516_000, 515_000, forzar=True, ahora=s(2))[0]
        assert leer(ruta)[2]["notas"] == "[forzado: saldo -1.000, esperado +17.000]"
        msgs = rechaza(ruta, 10, 600_000, 599_000, ahora=s(3))                        # salto en la misma sesión
        assert msgs[0].startswith("SALTO:") and "+85.000" in msgs[0] and filas() == 3
        assert rechaza(ruta, 10, 600_000, 599_000, ahora=s(3))[0].startswith("SALTO")  # repetirla tampoco escribe
        assert registrar_giro(ruta, 10, 600_000, 599_000, nota="recarga", forzar=True, ahora=s(3))[0]
        assert filas() == 4 and leer(ruta)[3]["notas"] == "[forzado: salto +85.000] recarga"
        for forzar in (False, True):                                                  # orden repetida: nunca
            assert "repetida" in rechaza(ruta, 10, 600_000, 599_000, forzar=forzar, ahora=s(3) + timedelta(seconds=5))[0]
        assert "repetida" in rechaza(ruta, 37, 517_000, 516_000, forzar=True, ahora=s(1))[0]   # otra fila, misma hora
        assert rechaza(ruta, 11, 599_000, 598_000, ahora=s(2))[0].startswith("HORA")  # --hora hacia atrás
        assert filas() == 4
        msgs = rechaza(ruta, 10, 700_000, 699_000, ahora=s(3) + h2)                   # salto entre sesiones
        assert msgs[0].startswith("SALTO entre sesiones") and "+101.000" in msgs[0]
        assert registrar_giro(ruta, 10, 700_000, 699_000, nota="fichas cargadas", forzar=True, ahora=s(3) + h2)[0]
        rechaza(ruta, 10, 1000, 0, importe=1500)
        rechaza(ruta, 10, 1000, 0, apuesta="impar")
        assert registrar_historial(ruta, [2, 4, 10, 1, 34, 34], ahora=s(4) + h2) == (6, [])
        assert registrar_historial(ruta, [2, 4, 10, 1, 34, 34], ahora=s(4) + h2 + timedelta(seconds=10))[0] == 0
        assert registrar_giro(ruta, 7, 699_000, 698_000, ahora=s(5) + h2) == (True, [])  # salta historial
        assert registrar_giro(ruta, 3, 698_000, 697_000, mesa="high-limit-2", ahora=s(6) + h2)[0]
        r = revisar(leer(ruta))
        assert (r["giros"], r["historial"], r["confirmatorios"], r["saldo"]) == (7, 6, 6, 697_000)
        assert (r["descuadres"], r["saltos"], r["entre"], r["aciertos"]) == ([4], [5], [(6, 101_000)], 2)
        assert r["neto"] == 17_000 - 6 * 1000 and abs(r["esperado"] - 7000 * ev("caballo-2-5")) < 1e-9
        assert abs(varianza("pleno-10") - (35 ** 2 / 38 + 37 / 38 - (2 / 38) ** 2)) < 1e-12
        txt = estado(ruta)
        assert "saltos de saldo en las líneas [5]; pagos que no cuadran en las líneas [4]" in txt
        assert "entre sesiones: línea 6 +101.000" in txt and "(1 de otras mesas, fuera de la muestra)" in txt
        assert "Siguiente punto de control: 100 giros de la mesa negra-exit (faltan 94" in txt
        assert estado(Path(d) / "no.csv").endswith("(no.csv no existe).") and _rel(CSV_GIROS) == "datos/GIROS.csv"
        assert [x["n"] for x in _muestra(leer(ruta), 100)] == [5, 37, 2, 10, 10, 7]   # ni historial ni otras mesas
        assert [x["n"] for x in _muestra(leer(ruta), 3)] == [5, 37, 2]
        cli = Path(d) / "cli.csv"                                                       # la orden con --hora
        with contextlib.redirect_stdout(io.StringIO()):
            main(["giro", "5", "--csv", str(cli), "--hora", "00:00:00.250", "--saldo-antes", "1.000",
                  "--saldo-despues", "18.000"])
        ts = leer(cli)[0]["timestamp"]
        assert re.fullmatch(r"\d{4}-\d\d-\d\dT00:00:00\.250[+-]\d\d:\d\d", ts) and hora(ts) <= datetime.now().astimezone()
        shutil.copy(DATOS / "HANDS.csv", d)            # el archivo lo lee ruleta_base.cargar_giros sin cambios
        viejo, rb.DATOS = rb.DATOS, Path(d)
        try:
            g, g2 = rb.cargar_giros(), rb.cargar_giros(historial=False)
        finally:
            rb.DATOS = viejo
        assert len(g) - len(g2) == 6 and [x["n"] for x in g2[-7:]] == [5, 37, 2, 10, 10, 7, 3]
        assert [x["n"] for x in g if x["fuente"] == "historial"] == [2, 4, 10, 1, 34, 34]
        assert [x["fuente"] for x in g2].count("previo") == len(g2) - 7                # HANDS.csv no es 'apuesta'
    # binomial exacta: valores comprobados aparte (suma racional y Monte Carlo)
    assert abs(_cola(20, 1 / N, 5) - 1.40522e-4) < 1e-8 and abs(_cola(5, 0.5, 5) - 0.5 ** 5) < 1e-15
    assert [_critico(n, 1 / N, ALFA / 2) for n in CONTROLES] == [9, 17, 41]
    assert [round(_mde(n, 1 / N, ALFA / 2), 3) for n in CONTROLES] == [0.112, 0.067, 0.046]
    for n in (100, 587, 1000):                       # potencia rápida = la de las colas completas
        a = ALFA / 4
        assert abs(_potencia(n, 1 / N, 2 / N, a) - _cola(n, 2 / N, _critico(n, 1 / N, a))) < 1e-9
        kb = sum(c <= a for c in accumulate(_pmf(n, 2 / N))) - 1                      # cola baja: rechaza con X ≤ kb
        pb = list(accumulate(_pmf(n, 1 / N)))[kb] if kb >= 0 else 0.0
        assert abs(_potencia(n, 2 / N, 1 / N, a, baja=True) - pb) < 1e-9
    assert abs(_cdf_pb([2 / N] * 300, 10) - (1 - _cola(300, 2 / N, 11))) < 1e-12
    assert abs(_cdf_pb([1 / N, 2 / N], 0) - (37 / 38) * (36 / 38)) < 1e-15
    assert _holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]
    res = primaria([dict(numero=nombre(x), apuesta="caballo-2-5") for x in [10] * 12 + [0] * 88])
    assert [x[1] for x in res] == [12, 0, 0, 0] and abs(res[3][3] - (36 / 38) ** 100) < 1e-12
    assert [x[4] <= ALFA for x in res] == [True, False, False, False]               # 3·0,0045 > 0,01 tras Holm
    p_eq, p, cota = replica(_critico(300, 1 / 36, ALFA_REPLICA), 300, "pleno-10")
    assert p_eq == 1 / 36 and p <= ALFA_REPLICA and cota > p_eq                       # el umbral del plan basta
    p_eq, p, cota = replica(_critico(300, 1 / 36, ALFA_REPLICA) - 1, 300, "pleno-10")
    assert p > ALFA_REPLICA and cota <= p_eq                                          # uno menos, no
    txt = plan()
    assert "EV por giro -52,6" in txt and "lab.meta" in txt and "como máximo 71 hipótesis" in txt
    assert "una potencia del 79,4 %" in txt and "(p = 0,0526): 714 giros" in txt   # = lab.rng_tests
    return (f"ok: {r['giros']} giros y {r['historial']} de historial escritos, {rechazos} rechazos (descuadre, saltos, "
            f"hora, órdenes repetidas, importe, apuesta), --hora con desfase, cadena y muestra localizadas, familia "
            f"primaria, binomial exacta, compatible con cargar_giros ({len(g)} giros)")


def main(argv=None):
    comun = argparse.ArgumentParser(add_help=False)
    comun.add_argument("--csv", type=Path, default=CSV_GIROS, help="archivo de giros (por defecto datos/GIROS.csv)")
    mesa = argparse.ArgumentParser(add_help=False)
    mesa.add_argument("--mesa", default=MESA, help="nombre fijo de la mesa (RECOVERY.md)")
    mesa.add_argument("--nota", default="")
    p = argparse.ArgumentParser(prog="python -m lab.registro_ruleta", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="orden")
    g = sub.add_parser("giro", parents=[comun, mesa], help="anota un giro con apuesta")
    g.add_argument("numero", type=casilla, help="0..36 o 00")
    g.add_argument("--hora", type=_hora_clic, help="hora del PC al hacer clic en la apuesta, HH:MM:SS[.mmm] "
                                                   "(por defecto, la de la orden)")
    g.add_argument("--apuesta", default="caballo-2-5", choices=list(APUESTAS))
    g.add_argument("--importe", type=_entero, default=FICHA)
    g.add_argument("--saldo-antes", type=_entero, required=True)
    g.add_argument("--saldo-despues", type=_entero, required=True)
    g.add_argument("--jackpot", type=_entero)
    g.add_argument("--forzar", action="store_true",
                   help="escribe aunque el pago no cuadre, el saldo salte o la hora no avance (real, comprobado y "
                        "con nota)")
    h = sub.add_parser("historial", parents=[comun, mesa], help="anota números del panel de historial")
    h.add_argument("numeros", type=casilla, nargs="+")
    an = sub.add_parser("analizar", parents=[comun], help="pruebas fijadas sobre los primeros giros de la muestra")
    an.add_argument("--control", type=int, choices=CONTROLES, help="punto de control (por defecto el último alcanzado)")
    rp = sub.add_parser("replica", help="prueba de ventaja en un bloque nuevo de giros (punto 5)")
    rp.add_argument("aciertos", type=int)
    rp.add_argument("giros", type=int)
    rp.add_argument("--apuesta", required=True, choices=list(ALCANZABLES))
    for orden in ("estado", "test"):
        sub.add_parser(orden, parents=[comun])
    a = p.parse_args(argv)

    if a.orden == "giro":
        ok, msgs = registrar_giro(a.csv, a.numero, a.saldo_antes, a.saldo_despues, a.mesa, a.apuesta, a.importe,
                                  a.jackpot, a.nota, a.forzar, a.hora)
        if msgs:
            print("\n".join(msgs))
        if not ok:
            sys.exit(1)
        n = len(_confirmatorias(leer(a.csv)))
        cuenta = f"giro {n} de la muestra" if a.mesa == MESA else f"mesa {a.mesa}: no cuenta para la muestra"
        print(f"Anotado: sale {nombre(a.numero)} | {a.apuesta} {_f(a.importe)} | neto "
              f"{_f(a.saldo_despues - a.saldo_antes, '+')} | saldo {_f(a.saldo_despues)} | {cuenta}")
        if a.mesa == MESA and n in CONTROLES:
            print(f"PUNTO DE CONTROL ({n} giros): ejecuta `python -m lab.registro_ruleta analizar` antes de seguir.")
    elif a.orden == "historial":
        k, msgs = registrar_historial(a.csv, a.numeros, a.mesa, a.nota)
        if msgs:
            print("\n".join(msgs))
        if not k:
            sys.exit(1)
        print(f"Anotados {k} números del historial.")
    elif a.orden == "estado":
        print(estado(a.csv))
    elif a.orden == "analizar":
        analizar(a.csv, a.control)
    elif a.orden == "replica":
        if not 0 <= a.aciertos <= a.giros or a.giros < 1:
            sys.exit("aciertos debe estar entre 0 y giros")
        p_eq, pv, cota = replica(a.aciertos, a.giros, a.apuesta)
        hay = pv <= ALFA_REPLICA
        print(f"{a.apuesta}: {a.aciertos} aciertos en {_f(a.giros)} giros nuevos ({_d(a.aciertos / a.giros, 4)}); "
              f"equilibrio {_d(p_eq, 4)}.")
        print(f"H0 p ≤ equilibrio: p = {f'{pv:.3g}'.replace('.', ',')} (una cola, binomial exacta); "
              f"cota inferior al 95 % = {_d(cota, 4)}. Solo vale una réplica por fase (punto 5).")
        print("VENTAJA: la cota queda por encima del equilibrio. Vale solo si la hipótesis (apuesta y tamaño del "
              "bloque) estaba en SESSION.md antes del primer giro del bloque. Para y háblalo con el usuario (punto 6.5)."
              if hay else "Sin ventaja demostrada: la cota no supera el equilibrio.")
    elif a.orden == "test":
        print(_selftest())
    else:
        print(estado(CSV_GIROS), plan(), "", "Órdenes: giro, historial, estado, analizar, replica, test "
              "(-h para la ayuda).", sep="\n")


if __name__ == "__main__":
    main()
