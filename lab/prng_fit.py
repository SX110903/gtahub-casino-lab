"""Identificación de generadores conocidos (PRNG) de la ruleta, desde fuera (caja negra).

Pregunta: ¿sale el número de un generador conocido sembrado con la hora? Solo se usan el número de cada giro y la
hora a la que se anotó (reloj del PC). Nada lee el cliente, la memoria, la red ni el código del servidor.

Horas: ISO 8601 con desfase explícito (2026-12-21T10:00:00.123+01:00). Una hora sin desfase (filas antiguas) se lee
como +01:00, la hora de invierno de Madrid: con esas filas no se puede cruzar un cambio de hora (28-03-2027).

Generadores reimplementados y comprobados en _selftest():
  Lua 5.4 math.random (xoshiro256**)         contra lupa.lua54
  LuaJIT 2.1 math.random (Tausworthe TW223)   contra lupa.luajit21
  Lua 5.1/5.2/5.3 sobre rand() del C:
    MSVC (FXServer en Windows)               contra lupa.lua51/52/53 en Windows
    glibc                                    contra la salida publicada de srand(1) y contra lupa en Linux con glibc
    musl                                     contra su definición (srand: x = s-1; rand: x = 6364136223846793005·x + 1
                                             mod 2^64, devuelve x >> 33); aquí no hay un binario musl que ejecutar
  C# System.Random(int) (Knuth sustractivo)   contra System.Random de .NET Framework 4.8 (valores fijados abajo)
  V8 Math.random (xorshift128+)               contra node --random-seed (un script no puede sembrarlo)

Supuestos sobre el servidor:
  - Se cree que el FXServer oficial de Linux corre sobre Alpine (musl). No está verificado; glibc es un supuesto.
  - Lua 5.3 compilado con LUA_USE_POSIX usa random()/srandom() en vez de rand(). En glibc es el mismo generador; en
    musl es otro (Fibonacci retardado) y no está modelado: no hay una referencia que ejecutar sin red. «Lua 5.3 +
    musl» es, por tanto, un Lua 5.3 compilado sin LUA_USE_POSIX.
  - C#: se supone que el Mono de FiveM usa el mismo System.Random(int) que .NET Framework. new Random() sin semilla
    usa Environment.TickCount (ms desde el arranque del sistema): es el caso H2, no comprobable desde fuera.
    En C#, random(lo, hi) se lee como Next(lo, hi + 1) y random() como NextDouble(): la fórmula es la misma.

Búsqueda de H1, prerregistrada antes de la fase 3: el desfase entre la hora anotada y la semilla es h horas enteras
(h de -12 a +14) más δ s con |δ| ≤ 300. El desfase entre dos relojes en hora es pequeño (segundos o pocos minutos);
la rejilla de horas enteras cubre los errores de huso horario (un servidor en UTC, una hora local mal puesta). Antes
se buscaba en ±2 días seguidos: 345.601 desfases en vez de 16.227, lo que pide más aciertos para la misma α.

Ejecutar: python -m lab.prng_fit
"""
import glob
import importlib
import math
import os
import platform
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction

import numpy as np

from lab.ruleta_base import N, ORDEN_CILINDRO, cargar_giros, hora

M64 = (1 << 64) - 1
MBIG = 2147483647                     # 2^31 - 1: RAND_MAX de glibc y musl, Int32.MaxValue de C#
HORAS = np.arange(-12, 15)            # desfases de horas enteras: husos de UTC-12 a UTC+14
DESFASE_MAX = 300                     # ±300 s alrededor de cada hora entera (desfase de reloj)
N_DESFASES = HORAS.size * (2 * DESFASE_MAX + 1)
VENTANAS = (0, 3, 10)                 # tolerancia ±w s entre la siembra y la hora anotada (prerregistrada)
ALFA = 0.05
K_CRUDO = 16                          # tiradas crudas de Lua 5.4 por semilla: sobran para 3 llamadas con rechazo
CILINDRO = np.array(ORDEN_CILINDRO)
_ES = str.maketrans(",.", ".,")


def es(x, fmt=",d"):
    """Número en formato español: es(16227) -> '16.227'; es(0.1704, '.3f') -> '0,170'."""
    return format(x, fmt).translate(_ES)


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


def rand_musl(semillas, k):
    """srand(semilla) de musl y k salidas de rand() (0..2^31-1), forma k x n.

    srand: x = s - 1 (aritmética de unsigned de 32 bits); rand: x = 6364136223846793005·x + 1 mod 2^64, devuelve x >> 33.
    """
    x = ((np.asarray(semillas, np.int64) - 1) & 0xFFFFFFFF).astype(np.uint64)
    out = np.empty((k, x.size), np.int64)
    for i in range(k):
        x = x * np.uint64(6364136223846793005) + np.uint64(1)
        out[i] = x >> np.uint64(33)
    return out


def _i32(x):
    """Desbordamiento de int32 como en C# sin checked (x: array int64)."""
    return ((x + 2 ** 31) & 0xFFFFFFFF) - 2 ** 31


def net_random(semillas, k):
    """new System.Random(semilla) de .NET Framework y k salidas de Next() (0..2^31-2), forma k x n.

    Algoritmo sustractivo de Knuth (Numerical Recipes): tabla de 55 enteros, índices inext = 0 e inextp = 21.
    Sample() = Next() / (2^31 - 1); Next(lo, hi) = (int)(Sample()·(hi - lo)) + lo.
    """
    s = _i32(np.asarray(semillas, np.int64))   # (int)semilla
    mj = (161803398 - np.where(s == -2 ** 31, MBIG, np.abs(s))).astype(np.int32)
    a = np.zeros((56, s.size), np.int32)       # arrays int32: numpy desborda igual que C#, sin aviso
    a[55], mk = mj, np.ones_like(mj)
    for i in range(1, 55):
        ii = 21 * i % 55
        a[ii] = mk
        mk = mj - mk
        np.add(mk, MBIG, out=mk, where=mk < 0)
        mj = a[ii]
    for _ in range(4):
        for i in range(1, 56):
            x = a[i]
            np.subtract(x, a[1 + (i + 30) % 55], out=x)
            np.add(x, MBIG, out=x, where=x < 0)
    out = np.empty((k, s.size), np.int64)
    p, q = 0, 21
    for j in range(k):
        p, q = p % 55 + 1, q % 55 + 1
        x = a[p]
        np.subtract(x, a[q], out=x)
        np.subtract(x, 1, out=x, where=x == MBIG)
        np.add(x, MBIG, out=x, where=x < 0)
        out[j] = x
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
# "crudo": salidas de 64 bits de Lua 5.4 (math.random(m,n) proyecta con rechazo); "u": floats en [0, 1).
_RAND_C = {"MSVC": (rand_msvc, 32767), "glibc": (rand_glibc, MBIG), "musl": (rand_musl, MBIG)}
GENERADORES = {
    "Lua 5.4": ("crudo", lua54),
    **{f"Lua 5.{v} + {c}": ("u", lambda s, k, v=v, r=r, m=m: _lua_crt(s, k, v, r, m))
       for c, (r, m) in _RAND_C.items() for v in (1, 2, 3)},
    "LuaJIT 2.1": ("u", luajit),
    "C# System.Random": ("u", lambda s, k: net_random(s, k) * (1.0 / MBIG)),
}


def libc():
    """C de este sistema, el que usan Lua 5.1-5.3 de lupa: 'MSVC', 'glibc' o 'musl'; None si no se reconoce."""
    if sys.platform == "win32":
        return "MSVC"
    if platform.libc_ver()[0] == "glibc":
        return "glibc"
    return "musl" if glob.glob("/lib/ld-musl-*") else None


def flujo(generador, semillas):
    tipo, fn = GENERADORES[generador]
    return tipo, fn(semillas, K_CRUDO if tipo == "crudo" else 4)


def _entero(tipo, f, lo, hi, desde):
    """math.random(lo, hi) sobre el flujo f a partir de la tirada nº desde (array). Devuelve (valor, válido, siguiente)."""
    k, n = f.shape
    if tipo == "u":   # Lua 5.1-5.3, LuaJIT y C#: floor(r·(hi-lo+1)) + lo, una tirada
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


def hipotesis(semillas, bloque=1 << 16):
    """{(generador, mapeo): casilla por semilla} sin repetidos, y las equivalencias [(repetida, original)].

    Las semillas se reparten en bloques entre hilos: cada bloque cabe en la caché y numpy suelta el GIL."""
    def tablas(s):
        return {(g, m): c.astype(np.int8) for g in GENERADORES for m, c in casillas(*flujo(g, s)).items()}

    with ThreadPoolExecutor() as ex:
        partes = list(ex.map(tablas, [semillas[a:a + bloque] for a in range(0, len(semillas), bloque)]))
    vistas, hip, iguales = {}, {}, []
    for clave in partes[0]:
        c = np.concatenate([p[clave] for p in partes])
        firma = c.tobytes()
        if firma in vistas:
            iguales.append((clave, vistas[firma]))
        else:
            vistas[firma] = clave
            hip[clave] = c
    return hip, iguales


# ---------------------------------------------------------------- búsqueda y estadística

def semillas_busqueda(t, r, horas=HORAS):
    """Semillas que mira la búsqueda, ordenadas: la unión de [t_i + 3600·h - r, t_i + 3600·h + r]."""
    ini = np.unique(t[:, None] + 3600 * horas) - r
    lo, ancho = int(ini[0]), 2 * r + 1
    tam = int(ini[-1]) - lo + ancho + 1
    marca = np.bincount(ini - lo, minlength=tam) - np.bincount(ini - lo + ancho, minlength=tam)
    return lo + np.flatnonzero(np.cumsum(marca))


def buscar(tabla, semillas, t, n, ventanas, d=DESFASE_MAX, horas=HORAS, bloque=250):
    """Aciertos por desfase 3600·h + δ (|δ| ≤ d): nº de giros i cuyo número n_i sale con alguna semilla de
    [t_i + 3600·h + δ - w, t_i + 3600·h + δ + w]. tabla[j] = casilla de semillas[j], que debe contener
    semillas_busqueda(t, d + max(ventanas), horas). Devuelve {w: array (horas, 2d+1)}."""
    wmax = max(ventanas)
    largo = 2 * (d + wmax) + 1
    assert 2 * wmax + 1 < 256   # la suma acumulada en uint8 cuenta bien ventanas de hasta 255 semillas
    bandas = np.lib.stride_tricks.sliding_window_view(tabla, largo)
    idx = np.searchsorted(semillas, t[:, None] + 3600 * horas - d - wmax)   # (giros, horas)
    n = np.asarray(n).astype(tabla.dtype)
    res = {w: np.zeros((horas.size, 2 * d + 1), np.int64) for w in ventanas}
    for a in range(0, len(t), bloque):   # por bloques de giros: memoria acotada en cada hilo
        igual = bandas[idx[a:a + bloque]] == n[a:a + bloque, None, None]   # (giros, horas, largo)
        acum = np.zeros(igual.shape[:2] + (largo + 1,), np.uint8)
        np.cumsum(igual, axis=2, dtype=np.uint8, out=acum[..., 1:])
        for w in ventanas:
            i0 = wmax - w
            res[w] += (acum[..., i0 + 2 * w + 1:i0 + 2 * w + 2 + 2 * d] != acum[..., i0:i0 + 2 * d + 1]).sum(0)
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


def aciertos_necesarios(n, p, pruebas, n_desfases=N_DESFASES, alfa=ALFA):
    """Menos aciertos de n con n_desfases · pruebas · P(Bin(n, p) ≥ s) < alfa (el primer paso de Holm); None si
    ni n de n bastan."""
    ok = np.flatnonzero(n_desfases * pruebas * colas(n, p) < alfa)
    return int(ok[0]) if ok.size else None


def unix(ts):
    """Hora ISO 8601 a segundos unix enteros. Sin desfase explícito se lee como +01:00 (Madrid en invierno)."""
    return math.floor(hora(ts).timestamp())


def ajuste_hora(giros, d=DESFASE_MAX, ventanas=VENTANAS, horas=HORAS):
    """H1: math.randomseed(os.time()) justo antes de cada giro. Busca un desfase de reloj único para todos.

    Devuelve (t, n, filas por hipótesis y ventana, equivalencias, cobertura medida por hipótesis y ventana,
    nº de semillas calculadas por hipótesis)."""
    t = np.array([unix(g["ts"]) for g in giros], np.int64)
    n = np.array([g["n"] for g in giros])
    semillas = semillas_busqueda(t, d + max(ventanas), horas)
    hip, iguales = hipotesis(semillas)

    def una(tabla):   # aciertos por desfase y cobertura medida (también ±30 s, para la tabla de planificación)
        return buscar(tabla, semillas, t, n, ventanas, d, horas), {w: cobertura(tabla, 2 * w + 1) for w in ventanas + (30,)}

    # ponytail: coste ∝ giros × desfases × hipótesis, repartido en hilos (numpy suelta el GIL). Si la fase creciera
    # mucho más allá de 1.000 giros, buscar primero con w = 0 y mirar solo los mejores desfases.
    with ThreadPoolExecutor() as ex:
        resultados = list(ex.map(una, hip.values()))
    n_off = horas.size * (2 * d + 1)
    cola_w = {w: colas(len(t), min(1.0, (2 * w + 1) / N)) for w in ventanas}
    filas, cob = [], {}
    for (g, m), (res, cob[(g, m)]) in zip(hip, resultados):
        for w in ventanas:
            h, delta = np.unravel_index(res[w].argmax(), res[w].shape)
            s = int(res[w].max())
            filas.append(dict(gen=g, mapeo=m, w=w, max=s, desfase=(int(horas[h]), int(delta) - d),
                              tasa=float(res[w].mean()) / len(t), p=min(1.0, n_off * cola_w[w][s])))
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

def _txt(x):
    return "no basta" if x is None else "nunca" if x == math.inf else es(x)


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
    pruebas, nt = len(filas), len(t)
    medida = {w: max(c[w] for c in cob.values()) for w in VENTANAS + (30,)}   # la hipótesis que más casillas cubre
    print(f"Datos: {es(nt)} giros con hora, {giros[0]['ts']} → {giros[-1]['ts']}, mesas {', '.join(sorted(set(mesas)))}.")
    print(f"  Intervalo entre giros seguidos de la misma mesa: mediana {es(float(np.median(huecos)), '.0f')} s, "
          f"mín {es(huecos.min())} s, máx {es(huecos.max())} s.")
    print("  Horas sin desfase explícito leídas como +01:00. Los números del panel de historial no tienen hora y no se usan.\n")

    print("H1. math.randomseed(os.time()) justo antes de cada giro (semilla = hora unix del giro + desfase).")
    print(f"  Un desfase único para todos los giros: h horas enteras, h de {HORAS[0]} a +{HORAS[-1]} (errores de huso horario),")
    print(f"  más δ s con |δ| ≤ {DESFASE_MAX} (desfase de reloj): {es(N_DESFASES)} desfases. Ventana ±w s para el retraso entre")
    print(f"  la siembra y la hora anotada, w = {', '.join(map(str, VENTANAS[:-1]))} y {VENTANAS[-1]}. Todo fijado antes de la fase 3.")
    print(f"  {len(hip)} hipótesis distintas (generador × forma de sacar el número) × {len(VENTANAS)} ventanas = {pruebas} "
          f"pruebas, corrección de Holm.\n  Semillas calculadas por hipótesis: {es(n_sem)}.")
    print("  p de cada prueba: cota de Bonferroni sobre los desfases, n_desfases · P(Bin(n, (2w+1)/38) ≥ máx).")
    print("  H0: números iid uniformes en las 38 casillas. La cota vale para esa H0 sea cual sea el generador; con una")
    print("  rueda sesgada sería optimista (el sesgo lo mide lab.rng_tests).")
    print(f"  Equivalencias (misma casilla para todas las semillas probadas, se cuentan una vez): {len(iguales)}")
    for (g, m), (g0, m0) in iguales:
        print(f"    {g} · {m}  ≡  {g0} · {m0}")
    print("  «tras c salida(s) cruda(s)»: el flujo ya gastó c salidas antes del giro, p. ej. c llamadas a math.random()")
    print("  sin argumentos. En Lua 5.1-5.3, LuaJIT y C# cada llamada gasta una; en Lua 5.4 una math.random(m,n) previa")
    print("  puede gastar más de una (rechazo), así que no equivale a «c llamadas previas cualesquiera».\n")
    print("  " + "generador · forma de sacar el número".ljust(70) + "".join(f"máx w={w:<7}" for w in VENTANAS) + "p Holm")
    for g, m in hip:
        fs = [f for f in filas if (f["gen"], f["mapeo"]) == (g, m)]
        print("  " + f"{g} · {m}".ljust(70) + "".join(f"{es(f['max']):>5}/{es(nt):<7}" for f in fs)
              + es(min(f["p_holm"] for f in fs), ".2f"))
    mejor = min(filas, key=lambda f: f["p"])
    h, delta = mejor["desfase"]
    print(f"\n  Mejor prueba: {mejor['gen']} · {mejor['mapeo']}, w={mejor['w']}: {es(mejor['max'])}/{es(nt)} giros con "
          f"desfase {h:+d} h {delta:+d} s; p = {es(mejor['p'], '.3g')}, Holm {es(mejor['p_holm'], '.3g')}.")
    umbrales, necesarios = {}, {}
    for w in VENTANAS:
        tasas = [f["tasa"] for f in filas if f["w"] == w]
        cota = min(1.0, (2 * w + 1) / N)
        umbral = umbrales[w] = aciertos_necesarios(nt, cota, pruebas)
        necesarios[w] = giros_necesarios(cota, N_DESFASES * pruebas, ALFA)
        print(f"  w={w:<2}: acierto medio sobre los desfases con los números observados {es(min(tasas), '.3f')}-"
              f"{es(max(tasas), '.3f')} (no es una probabilidad);\n        cobertura de la ventana: ideal "
              f"{es(p_ideal(2 * w + 1), '.3f')}, medida {es(medida[w], '.3f')}, cota {es(cota, '.3f')}; máximo visto "
              f"{es(max(f['max'] for f in filas if f['w'] == w))}; "
              + (f"hace falta ≥ {es(umbral)}/{es(nt)} para p Holm < {es(ALFA, '.2f')}." if umbral is not None else
                 f"ni {es(nt)}/{es(nt)} bastaría: harían falta ≥ {_txt(necesarios[w])} giros, todos coincidentes."))
    print("  («medida» = la hipótesis que más casillas cubre, sobre las semillas probadas. Con glibc y musl la 1.ª salida")
    print("  tras srand avanza casi en línea entre semillas seguidas y la ventana cubre más casillas distintas. La p usa")
    print("  la cota, que vale para todas.)")
    print(f"  Aciertos necesarios con ±3 s para p Holm < {es(ALFA, '.2f')} (cola binomial exacta; {pruebas} pruebas):")
    print(f"    giros   cota, {es(N_DESFASES)} desfases   cobertura medida   cota, búsqueda antigua de ±2 días (345.601)")
    for k in (30, 100, 300, 1000):
        print(f"    {es(k):>5}   {_txt(aciertos_necesarios(k, 7 / N, pruebas)):>21}   "
              f"{_txt(aciertos_necesarios(k, medida[3], pruebas)):>16}   "
              f"{_txt(aciertos_necesarios(k, 7 / N, pruebas, 2 * 172800 + 1)):>10}")
    sig = [f for f in filas if f["p_holm"] < ALFA]
    m3 = max(f["max"] for f in filas if f["w"] == 3)
    largo, caben = racha_cadencia(t, mesas, 2 * 3 + 1)
    bajo = round(nt * caben / largo)
    if sig:
        print(f"  Resultado: {len(sig)} pruebas significativas: ver tabla. Confirmar con giros nuevos antes de creerlo.")
    else:
        print("  Resultado: ninguna prueba significativa. Con retraso siembra→anotación de ±3 s, la hipótesis verdadera")
        print(f"  daría entre ~{es(bajo)}/{es(nt)} y {es(nt)}/{es(nt)}: {es(nt)}/{es(nt)} si los huecos irregulares son "
              f"rondas más largas; ~{es(bajo)} si son retraso\n  al anotar (de la racha de {es(largo)} rondas seguidas, "
              f"como mucho {es(caben)} caben en una banda de 7 s alrededor de\n  una cadencia fija). El máximo visto es "
              f"{es(m3)}/{es(nt)}: "
              + (f"estas {len(hip)} hipótesis quedan descartadas con ±3 s." if m3 < bajo else "no se pueden descartar."))
    estables = int((abs(huecos - np.median(huecos)) <= 1).sum())
    print(f"  Potencia: {es(estables)} de {es(len(huecos))} huecos están a ±1 s de la mediana: el retraso siembra→anotación "
          f"parece\n  estable salvo en unos pocos giros (umbral con ±3 s: "
          + (f"{es(umbrales[3])}/{es(nt)}" if umbrales[3] is not None else "no basta") + "). Con retraso de "
          "hasta ±10 s "
          + (f"hace falta {es(umbrales[10])}/{es(nt)}" if umbrales[10] is not None else f"{es(nt)} giros no bastan") + ";")
    print("  con más de ±10 s esta búsqueda no lo vería.\n")

    print("Falsos positivos esperados: desfases que encajan con TODOS los giros por azar")
    print(f"  (n_desfases × hipótesis × c^n, {es(N_DESFASES)} desfases × {len(hip)} hipótesis; c = fracción de las 38 "
          "casillas que cubre\n  una ventana. «ideal» = generador bien mezclado; «medida» = la hipótesis con más "
          "cobertura, sobre las semillas\n  probadas; «cota» = (2w+1)/38, la que usa la prueba de H1. Recuentos con la medida.)")
    tamanos = (3, 5, 10, 15, 20, 30)
    print("  " + "ventana".ljust(9) + "ideal  medida cota   bits/giro  " + "".join(f"n={k:<8}" for k in tamanos)
          + "giros para < 0,01 (medida / cota)")
    for w in VENTANAS + (30,):
        (gp, mp), c = max(((hh, cc[w]) for hh, cc in cob.items()), key=lambda x: x[1])
        cota = min(1.0, (2 * w + 1) / N)
        print("  " + f"±{w} s".ljust(9) + "".join(f"{es(x, '.3f'):<7}" for x in (p_ideal(2 * w + 1), c, cota))
              + f"{es(abs(math.log2(c)), '.2f'):<11}" + "".join(f"{es(N_DESFASES * len(hip) * c ** k, '.2g'):<10}" for k in tamanos)
              + f"{_txt(giros_necesarios(c, N_DESFASES * len(hip)))} / {_txt(giros_necesarios(cota, N_DESFASES * len(hip)))}"
              + (f"   ({gp} · {mp})" if w else ""))
    print("  Con ±30 s alguna hipótesis cubre casi las 38 casillas en cada ventana (la cota, todas): en la práctica ningún")
    print(f"  número de giros la distingue del azar. La prueba de H1 usa la cota y Holm sobre {pruebas} pruebas, por eso pide más giros que esta tabla.")
    print(f"  Con {es(nt)} giros y log2(38) = {es(math.log2(N), '.2f')} bits por giro hay {es(nt * math.log2(N), ',.0f')} bits; "
          f"buscar un desfase cuesta log2({es(N_DESFASES * len(hip))}) = {es(math.log2(N_DESFASES * len(hip)), '.1f')} bits.")
    print("  Con pocos giros (3-5) casi seguro aparece un desfase falso que encaja: no tendría valor.\n")

    print("H2. math.randomseed(GetGameTimer()) (ms desde que arrancó el servidor; desfase desconocido de hasta 2^31 ms).")
    ancho = (2 * 3 + 1) * 1000
    pv = p_ventana_ms(ancho)
    (g, m), pmin = min(pv.items(), key=lambda x: x[1])
    pmed = float(np.median(list(pv.values())))
    print(f"  Con hora de 1 s y retraso ±3 s, cada giro admite ~{es(ancho)} semillas. Fracción de casillas cubierta:")
    print(f"  mediana {es(pmed, '.3f')}; la más baja {es(pmin, '.3f')} ({g} · {m}, la 1.ª salida tras srand")
    print("  apenas cambia entre semillas seguidas).")
    print(f"  Bits por giro: {es(abs(math.log2(pmed)), '.3f')} (mediana), {es(abs(math.log2(pmin)), '.2f')} (mejor caso). "
          f"Giros necesarios: ninguna cantidad basta en la mediana; {_txt(giros_necesarios(pmin, 2 ** 31 * len(hip)))} en el mejor")
    print(f"  caso ({len(hip)} hipótesis distintas), y además una búsqueda sobre 2^31 desfases. No comprobable desde la")
    print("  pantalla: haría falta la hora de cada giro al milisegundo. C# con new Random() sin semilla (TickCount) es este caso.\n")

    print("H3. Sembrado una vez al arrancar el recurso y una o k tiradas por giro (el estado avanza).")
    for g_ in (1, 5, 38, 200):
        print(f"  Si el nº de tiradas entre dos giros es incierto en {g_:>3} valores: "
              f"{es(-math.log2(p_ideal(g_)), '.2f')} bits por giro")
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
          + (f"con {es(nt)} giros hace falta {es(umbrales[10])}/{es(nt)}" if umbrales[10] is not None else
             f"≥ {_txt(necesarios[10])} giros, todos coincidentes") + ");\n    con ±30 s no basta ningún número de giros;")
    print(f"    H3 sin intercalado (≥ {giros_h3} giros seguidos con el casino vacío y la hora del reinicio del servidor).")
    print("  Inviable desde fuera: H2 (GetGameTimer, hace falta el milisegundo); Lua 5.4 sin randomseed o con")
    print("    randomseed() sin argumentos (semilla = hora + dirección de memoria del estado Lua); V8 Math.random")
    print("    (128 bits, no se puede sembrar; recuperar el estado pide ≥ 25 salidas seguidas y sin intercalar, porque")
    print("    cada número de ruleta da 5,25 de sus 53 bits); rand() del C compartido por todos los recursos.")
    print("  No modelado: Lua 5.3 con LUA_USE_POSIX sobre musl (usa random(), otro generador; sin referencia que ejecutar).")
    print("  Supuestos sin verificar: FiveM ejecuta hoy los recursos Lua en Lua 5.4 (CfxLua); el resultado se calcula")
    print("    en el servidor; el FXServer de Linux usa musl (se cree) o glibc (supuesto); el Mono de FiveM tiene el")
    print("    System.Random de .NET Framework; el pago del pleno es 35:1 (nunca se ha visto ganar una apuesta de ruleta).")
    print("  Conclusión honesta: si el servidor siembra bien (o no siembra y deja la semilla de Lua 5.4), predecir el")
    print("    número desde fuera es imposible: el resultado no depende de nada que se vea en pantalla.")
    print(f"\n(tiempo: {es(time.perf_counter() - t0, '.1f')} s)")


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


def _lua_contra_lupa(llamadas):
    """Compara los generadores Lua con lupa. Lua 5.1-5.3 solo con el C de este sistema (libc())."""
    crt = libc()
    versiones = () if crt is None else (1, 2) if crt == "musl" else (1, 2, 3)   # 5.3 en musl: ver el docstring
    try:
        refs = {"Lua 5.4": importlib.import_module("lupa.lua54"), "LuaJIT 2.1": importlib.import_module("lupa.luajit21")}
        refs.update({f"Lua 5.{v} + {crt}": importlib.import_module(f"lupa.lua5{v}") for v in versiones})
    except ImportError:
        return None
    lua_llamadas = ", ".join("math.random()" if c == "f" else f"math.random({c[0]}, {c[1]})" for c in llamadas)
    for g, mod in refs.items():
        semillas = [0, 1, 42, 1797789753, 2 ** 31 - 1] + ([-5, 2 ** 40 + 3] if g == "Lua 5.4" else [])
        lua = mod.LuaRuntime()
        esperado = np.array([lua.execute(f"math.randomseed({s}) return {lua_llamadas}") for s in semillas])
        tipo, fn = GENERADORES[g]
        assert np.array_equal(_cadena(tipo, fn(semillas, 100), llamadas), esperado), g
        if g == "Lua 5.4":   # math.random(0): las 64 salidas crudas enteras
            crudo = np.array([lua.execute(f"math.randomseed({s}) return math.random(0), math.random(0)")
                              for s in semillas])
            assert np.array_equal(lua54(semillas, 2).T.view(np.int64), crudo)
    return crt, list(refs)


def _selftest():
    llamadas = [(0, 37), "f", (0, 36), (1, 38), (-1, 36), "f", (1, 2), (0, 37)] * 3
    # glibc srand(1): salida publicada de rand(); MSVC srand(1): 41, 18467, 6334, 26500, 19169.
    assert list(rand_glibc([1], 5)[:, 0]) == [1804289383, 846930886, 1681692777, 1714636915, 1957747793]
    assert list(rand_msvc([1], 5)[:, 0]) == [41, 18467, 6334, 26500, 19169]
    assert list(rand_glibc([0], 2)[:, 0]) == list(rand_glibc([1], 2)[:, 0])   # glibc cambia la semilla 0 por 1
    # musl: contra su definición, paso a paso con enteros de Python (srand(0) da x = 2^32 - 1).
    for s in (0, 1, 42, 1797789753, 2 ** 32 - 1):
        x, ref = (s - 1) % 2 ** 32, []
        for _ in range(4):
            x = (6364136223846793005 * x + 1) % 2 ** 64
            ref.append(x >> 33)
        assert list(rand_musl([s], 4)[:, 0]) == ref, s
    # C#: new System.Random(s).Next() en .NET Framework 4.8 (PowerShell 5.1). Cubre s > 161803398, negativas,
    # Int32.MinValue (= Int32.MaxValue) y el paso de los índices por 55 (posiciones 33, 34, 54, 55, 56 y 99).
    net = {0: [1559595546, 1755192844, 1649316166], 1: [534011718, 237820880, 1002897798],
           42: [1434747710, 302596119, 269548474], 1797789753: [608321834, 1847180495, 1113861044],
           2 ** 31 - 1: [1559595546, 1755192844, 1649316172], -5: [726643700, 610783965, 564707973],
           -2 ** 31: [1559595546, 1755192844, 1649316172]}
    assert np.array_equal(net_random(list(net), 3).T, list(net.values()))
    assert list(net_random([42], 100)[[33, 34, 54, 55, 56, 99], 0]) == [
        89141974, 661853736, 1298281176, 1107915559, 109080762, 714756141]
    tipo, fn = GENERADORES["C# System.Random"]   # Next(0, 38) × 12 y NextDouble() × 2 de .NET Framework 4.8
    assert list(_cadena(tipo, fn([1797789753], 12), [(0, 37)] * 12)[0]) == [10, 32, 19, 0, 29, 22, 22, 2, 9, 0, 5, 1]
    assert list(fn([7], 2)[:, 0]) == [0.38322046929189024, 0.87125568272138743]
    # V8: node v24.19.0, `node --random-seed=42 -e "..."`, salidas 0, 1, 2, 63, 64, 65, 69 (cruza el relleno de la caché).
    v8 = v8_math_random(42, 70)
    assert [v8[i] for i in (0, 1, 2, 63, 64, 65, 69)] == [
        0.7939112874678715, 0.5254990606499601, 0.3518347850388237, 0.08156904043271662,
        0.4706713645501157, 0.2603201442309373, 0.1611673212249175]
    assert v8_math_random(-7, 3) == [0.24093511597397543, 0.5146862225679597, 0.778329190418606]
    hechos = ["glibc srand(1)", "MSVC srand(1)", "musl contra su definición", "C# contra .NET Framework 4.8",
              "V8 contra node"]

    lupa = _lua_contra_lupa(llamadas)
    falta = ("sin lupa" if lupa is None else
             f"libc no reconocida en {sys.platform}: Lua 5.1-5.3 sin comprobar" if lupa[0] is None else "")
    if falta and os.environ.get("LAB_REQUIERE_LUPA", "0") != "0":
        raise AssertionError(f"LAB_REQUIERE_LUPA está puesta y la comprobación contra Lua no se hizo: {falta}")
    hechos.append(f"SIN COMPROBAR contra Lua ({falta})" if falta else
                  f"{len(lupa[1])} runtimes Lua contra lupa, Lua 5.1-5.3 con {lupa[0]} "
                  f"({len(llamadas)} llamadas mezcladas × 5-7 semillas)")

    # random(1,38)-1 ≡ random(0,37) en todos; floor(random()*38) ≡ random(0,37) salvo en Lua 5.4.
    semillas = np.arange(1797780000, 1797800000)
    for g in GENERADORES:
        c = casillas(*flujo(g, semillas))
        assert np.array_equal(c["random(1,38)-1"], c["random(0,37), 00=37"]), g
        assert np.array_equal(c["floor(random()*38)"], c["random(0,37), 00=37"]) == (g != "Lua 5.4"), g
        assert (c["random(0,37), 00=37"] >= 0).all() and np.bincount(c["random(0,37), 00=37"], minlength=N).min() > 0

    # La búsqueda encuentra un desfase plantado (Lua 5.4, -1 h -123 s, retraso ±2 s) en dos sesiones separadas por
    # 3 días (semillas con hueco) y no lo inventa con números al azar.
    rng = np.random.default_rng(7)
    t = 1797789753 + 41 * np.arange(20) + rng.integers(-1, 2, 20) + np.repeat([0, 3 * 86400], 10)
    w, h, o = 3, -1, -123
    semillas = semillas_busqueda(t, DESFASE_MAX + w)
    assert np.diff(semillas).max() > 1   # la unión de bandas tiene un hueco entre las dos sesiones
    tabla = casillas(*flujo("Lua 5.4", semillas))["random(0,37), 00=37"]
    n = tabla[np.searchsorted(semillas, t + 3600 * h + o + rng.integers(-2, 3, 20))]
    res = buscar(tabla, semillas, t, n, (w,))[w]
    hh, dd = np.unravel_index(res.argmax(), res.shape)
    assert res.max() == 20 and HORAS[hh] == h and abs(int(dd) - DESFASE_MAX - o) <= 1
    azar = buscar(tabla, semillas, t, rng.integers(0, N, 20), (0, w))
    assert set(azar) == {0, w} and azar[0].max() <= azar[w].max()
    c20 = colas(20, (2 * w + 1) / N)
    assert N_DESFASES * c20[int(azar[w].max())] > 0.01 and N_DESFASES * c20[20] < 1e-10
    # La búsqueda vectorizada coincide con la cuenta directa, giro a giro (rejilla pequeña, tabla al azar).
    t, n, d, horas = np.sort(1797789753 + rng.integers(0, 5 * 86400, 8)), rng.integers(0, N, 8), 6, np.array([-2, 0, 3])
    semillas = semillas_busqueda(t, d + 4, horas)
    tabla = rng.integers(0, N, semillas.size).astype(np.int8)
    res, pos = buscar(tabla, semillas, t, n, (0, 1, 4), d, horas, bloque=3), {s: i for i, s in enumerate(semillas)}
    assert all(res[w][a, dl + d] == sum(n_i in tabla[pos[t_i + 3600 * h - w + dl]:pos[t_i + 3600 * h + w + dl] + 1]
                                        for t_i, n_i in zip(t, n))
               for w in res for a, h in enumerate(horas) for dl in range(-d, d + 1))
    assert list(holm([0.01, 0.04, 0.03])) == [0.03, 0.06, 0.06]
    hechos.append("búsqueda de desfase con datos plantados y contra la cuenta directa")

    # Cola binomial: igual a la suma exacta con fracciones (n = 30) y sin desbordar con n grande.
    p = Fraction(7, N)
    exacta = [sum(math.comb(30, j) * p ** j * (1 - p) ** (30 - j) for j in range(s, 31)) for s in range(31)]
    assert np.allclose(colas(30, 7 / N), [float(x) for x in exacta], rtol=1e-12, atol=0)
    assert colas(2000, 7 / N)[0] == 1 and abs(colas(5, 0.5)[5] - 1 / 32) < 1e-15
    assert abs(colas(5000, 0.5)[2500] / (0.5 + math.comb(5000, 2500) / 2 ** 5001) - 1) < 1e-10
    assert (colas(10, 1.0) == 1).all()
    # Horas: con desfase explícito y sin él (+01:00), con milisegundos.
    assert unix("2026-12-21T10:00:00.999+01:00") == unix("2026-12-21T10:00:00") == unix("2026-12-21T09:00:00.5+00:00")
    assert es(16227) == "16.227" and es(0.1704, ".3f") == "0,170"
    # Cobertura y cadencia: casos que se saben a mano.
    assert cobertura(np.tile(np.arange(N), 50), N) == 1 and abs(cobertura(np.arange(N * 10) % N, 1) - 1 / N) < 1e-12
    tc = 1_000_000 + 41 * np.arange(30)
    tc[-1] += 10   # un giro anotado 10 s tarde
    assert racha_cadencia(tc, np.array(["a"] * 30), 7) == (30, 29)
    hechos.append("cola binomial exacta, horas, cobertura y cadencia")
    return "ok: " + "; ".join(hechos)


if __name__ == "__main__":
    informe()
