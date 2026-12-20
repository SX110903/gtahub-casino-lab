# GTAHUB Casino Lab

[![tests](https://img.shields.io/github/actions/workflow/status/SX110903/gtahub-casino-lab/tests.yml?branch=main&label=tests&color=7C3AED)](https://github.com/SX110903/gtahub-casino-lab/actions/workflows/tests.yml)
![estado](https://img.shields.io/badge/estado-fase%203%3A%20pendiente-7C3AED)
![python](https://img.shields.io/badge/python-3.11%20%7C%203.14-7C3AED)
![licencia](https://img.shields.io/badge/licencia-MIT-7C3AED)
![fichas](https://img.shields.io/badge/fichas-virtuales%20(IC)-5B21B6)

Laboratorio matemático del casino del servidor de rol **GTAHUB Orion** (FiveM). Es un análisis independiente hecho jugando. Los datos salen de lo que se ve en pantalla y del registro que el propio cliente de FiveM escribe en el disco (de ahí sale, por ejemplo, el nombre del recurso `casino`). No modifica el cliente ni lee la memoria del juego, el tráfico de red ni el código del servidor.

**Objetivo del proyecto:** encontrar una forma real de ganar fichas en el casino o demostrar que no existe. Las fichas son virtuales (dentro del juego) y no tienen valor real.

> **Conclusión hasta hoy.** Los dos juegos analizados tienen EV negativo: blackjack −3,34 % por mano (reglas comprobadas jugando) y ruleta americana −5,26 % (el color paga 1:1 y la columna 2:1, comprobado el 20-12; el pleno 35:1 sigue siendo un supuesto). Inside Track y los demás juegos del casino no se han estudiado: quedan como camino abierto. Ningún sistema de apuestas (martingala, D'Alembert, Fibonacci…) cambia el signo del EV. Solo hay tres caminos para ganar a largo plazo: un generador predecible o sesgado, un fallo del juego a favor del jugador, o un jackpot lo bastante grande. El repositorio estudia los tres, y ninguno está demostrado.

## Resultados de la primera sesión (19–20 dic 2026)

| Dato | Valor |
|---|---|
| Manos registradas | 166 (136 de blackjack, 30 de ruleta) |
| Saldo | 374.000 → 1.000 fichas |
| Blackjack | −23.000 en 259.000 apostadas (dentro de lo esperado) |
| Ruleta | −349.000: 1.000 de una prueba y 348.000 del plan de pleno fijo de 12.000 al 10, que falló 29 giros seguidos (46 % de probabilidad) |
| Ajuste sin explicar | −1.000 tras la desconexión de las 09:45, causa desconocida (docs/SESSION.md) |
| Fallos del juego | B17: con el par inicial A,A, una carta de valor 10 se cuenta como 22 y la mano se da por perdida |
| Generador | Sin sesgo detectable: 503 cartas con `analisis/rng_check.py` (χ², rachas, correlaciones; sin corrección de Holm) y 633 en la auditoría con Holm de `analisis/edge_audit.py` (salvo los palos, mal leídos: tréboles anotados como picas) |

Detalle de cada mano en [datos/HANDS.csv](datos/HANDS.csv). Errores de la sesión y reglas para no repetirlos en [docs/LECCIONES.md](docs/LECCIONES.md).

## Reglas reales del juego (comprobadas jugando)

| Regla | Lo que dice el tapete | Lo que pasa |
|---|---|---|
| Pago del blackjack natural | 3:2 | **1:1** |
| Separar pares | sí | **no existe** |
| Seguro | 2:1 | **no se ofrece** |
| Crupier con 17 blando | se planta | se planta (S17) |
| Barajas | — | infinitas (cartas repetidas en una mano): contar cartas no sirve |
| Ruleta | — | americana (0 y 00), 38 casillas, mínimo 1.000 |

Con estas reglas el EV del blackjack es **−3,34 %** por mano con estrategia óptima (con las del tapete sería −0,57 %).

**Comprobado jugando (20-12, noche):** el color paga 1:1 y la columna 2:1. Con esos pagos, color y columna pierden −5,26 %.

**Supuesto, no comprobado:** el pleno paga 35:1 y el caballo 17:1. Aún no se ha visto cobrar ninguno de los dos.

## Estructura

```
casino.py              motor exacto de blackjack (EV, estrategia, probabilidades) y registro de manos
lab/                   laboratorio de la fase 2; cada módulo se ejecuta con python -m lab.<módulo>
  ruleta_base.py       base común de la ruleta: casillas, orden del cilindro, apuestas y carga de giros
  meta.py              probabilidad exacta de llegar a una meta, bold play, estrategia óptima, coste de la fase 3
  rng_tests.py         batería de 22 pruebas de aleatoriedad (familia secundaria) y potencia
  prng_fit.py          ajuste de generadores conocidos (Lua 5.1–5.4, LuaJIT, C# System.Random) sembrados con la hora
  jackpot.py           modelos del jackpot y cuándo serían rentables
  blackjack_b17.py     coste del fallo B17 y escenario del mismo fallo en el crupier
  registro_ruleta.py   registro de giros de la fase 3 y familia primaria de pruebas (binomial exacta)
  selftest.py          autotest de todo el laboratorio (lo corre la integración continua)
datos/                 HANDS.csv (todas las manos), CARDS.csv (cartas vistas), STATISTICS.json; GIROS.csv en la fase 3
docs/                  FINDINGS (fallos), STRATEGY, ESTRATEGIA_1M, PROBABILIDADES, SESSION, RECOVERY, LECCIONES
  MATEMATICAS.md       la matemática del laboratorio, con la fuente de cada cifra
  PROTOCOLO_FASE3.md   protocolo de la fase 3, fijado antes del primer giro
analisis/              fase 1: auditoría de ventajas, test del generador, cadenas de Markov hacia una meta, Monte Carlo
evidencias/            capturas del fallo B17
.github/workflows/     tests.yml: integración continua (Python 3.11 y 3.14, con lupa)
```

`graphify-out/` guarda el grafo de conocimiento del repositorio, hecho con graphify el 20-12. Tiene 645 nodos, 1.530 aristas y 21 comunidades, entre ellas el registro de giros, la batería de tests, el ajuste de PRNG y el bug B17. Para verlo, abre `graphify-out/graph.html` en el navegador. `GRAPH_REPORT.md` trae el resumen: los nodos centrales, las conexiones sorprendentes y las preguntas sugeridas. El 92 % de las aristas sale directamente del código o de los documentos y el 8 % es inferido. Hay 225 aristas que apuntan a nodos que no existen (nombres de archivo que la extracción de documentos no casó con los del código), así que algunas relaciones entre docs y código faltan.

## Uso

```bash
pip install -r requirements.txt       # numpy; lupa es opcional
python casino.py test                 # autotest del motor
python casino.py chart                # tabla de estrategia con las reglas de GTAHUB
python casino.py bj A,7 9             # mejor jugada: A,7 contra un 9
python casino.py log k=v ...          # añadir una mano a datos/HANDS.csv
python analisis/rng_check.py          # test del generador de cartas
python analisis/edge_audit.py         # auditoría completa de ventajas
python analisis/check.py              # probabilidad de llegar a 1.000.000 con cada plan
```

Laboratorio (fase 2). Cada orden imprime un informe con secciones numeradas, que docs/MATEMATICAS.md cita como `[meta §2]`:

```bash
python -m lab.selftest                # autotest de casino.py y de cada módulo de lab/
python -m lab.meta                    # P(meta) exactas, bold play, estrategia óptima, coste de la fase 3
python -m lab.rng_tests               # batería de aleatoriedad, potencia y escenarios
python -m lab.prng_fit                # ajuste de generadores conocidos
python -m lab.jackpot                 # modelos del jackpot
python -m lab.blackjack_b17           # coste del fallo B17
```

Registro de la fase 3 (protocolo en [docs/PROTOCOLO_FASE3.md](docs/PROTOCOLO_FASE3.md)):

```bash
python -m lab.registro_ruleta                       # estado y plan de la fase 3
python -m lab.registro_ruleta giro 17 --hora 10:00:41.250 --saldo-antes 500000 --saldo-despues 499000 --jackpot 3600000 [--nota "..."]
python -m lab.registro_ruleta historial 2 4 10 1 34 34
python -m lab.registro_ruleta estado                # giros, saldo y cadena de saldos
python -m lab.registro_ruleta analizar              # pruebas fijadas en el punto de control alcanzado
python -m lab.registro_ruleta replica 12 300 --apuesta pleno-10
```

`--hora` es la hora del PC al hacer clic en la apuesta (docs/PROTOCOLO_FASE3.md §4, paso 3); si falta, se usa la hora de la orden. GIROS.csv guarda cada hora en ISO 8601 con milisegundos y desfase UTC.

**lupa** es opcional: compara los generadores Lua reimplementados con Lua real. Sin lupa, el autotest se salta esas comprobaciones. La integración continua instala lupa y define `LAB_REQUIERE_LUPA=1`, así que allí saltárselas es un fallo.

En Windows, ejecuta Python con `PYTHONIOENCODING=utf-8`.

## Hoja de ruta

Seguimiento en el [tablero del proyecto](https://github.com/users/SX110903/projects/2).

- [x] **Fase 1 — Reconocimiento y blackjack.** Reglas reales, EV exacto, 136 manos, test del generador.
- [x] **Fase 1b — Plan hacia 1.000.000.** Cadena de Markov exacta por plan; pleno fijo de 12.000 jugado y perdido.
- [x] **Fase 2 — Algoritmos.** Estrategia óptima hacia una meta (bold play), umbral de jackpot rentable, batería de tests de aleatoriedad para la ruleta y pruebas de generadores conocidos (`lab/`, docs/MATEMATICAS.md).
- [ ] **Fase 3 — Recogida de datos.** Espera a las fichas de prueba. Caballo 2/5 a 1.000 sobre 500.000 fichas de prueba, con hora exacta de cada giro, para intentar deducir el generador.
- [ ] **Fase 4 — Informe.** Si aparece una ventaja, medirla con un test previo y fijo; si no, cerrar con la prueba de que no la hay.

**Por qué la fase 3 acaba a los 1.000 giros** y no sigue hasta adivinar el algoritmo (docs/PROTOCOLO_FASE3.md §6.5):

- **Presupuesto.** 1.000 giros cuestan de media unas 52.600 fichas y 11 h [meta §4].
- **Potencia.** Lo que la fase puede ver (un defecto grueso o un generador predecible) se ve en esos 1.000 giros. Un sesgo justo en el umbral de EV positivo pide unos 77.220 giros y 4 millones de fichas de pérdida esperada [rng_tests, «UMBRAL DE EV POSITIVO»]: más de lo que cubren las 500.000 fichas.

## Aviso

Proyecto de análisis sobre fichas virtuales de un servidor de rol. No es un sistema para ganar dinero real ni una recomendación de apuestas. Las apuestas con dinero real tienen siempre ventaja para la casa.
