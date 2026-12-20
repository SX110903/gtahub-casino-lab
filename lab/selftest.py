"""Autotest de todo el laboratorio: `casino.py test` y el _selftest() de cada módulo de lab/.

Una línea por módulo con su tiempo; sale con código 1 si algo falla. Lo usa la integración continua (Linux).
Con LAB_REQUIERE_LUPA=1 (la pone la integración continua) falla también si una comprobación contra Lua (lupa) no
se pudo hacer, en vez de saltarla.
Ejecutar desde la raíz del repositorio: python -m lab.selftest
"""
import contextlib
import importlib
import io
import pkgutil
import sys
import time
import traceback

import lab


def _casino():
    import casino
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        casino.test()   # imprime sus comprobaciones en vez de devolverlas
    return "; ".join(salida.getvalue().splitlines())


def _lab(nombre):
    return importlib.import_module(f"lab.{nombre}")._selftest()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    nombres = sorted(m.name for m in pkgutil.iter_modules(lab.__path__) if m.name != "selftest")
    pruebas = [("casino.py", _casino)] + [(f"lab.{n}", lambda n=n: _lab(n)) for n in nombres]
    fallos, t_total = 0, time.perf_counter()
    for nombre, prueba in pruebas:
        salida, t0 = io.StringIO(), time.perf_counter()
        try:
            with contextlib.redirect_stdout(salida):
                resultado = prueba()
            estado = "ok   "
            if not isinstance(resultado, str):   # ruleta_base devuelve el número de giros cargados
                resultado = f"devuelve {resultado}"
        except Exception:
            fallos += 1
            estado, resultado = "FALLO", "\n" + salida.getvalue() + traceback.format_exc()
        segundos = f"{time.perf_counter() - t0:5.1f}".replace(".", ",")
        print(f"{estado} {nombre:20s} {segundos} s  {resultado}", flush=True)
    total = f"{time.perf_counter() - t_total:.1f}".replace(".", ",")
    print(f"{len(pruebas) - fallos} de {len(pruebas)} correctos en {total} s")
    raise SystemExit(1 if fallos else 0)


if __name__ == "__main__":
    main()
