"""Identificación de generadores conocidos (PRNG) de la ruleta, desde fuera (caja negra).

Pregunta: ¿sale el número de un generador conocido sembrado con la hora? Solo se usan el número de cada giro y la
hora a la que se anotó (reloj del PC, UTC+1, precisión de 1 s). Nada lee el cliente, la memoria, la red ni el
código del servidor.

Generadores reimplementados y comprobados contra el original en _selftest():
  Lua 5.4 math.random (xoshiro256**)         contra lupa.lua54
  Lua 5.1/5.2/5.3 sobre rand() de MSVC        contra lupa.lua51/52/53 (aquí usan el CRT de Windows)
  Lua 5.1/5.2/5.3 sobre rand() de glibc       contra la salida publicada de srand(1); un FXServer en Linux usaría esta
  LuaJIT 2.1 math.random (Tausworthe TW223)   contra lupa.luajit21
  V8 Math.random (xorshift128+)               contra node --random-seed (un script no puede sembrarlo)

Ejecutar: python -m lab.prng_fit
"""
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from fractions import Fraction

import numpy as np

from lab.ruleta_base import N, ORDEN_CILINDRO, cargar_giros

M64 = (1 << 64) - 1
UTC1 = timezone(timedelta(hours=1))   # hora del PC
DESFASE_MAX = 2 * 86400               # ±2 días de desfase entre el reloj del servidor y el del PC (s)
VENTANAS = (0, 3, 10)                 # tolerancia ±w s entre la siembra y la hora anotada (prerregistrada)
ALFA = 0.05
K_CRUDO = 16                          # tiradas crudas de Lua 5.4 por semilla: sobran para 3 llamadas con rechazo
CILINDRO = np.array(ORDEN_CILINDRO)


# ---------------------------------------------------------------- generadores (vectorizados sobre semillas)

def _rotl(x, k):
    return (x << k) | (x >> (64 - k))


def _xoshiro(s):
    """Un paso de xoshiro256** (Lua 5.4) sobre 4 arrays uint64; actualiza s y devuelve la salida."""
    s0, s1, s2, s3 = s
    salida = _rotl(s1 * 5, 7) * 9
    s2 = s2 ^ s0
    s3 = s3 ^ s1
    s[:] = s0 ^ s3, s1 ^ s2, s2 ^ (s1 << 17), _rotl(s3, 45)
    return salida


def lua54(semillas, k=K_CRUDO):
    """math.randomseed(semilla) de Lua 5.4 y las k salidas crudas siguientes (uint64, forma k x n)."""
    n1 = np.asarray(semillas, np.int64).astype(np.uint64)
    s = [n1, np.full_like(n1, 0xFF), np.zeros_like(n1), np.zeros_like(n1)]
    for _ in range(16):   # Lua descarta 16 salidas al sembrar
        _xoshiro(s)
    return np.stack([_xoshiro(s) for _ in range(k)])


def rand_msvc(semillas, k):
    """srand(semilla) del CRT de Microsoft y k salidas de rand() (0..32767), forma k x n."""
    h = (np.asarray(semillas, np.int64) & 0xFFFFFFFF).astype(np.uint32)
    out = np.empty((k, h.size), np.int64)
    for i in range(k):
        h = h * 214013 + 2531011
        out[i] = h >> 16 & 0x7FFF
    return out


def rand_glibc(semillas, k):
    """srand(semilla) de glibc (random_r TYPE_3) y k salidas de rand() (0..2^31-1), forma k x n.

    r[0] = semilla; r[i] = 16807·r[i-1] mod (2^31-1) hasta i=30; r[31..33] = r[0..2];
    r[i] = r[i-31] + r[i-3] (mod 2^32); salida j = r[344+j] >> 1. Búfer circular de 31 filas.
    """
    s = np.asarray(semillas, np.int64) & 0xFFFFFFFF
    s = np.where(s == 0, 1, s)
    w = s.astype(np.uint32).astype(np.int32).astype(np.int64)   # int32_t word = seed
    buf = np.empty((31, s.size), np.uint32)
    buf[0] = w.astype(np.uint32)
    for i in range(1, 31):
        hi = np.where(w < 0, -(-w // 127773), w // 127773)        # división de C (trunca hacia 0)
        w = 16807 * (w - hi * 127773) - 2836 * hi
        w = np.where(w < 0, w + 2147483647, w)
        buf[i] = w
    out = np.empty((k, s.size), np.int64)
    for i in range(34, 344 + k):
        buf[i % 31] += buf[(i - 3) % 31]
        if i >= 344:
            out[i - 344] = buf[i % 31] >> 1
    return out


def _lua_crt(semillas, k, version, rand, rand_max):
    """math.random() de Lua 5.1/5.2/5.3 sobre rand() del C, como float (forma k x n)."""
    x = rand(semillas, k + (version > 1))[1 if version > 1 else 0:]   # 5.2 y 5.3 descartan la 1.ª al sembrar
    if version == 3:
        return x * (1.0 / (rand_max + 1.0))
    return (x % rand_max) / float(rand_max)


_TW223 = ((63, 31, 18), (58, 19, 28), (55, 24, 7), (47, 21, 8))


def _tw223(u):
    r = 0
    for i, (k, q, s) in enumerate(_TW223):
        z = u[i]
        z = (((z << q) ^ z) >> (k - s)) ^ ((z & (M64 << (64 - k) & M64)) << s)
        r = r ^ z
        u[i] = z
    return r


def luajit(semillas, k):
    """math.randomseed(semilla) de LuaJIT 2.1 y k salidas de math.random() (float), forma k x n."""
    d = np.asarray(semillas, np.float64)
    u = []
    for m in (1 << 1, 1 << 6, 1 << 9, 1 << 17):   # 1 << (64 - k[i])
        d = d * 3.14159265358979323846 + 2.7182818284590452354
        x = d.view(np.uint64)
        u.append(np.where(x < m, x + m, x))
    for _ in range(10):
        _tw223(u)
    return np.stack([((_tw223(u) & 0x000FFFFFFFFFFFFF) | 0x3FF0000000000000).view(np.float64) - 1.0
                     for _ in range(k)])


def v8_math_random(semilla, cuantos):
    """Math.random() de V8 con node --random-seed=semilla: xorshift128+, caché de 64 que se sirve al revés.

    Un script no puede sembrarlo: sin la opción, la semilla de 64 bits sale del sistema al crear el contexto.
    Solo sirve para comprobar que la implementación es la de V8.
    """
    def murmur(h):
        h ^= h >> 33
        h = h * 0xFF51AFD7ED558CCD & M64
        h ^= h >> 33
        h = h * 0xC4CEB9FE1A85EC53 & M64
        return h ^ h >> 33

    s0, s1 = murmur(semilla & M64), murmur(~semilla & M64)
    out = []
    while len(out) < cuantos:
        cache = []
        for _ in range(64):
            a, s0 = s0, s1
            a ^= a << 23 & M64
            a ^= a >> 17
            s1 = a ^ s0 ^ s0 >> 26
            cache.append((s0 >> 11) / 2 ** 53)   # V8 actual: 53 bits (antes 52, con el truco del exponente)
        out += cache[::-1]
    return out[:cuantos]


# Generadores que un script puede sembrar: nombre -> (tipo de flujo, función(semillas, k)).
# "crudo": salidas de 64 bits de Lua 5.4 (math.random(m,n) proyecta con rechazo); "u": floats de math.random().
GENERADORES = {
    "Lua 5.4": ("crudo", lua54),
    "Lua 5.1 + MSVC": ("u", lambda s, k: _lua_crt(s, k, 1, rand_msvc, 32767)),
    "Lua 5.2 + MSVC": ("u", lambda s, k: _lua_crt(s, k, 2, rand_msvc, 32767)),
    "Lua 5.3 + MSVC": ("u", lambda s, k: _lua_crt(s, k, 3, rand_msvc, 32767)),
    "Lua 5.1 + glibc": ("u", lambda s, k: _lua_crt(s, k, 1, rand_glibc, 2147483647)),
    "Lua 5.2 + glibc": ("u", lambda s, k: _lua_crt(s, k, 2, rand_glibc, 2147483647)),
    "Lua 5.3 + glibc": ("u", lambda s, k: _lua_crt(s, k, 3, rand_glibc, 2147483647)),
    "LuaJIT 2.1": ("u", luajit),
}


def flujo(generador, semillas):
    tipo, fn = GENERADORES[generador]
    return tipo, fn(semillas, K_CRUDO if tipo == "crudo" else 4)


def _entero(tipo, f, lo, hi, desde):
    """math.random(lo, hi) sobre el flujo f a partir de la tirada nº desde (array). Devuelve (valor, válido, siguiente)."""
    k, n = f.shape
    if tipo == "u":   # Lua 5.1-5.3 y LuaJIT: floor(r·(hi-lo+1)) + lo, una tirada
        r = np.take_along_axis(f, np.minimum(desde, k - 1)[None], 0)[0]
        return np.floor(r * (hi - lo + 1)).astype(np.int64) + lo, desde < k, desde + 1
    m = hi - lo       # Lua 5.4: project() con máscara 2^b-1 y rechazo
    r = (f & ((1 << m.bit_length()) - 1)).astype(np.int64)
    acepta = (r <= m) & (np.arange(k)[:, None] >= desde)
    i, cols = acepta.argmax(0), np.arange(n)
    return np.where(acepta[i, cols], r[i, cols], 0) + lo, acepta[i, cols], i + 1


def _flotante(tipo, f, desde):
    """math.random() sin argumentos. Devuelve (valor, válido, siguiente)."""
    k = f.shape[0]
    x = np.take_along_axis(f, np.minimum(desde, k - 1)[None], 0)[0]
    if tipo == "crudo":
        x = (x >> 11).astype(np.float64) * 2.0 ** -53
    return x, desde < k, desde + 1


def casillas(tipo, f):
    """Casilla (0..36, 00=37) que daría cada forma de sacar el número; -1 si el flujo no llega."""
    cero = np.zeros(f.shape[1], np.int64)
    out = {}
    v, ok, _ = _entero(tipo, f, 0, 37, cero)
    out["random(0,37), 00=37"] = np.where(ok, v, -1)
    out["random(0,37) en orden del cilindro"] = np.where(ok, CILINDRO[np.where(ok, v, 0)], -1)
    v, ok, _ = _entero(tipo, f, 1, 38, cero)
    out["random(1,38)-1"] = np.where(ok, v - 1, -1)
    v, ok, _ = _entero(tipo, f, -1, 36, cero)
    out["00 primero: random(-1,36), -1 = 00"] = np.where(ok, v % N, -1)
    x, ok, _ = _flotante(tipo, f, cero)
    out["floor(random()*38)"] = np.where(ok, np.floor(x * N), -1).astype(np.int64)
    a, ok1, sig = _entero(tipo, f, 1, 38, cero)
    b, ok2, _ = _entero(tipo, f, 0, 36, sig)
    out["00 aparte: random(1,38)==38, si no random(0,36)"] = np.where(ok1 & ((a == 38) | ok2),
                                                                     np.where(a == 38, 37, b), -1)
    for c in (1, 2):   # c salidas del flujo ya gastadas (en Lua 5.4, salidas crudas de 64 bits)
        v, ok, _ = _entero(tipo, f, 0, 37, cero + c)
        out[f"random(0,37) tras {c} salida(s) cruda(s)"] = np.where(ok, v, -1)
    return out


def hipotesis(semillas):
    """{(generador, mapeo): casilla por semilla} sin repetidos, y las equivalencias [(repetida, original)]."""
    vistas, hip, iguales = {}, {}, []
    for g in GENERADORES:
        for m, c in casillas(*flujo(g, semillas)).items():
            c = c.astype(np.int8)
            clave = c.tobytes()
            if clave in vistas:
                iguales.append(((g, m), vistas[clave]))
            else:
                vistas[clave] = (g, m)
                hip[(g, m)] = c
    return hip, iguales


# ---------------------------------------------------------------- búsqueda y estadística

def buscar(tabla, base, t, n, ventanas, d):
    """Puntuación por desfase o en [-d, d]: nº de giros i cuyo número n_i sale con alguna semilla de
    [t_i+o-w, t_i+o+w]. tabla[s - base] = casilla de la semilla s. Devuelve {w: array de 2d+1}."""
    res = {w: np.zeros(2 * d + 1, np.int16) for w in ventanas}
    for k in np.unique(n):
        c = np.concatenate(([0], np.cumsum(tabla == k, dtype=np.int32)))
        for w in ventanas:
            hay = (c[2 * w + 1:] > c[:-2 * w - 1]).astype(np.int16)   # hay[x]: k aparece en tabla[x : x+2w+1]
            for ti in t[n == k]:
                x0 = ti - d - w - base
                res[w] += hay[x0:x0 + 2 * d + 1]
    return res


def cobertura(c, ancho):
    """Fracción media de las 38 casillas que salen en bloques de 'ancho' semillas seguidas (c: casilla por semilla)."""
    b = c[:c.size // ancho * ancho].reshape(-1, ancho)
    pres = np.zeros((len(b), N + 1), bool)
    pres[np.arange(len(b))[:, None], b] = True   # c = -1 cae en la columna extra
    return pres[:, :N].sum(1).mean() / N


def colas(n, p):
    """P(Binomial(n, p) ≥ s) para s = 0..n. Sumado en escala logarítmica: no desborda con n grande."""
    if p >= 1:
        return np.ones(n + 1)
    j = np.arange(1, n + 1)
    log_pmf = (np.concatenate(([0.0], np.cumsum(np.log((n - j + 1) / j))))   # log C(n, j)
               + np.arange(n + 1) * math.log(p) + np.arange(n, -1, -1) * math.log1p(-p))
    out = np.minimum(1.0, np.exp(np.logaddexp.accumulate(log_pmf[::-1])[::-1]))
    out[0] = 1.0   # P(X ≥ 0) = 1 exacto
    return out


def holm(p):
    p = np.asarray(p, float)
    orden = np.argsort(p)
    ajust = np.minimum(1, np.maximum.accumulate((len(p) - np.arange(len(p))) * p[orden]))
    out = np.empty_like(p)
    out[orden] = ajust
    return out


def p_ideal(ancho):
    """Probabilidad de que un número fijo salga en 'ancho' semillas de un generador bien mezclado."""
    return 1 - (1 - 1 / N) ** ancho


def giros_necesarios(p, pruebas, objetivo=0.01):
    """Giros para que el nº esperado de coincidencias falsas completas (pruebas · p^n) baje de 'objetivo'."""
    return math.inf if p >= 1 - 1e-12 else math.ceil(math.log(pruebas / objetivo) / -math.log(p))


def unix(ts):
    return int(datetime.fromisoformat(ts).replace(tzinfo=UTC1).timestamp())


def ajuste_hora(giros, d=DESFASE_MAX, ventanas=VENTANAS):
    """H1: math.randomseed(os.time()) justo antes de cada giro. Busca un desfase de reloj único para todos.

    Devuelve (t, n, filas por hipótesis y ventana, equivalencias, cobertura medida por hipótesis y ventana,
    nº de semillas calculadas por hipótesis)."""
    t = np.array([unix(g["ts"]) for g in giros])
    n = np.array([g["n"] for g in giros])
    wmax = max(ventanas)
    base = int(t.min()) - d - wmax
    semillas = np.arange(base, int(t.max()) + d + wmax + 1)
    hip, iguales = hipotesis(semillas)

    def una(tabla):   # puntuaciones por desfase y cobertura medida (también ±30 s, para la tabla de planificación)
        return buscar(tabla, base, t, n, ventanas, d), {w: cobertura(tabla, 2 * w + 1) for w in ventanas + (30,)}

    # ponytail: coste ∝ giros × (2d+1) × hipótesis × ventanas, repartido en hilos (numpy suelta el GIL): medido en
    # 16 núcleos, 6 s con 1.000 giros y 11 s con 3.000. Si hiciera falta más, reducir d a ±1 h alrededor de los
    # desfases de horas enteras cuando se conozca el reloj del servidor.
    with ThreadPoolExecutor() as ex:
        resultados = list(ex.map(una, hip.values()))
    cola_w = {w: colas(len(t), min(1.0, (2 * w + 1) / N)) for w in ventanas}
    filas, cob = [], {}
    for (g, m), (res, cob[(g, m)]) in zip(hip, resultados):
        for w in ventanas:
            s = int(res[w].max())
            filas.append(dict(gen=g, mapeo=m, w=w, max=s, desfase=int(res[w].argmax()) - d,
                              tasa=float(res[w].mean()) / len(t), p=min(1.0, (2 * d + 1) * cola_w[w][s])))
    for f, ph in zip(filas, holm([f["p"] for f in filas])):
        f["p_holm"] = ph
    return t, n, filas, iguales, cob, semillas.size


def p_ventana_ms(ancho_ms, bloques=8):
    """H2 (GetGameTimer): fracción media de casillas que cubre una ventana de 'ancho_ms' semillas seguidas."""
    bases = np.random.default_rng(20261220).integers(0, 2 ** 31 - ancho_ms, bloques)
    semillas = (bases[:, None] + np.arange(ancho_ms)).ravel()
    return {(g, m): cobertura(c, ancho_ms) for g in GENERADORES for m, c in casillas(*flujo(g, semillas)).items()}


def racha_cadencia(t, mesas, ancho):
    """Racha más larga de rondas seguidas de una mesa (huecos < 1,5 × mediana) y cuántos de sus giros caben, como
    mucho, en una banda de 'ancho' s alrededor de una cadencia fija a + P·i (P libre, a pasos de 0,01 s).

    Si los huecos irregulares fueran retraso al anotar (siembra a ritmo fijo), es el techo de lo que puntuaría
    la hipótesis verdadera con ventana ±w, ancho = 2w+1. Devuelve (giros de la racha, giros que caben)."""
    huecos = np.diff(t)
    misma = mesas[1:] == mesas[:-1]
    if not misma.any():
        return 1, 1
    seguida = misma & (huecos < 1.5 * np.median(huecos[misma]))
    largo, ini, actual = 0, 0, 0
    for i, s in enumerate(seguida):
        actual = actual + 1 if s else 0
        if actual > largo:
            largo, ini = actual, i + 1 - actual
    if largo == 0:
        return 1, 1
    ts = t[ini:ini + largo + 1].astype(float)
    i = np.arange(ts.size)
    h = np.diff(ts)
    r = np.sort(ts - np.arange(h.min(), h.max() + 0.01, 0.01)[:, None] * i, axis=1)
    return ts.size, max(int((np.searchsorted(f, f + ancho) - i).max()) for f in r)


# ---------------------------------------------------------------- informe

def informe():
    t0 = time.perf_counter()
    print("=== Generadores conocidos en la ruleta: ajuste desde fuera (lab/prng_fit.py) ===\n")
    print("Autotest de las implementaciones:", _selftest(), "\n")

    giros = cargar_giros(historial=False)
    t, n, filas, iguales, cob, n_sem = ajuste_hora(giros)
    mesas = np.array([g["mesa"] for g in giros])
    huecos = np.diff(t)[mesas[1:] == mesas[:-1]]
    hip = sorted({(f["gen"], f["mapeo"]) for f in filas})
    n_mapeos = len({m for _, m in hip} | {m for (_, m), _ in iguales})
    n_off = 2 * DESFASE_MAX + 1
    pruebas = len(filas)
    nt = len(t)
    print(f"Datos: {nt} giros con hora, {giros[0]['ts']} → {giros[-1]['ts']} (hora del PC, UTC+1), "
          f"mesas {sorted({g['mesa'] for g in giros})}.")
    print(f"  Intervalo entre giros seguidos de la misma mesa: mediana {np.median(huecos):.0f} s, mín {huecos.min()} s, "
          f"máx {huecos.max()} s.\n  Los números del panel de historial no tienen hora y no se usan.\n")

    print("H1. math.randomseed(os.time()) justo antes de cada giro (semilla = hora unix del giro + desfase).")
    print("  Hora del PC (UTC+1) pasada a unix; el desfase absorbe la diferencia con el reloj del servidor y el retraso")
    print("  entre la siembra y la anotación.")
    print(f"  Desfase único para todos los giros, buscado entre ±{DESFASE_MAX} s ({n_off:,} desfases). Ventana ±w s")
    print(f"  para el retraso entre la siembra y la anotación, w ∈ {VENTANAS} (fijado antes de mirar los datos).")
    print(f"  {len(hip)} hipótesis distintas (generador × forma de sacar el número) × {len(VENTANAS)} ventanas "
          f"= {pruebas} pruebas, corrección de Holm.\n  Semillas calculadas por hipótesis: {n_sem:,}.")
    print("  p de cada prueba: cota de Bonferroni sobre los desfases, n_desfases · P(Bin(n, (2w+1)/38) ≥ máx).")
    print("  H0: números iid uniformes en las 38 casillas. La cota vale para esa H0 sea cual sea el generador; con una")
    print("  rueda sesgada sería optimista (el sesgo lo mide lab.rng_tests).")
    print(f"  Equivalencias (misma casilla para todas las semillas probadas, se cuentan una vez): {len(iguales)}")
    for (g, m), (g0, m0) in iguales:
        print(f"    {g} · {m}  ≡  {g0} · {m0}")
    print("  «tras c salida(s) cruda(s)»: el flujo ya gastó c salidas antes del giro, p. ej. c llamadas a math.random()")
    print("  sin argumentos. En Lua 5.1-5.3 y LuaJIT cada llamada gasta una; en Lua 5.4 una math.random(m,n) previa")
    print("  puede gastar más de una (rechazo), así que no equivale a «c llamadas previas cualesquiera».\n")
    cab = "  " + "generador · forma de sacar el número".ljust(68) + "".join(f"máx w={w:<3}" for w in VENTANAS) + "p Holm"
    print(cab)
    for g, m in hip:
        fs = [f for f in filas if (f["gen"], f["mapeo"]) == (g, m)]
        print("  " + f"{g} · {m}".ljust(68) + "".join(f"{f['max']:>2}/{nt:<6}" for f in fs)
              + f"{min(f['p_holm'] for f in fs):.2f}")
    mejor = min(filas, key=lambda f: f["p"])
    print(f"\n  Mejor prueba: {mejor['gen']} · {mejor['mapeo']}, w={mejor['w']}: {mejor['max']}/{nt} giros "
          f"con desfase {mejor['desfase']:+d} s; p = {mejor['p']:.3g}, Holm {mejor['p_holm']:.3g}.")
    umbrales, necesarios = {}, {}
    for w in VENTANAS:
        tasas = [f["tasa"] for f in filas if f["w"] == w]
        cota = min(1, (2 * w + 1) / N)
        bajo_alfa = np.flatnonzero(n_off * pruebas * colas(nt, cota) < ALFA)
        umbral = umbrales[w] = int(bajo_alfa[0]) if bajo_alfa.size else None
        necesarios[w] = giros_necesarios(cota, n_off * pruebas, ALFA)
        print(f"  w={w:<2}: acierto medio sobre los desfases con los números observados {min(tasas):.3f}-{max(tasas):.3f} "
              f"(no es una probabilidad;\n        ideal {p_ideal(2 * w + 1):.3f}, cota {cota:.3f}); máximo visto "
              f"{max(f['max'] for f in filas if f['w'] == w)}; "
              + (f"hace falta ≥ {umbral}/{nt} para p Holm < {ALFA}." if umbral is not None else
                 f"ni {nt}/{nt} bastaría: harían falta ≥ {necesarios[w]} giros, todos coincidentes."))
    print("  (Con glibc la 1.ª salida tras srand avanza casi en línea entre semillas seguidas: la ventana cubre más")
    print("  casillas distintas y los máximos suben hasta la cota. Por eso la p usa la cota y no la tasa media.)")
    sig = [f for f in filas if f["p_holm"] < ALFA]
    m3 = max(f["max"] for f in filas if f["w"] == 3)
    largo, caben = racha_cadencia(t, mesas, 2 * 3 + 1)
    bajo = round(nt * caben / largo)
    if sig:
        print(f"  Resultado: {len(sig)} pruebas significativas: ver tabla. Confirmar con giros nuevos antes de creerlo.")
    else:
        print("  Resultado: ninguna prueba significativa. Con retraso siembra→anotación de ±3 s, la hipótesis verdadera")
        print(f"  daría entre ~{bajo}/{nt} y {nt}/{nt}: {nt}/{nt} si los huecos irregulares son rondas más largas; ~{bajo} si "
              f"son retraso\n  al anotar (de la racha de {largo} rondas seguidas, como mucho {caben} caben en una banda de "
              f"7 s alrededor de\n  una cadencia fija). El máximo visto es {m3}/{nt}: "
              + (f"estas {len(hip)} hipótesis quedan descartadas con ±3 s." if m3 < bajo else
                 "no se pueden descartar."))
    estables = int((abs(huecos - np.median(huecos)) <= 1).sum())
    print(f"  Potencia: {estables} de {len(huecos)} huecos están a ±1 s de la mediana: el retraso siembra→anotación parece")
    print(f"  estable salvo en unos pocos giros (umbral con ±3 s: {umbrales[3]}/{nt}). Con retraso de hasta ±10 s "
          + (f"hace falta {umbrales[10]}/{nt}" if umbrales[10] is not None else f"{nt} giros no bastan") + ";")
    print("  con más de ±10 s esta búsqueda no lo vería.\n")

    print("Falsos positivos esperados: desfases que encajan con TODOS los giros por azar")
    print(f"  (n_desfases × hipótesis × c^n, {n_off:,} desfases × {len(hip)} hipótesis; c = fracción de las 38 casillas")
    print("  que cubre una ventana. 'ideal' = generador bien mezclado; 'peor' = la hipótesis con más cobertura, medida")
    print("  sobre las semillas probadas; 'cota' = (2w+1)/38, la que usa la prueba de H1. Recuentos con la 'peor'.)")
    tamanos = (3, 5, 10, 15, 20, 30)
    print("  " + "ventana".ljust(9) + "ideal  peor   cota   bits/giro  " + "".join(f"n={k:<8}" for k in tamanos)
          + "giros para < 0,01 (peor / cota)")
    texto = lambda g: "nunca" if g == math.inf else str(g)
    for w in VENTANAS + (30,):
        (gp, mp), peor = max(((h, c[w]) for h, c in cob.items()), key=lambda x: x[1])
        cota = min(1.0, (2 * w + 1) / N)
        print("  " + f"±{w} s".ljust(9) + f"{p_ideal(2 * w + 1):<7.3f}{peor:<7.3f}{cota:<7.3f}"
              + f"{abs(math.log2(peor)):<11.2f}" + "".join(f"{n_off * len(hip) * peor ** k:<10.2g}" for k in tamanos)
              + f"{texto(giros_necesarios(peor, n_off * len(hip)))} / {texto(giros_necesarios(cota, n_off * len(hip)))}"
              + (f"   (peor: {gp} · {mp})" if w else ""))
    print("  Con ±30 s alguna hipótesis cubre las 38 casillas en cada ventana: ningún número de giros la distingue del")
    print(f"  azar. La prueba de H1 usa la cota y Holm sobre {pruebas} pruebas, por eso pide más giros que esta tabla.")
    print(f"  Con {nt} giros y log2(38) = {math.log2(N):.2f} bits por giro hay {nt * math.log2(N):.0f} bits; "
          f"buscar un desfase cuesta log2({n_off * len(hip):,}) = {math.log2(n_off * len(hip)):.1f} bits.")
    print("  Con pocos giros (3-5) casi seguro aparece un desfase falso que encaja: no tendría valor.\n")

    print("H2. math.randomseed(GetGameTimer()) (ms desde que arrancó el servidor; desfase desconocido de hasta 2^31 ms).")
    ancho = (2 * 3 + 1) * 1000
    pv = p_ventana_ms(ancho)
    (g, m), pmin = min(pv.items(), key=lambda x: x[1])
    print(f"  Con hora de 1 s y retraso ±3 s, cada giro admite ~{ancho} semillas. Fracción de casillas cubierta:")
    print(f"  mediana {np.median(list(pv.values())):.3f}; la más baja {pmin:.3f} ({g} · {m}, la 1.ª salida tras srand")
    print("  apenas cambia entre semillas seguidas).")
    pmed = float(np.median(list(pv.values())))
    print(f"  Bits por giro: {abs(math.log2(pmed)):.3f} (mediana), {abs(math.log2(pmin)):.2f} (mejor caso). Giros "
          f"necesarios: ninguna cantidad basta en la mediana; {giros_necesarios(pmin, 2 ** 31 * len(hip))} en el mejor")
    print(f"  caso ({len(hip)} hipótesis distintas), y además una búsqueda sobre 2^31 desfases. No comprobable desde la")
    print("  pantalla: haría falta la hora de cada giro al milisegundo.\n")

    print("H3. Sembrado una vez al arrancar el recurso y una o k tiradas por giro (el estado avanza).")
    for g_ in (1, 5, 38, 200):
        print(f"  Si el nº de tiradas entre dos giros es incierto en {g_:>3} valores: "
              f"{-math.log2(p_ideal(g_)):.2f} bits por giro")
    print("  Incógnitas sin intercalado: semilla (os.time() del arranque en 48 h: 17,4 bits; bien sembrado: 64-256),")
    print("  posición en el flujo (tiradas desde el arranque, ~20 bits para 10^6) y k (1-2 bits).")
    giros_h3 = math.ceil((17.4 + 20 + 2 + 7) / math.log2(N))   # +7 bits de margen (falsos < 1 %)
    print(f"  Con semilla os.time() y sin intercalado: ≥ {giros_h3} giros seguidos; búsqueda de ~2^39 estados, fuera de")
    print("  numpy en un minuto. No se ha buscado. Si otras mesas, jugadores o recursos tiran del mismo generador,")
    print("  el hueco es incierto en ≥ 38 tiradas y cada giro aporta ~0 bits: inviable.\n")

    print("Viabilidad")
    print(f"  Comprobable ya (hora de 1 s): H1 con {len(GENERADORES)} generadores sembrables × {n_mapeos} formas de sacar el")
    print(f"    número ({len(hip)} hipótesis distintas). Resultado arriba. Un fallo de H1 no descarta las demás.")
    print("  Necesita más datos: H1 con retraso de hasta ±10 s ("
          + (f"con {nt} giros hace falta {umbrales[10]}/{nt}" if umbrales[10] is not None else
             f"≥ {necesarios[10]} giros, todos coincidentes") + ");\n    con ±30 s no basta ningún número de giros;")
    print(f"    H3 sin intercalado (≥ {giros_h3} giros seguidos con el casino vacío y la hora del reinicio del servidor).")
    print("  Inviable desde fuera: H2 (GetGameTimer, hace falta el milisegundo); Lua 5.4 sin randomseed o con")
    print("    randomseed() sin argumentos (semilla = hora + dirección de memoria del estado Lua); V8 Math.random")
    print("    (128 bits, no se puede sembrar; recuperar el estado pide ≥ 25 salidas seguidas y sin intercalar, porque")
    print("    cada número de ruleta da 5,25 de sus 53 bits); rand() del C compartido por todos los recursos.")
    print("  Supuestos sin verificar: FiveM ejecuta hoy los recursos Lua en Lua 5.4 (CfxLua); el resultado se calcula")
    print("    en el servidor; el pago del pleno es 35:1 (nunca se ha visto ganar una apuesta de ruleta).")
    print("  Conclusión honesta: si el servidor siembra bien (o no siembra y deja la semilla de Lua 5.4), predecir el")
    print("    número desde fuera es imposible: el resultado no depende de nada que se vea en pantalla.")
    print(f"\n(tiempo: {time.perf_counter() - t0:.1f} s)")


# ---------------------------------------------------------------- autotest

def _cadena(tipo, f, llamadas):
    """Aplica una lista de llamadas ('f' = math.random(), (lo, hi) = math.random(lo, hi)) a cada semilla."""
    desde = np.zeros(f.shape[1], np.int64)
    out = []
    for c in llamadas:
        v, ok, desde = _flotante(tipo, f, desde) if c == "f" else _entero(tipo, f, *c, desde)
        assert ok.all()
        out.append(v)
    return np.stack(out, 1)


def _selftest():
    llamadas = [(0, 37), "f", (0, 36), (1, 38), (-1, 36), "f", (1, 2), (0, 37)] * 3
    # glibc srand(1): salida publicada de rand(); MSVC srand(1): 41, 18467, 6334, 26500, 19169.
    assert list(rand_glibc([1], 5)[:, 0]) == [1804289383, 846930886, 1681692777, 1714636915, 1957747793]
    assert list(rand_msvc([1], 5)[:, 0]) == [41, 18467, 6334, 26500, 19169]
    assert list(rand_glibc([0], 2)[:, 0]) == list(rand_glibc([1], 2)[:, 0])   # glibc cambia la semilla 0 por 1
    # V8: node v24.19.0, `node --random-seed=42 -e "..."`, salidas 0, 1, 2, 63, 64, 65, 69 (cruza el relleno de la caché).
    v8 = v8_math_random(42, 70)
    assert [v8[i] for i in (0, 1, 2, 63, 64, 65, 69)] == [
        0.7939112874678715, 0.5254990606499601, 0.3518347850388237, 0.08156904043271662,
        0.4706713645501157, 0.2603201442309373, 0.1611673212249175]
    assert v8_math_random(-7, 3) == [0.24093511597397543, 0.5146862225679597, 0.778329190418606]
    hechos = ["glibc srand(1)", "MSVC srand(1)", "V8 contra node"]

    try:
        import lupa.lua51
        import lupa.lua52
        import lupa.lua53
        import lupa.lua54
        import lupa.luajit21
    except ImportError:
        hechos.append("SIN lupa: Lua no comprobado contra el original")
    else:
        lua_llamadas = ", ".join("math.random()" if c == "f" else f"math.random({c[0]}, {c[1]})" for c in llamadas)
        refs = {"Lua 5.4": lupa.lua54, "Lua 5.1 + MSVC": lupa.lua51, "Lua 5.2 + MSVC": lupa.lua52,
                "Lua 5.3 + MSVC": lupa.lua53, "LuaJIT 2.1": lupa.luajit21}
        for g, mod in refs.items():
            semillas = [0, 1, 42, 1797789753, 2 ** 31 - 1] + ([-5, 2 ** 40 + 3] if g == "Lua 5.4" else [])
            lua = mod.LuaRuntime()
            esperado = np.array([lua.execute(f"math.randomseed({s}) return {lua_llamadas}") for s in semillas])
            tipo, fn = GENERADORES[g]
            obtenido = _cadena(tipo, fn(semillas, 100), llamadas)
            assert np.array_equal(obtenido, esperado), g
            if g == "Lua 5.4":   # math.random(0): las 64 salidas crudas enteras
                crudo = np.array([lua.execute(f"math.randomseed({s}) return math.random(0), math.random(0)")
                                  for s in semillas])
                assert np.array_equal(lua54(semillas, 2).T.view(np.int64), crudo)
        hechos.append(f"{len(refs)} runtimes Lua contra lupa ({len(llamadas)} llamadas mezcladas × 5-7 semillas)")

    # random(1,38)-1 ≡ random(0,37) en todos; floor(random()*38) ≡ random(0,37) salvo en Lua 5.4.
    semillas = np.arange(1797780000, 1797800000)
    for g in GENERADORES:
        c = casillas(*flujo(g, semillas))
        assert np.array_equal(c["random(1,38)-1"], c["random(0,37), 00=37"]), g
        assert np.array_equal(c["floor(random()*38)"], c["random(0,37), 00=37"]) == (g != "Lua 5.4"), g
        assert (c["random(0,37), 00=37"] >= 0).all() and np.bincount(c["random(0,37), 00=37"], minlength=N).min() > 0

    # La búsqueda encuentra un desfase plantado (Lua 5.4, retraso ±2 s) y no lo inventa con números al azar.
    rng = np.random.default_rng(7)
    t = 1797789753 + 41 * np.arange(20) + rng.integers(-1, 2, 20)
    d, w, o = 3000, 3, -1234
    base = int(t.min()) - d - w
    tabla = casillas(*flujo("Lua 5.4", np.arange(base, int(t.max()) + d + w + 1)))["random(0,37), 00=37"]
    n = tabla[t + o + rng.integers(-2, 3, 20) - base]
    res = buscar(tabla, base, t, n, (w,), d)[w]
    assert res.max() == 20 and abs(int(res.argmax()) - d - o) <= 1
    azar = buscar(tabla, base, t, rng.integers(0, N, 20), (w,), d)[w]
    c20 = colas(20, (2 * w + 1) / N)
    assert (2 * d + 1) * c20[int(azar.max())] > 0.01 and (2 * d + 1) * c20[20] < 1e-10
    assert list(holm([0.01, 0.04, 0.03])) == [0.03, 0.06, 0.06]
    hechos.append("búsqueda de desfase con datos plantados")

    # Cola binomial: igual a la suma exacta con fracciones (n = 30) y sin desbordar con n grande.
    p = Fraction(7, N)
    exacta = [sum(math.comb(30, j) * p ** j * (1 - p) ** (30 - j) for j in range(s, 31)) for s in range(31)]
    assert np.allclose(colas(30, 7 / N), [float(x) for x in exacta], rtol=1e-12, atol=0)
    assert colas(2000, 7 / N)[0] == 1 and abs(colas(5, 0.5)[5] - 1 / 32) < 1e-15
    assert abs(colas(5000, 0.5)[2500] / (0.5 + math.comb(5000, 2500) / 2 ** 5001) - 1) < 1e-10
    assert (colas(10, 1.0) == 1).all()
    # Cobertura y cadencia: casos que se saben a mano.
    assert cobertura(np.tile(np.arange(N), 50), N) == 1 and abs(cobertura(np.arange(N * 10) % N, 1) - 1 / N) < 1e-12
    tc = 1_000_000 + 41 * np.arange(30)
    tc[-1] += 10   # un giro anotado 10 s tarde
    assert racha_cadencia(tc, np.array(["a"] * 30), 7) == (30, 29)
    hechos.append("cola binomial exacta, cobertura y cadencia")
    return "ok: " + "; ".join(hechos)


if __name__ == "__main__":
    informe()
